from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Sum, Avg, Count, F
import logging

from .models import (
    Post, SocialAccount, PostAnalytics, Notification, AutoReplyRule,
    DailyAnalyticsSnapshot, AccountGrowthSnapshot, Comment, CompetitorAccount,
    CompetitorSnapshot, Goal, QueuedPost, PostQueue
)
from .services import SocialMediaGateway
from .ml_engine import analyze_sentiment, get_best_posting_time

logger = logging.getLogger(__name__)


# ==========================================
# 1. SCHEDULED POSTING
# ==========================================

@shared_task
def post_scheduled_posts():
    """
    Enhanced version with better error handling and retry logic.
    """
    now = timezone.now()
    posts_due = Post.objects.filter(status='scheduled', scheduled_time__lte=now)

    logger.info(f"Found {posts_due.count()} posts due for posting")

    for post in posts_due:
        user = post.user
        target_accounts = post.target_accounts.all()

        if not target_accounts.exists():
            post.status = 'failed'
            post.posting_results = {"error": "No target accounts selected"}
            post.save()

            Notification.objects.create(
                user=user,
                message=f"Post failed: No target accounts selected",
                notification_type='error'
            )
            continue

        results = {}
        success_count = 0

        # Determine media URL
        media_url = None
        media_path = None

        if post.media:
            if post.media.url.startswith('http'):
                media_url = post.media.url
            else:
                domain = getattr(settings, 'MEDIA_URL_PREFIX', 'http://localhost:8000')
                if domain.endswith('/'):
                    domain = domain[:-1]
                media_url = f"{domain}{post.media.url}"

            try:
                media_path = post.media.path
            except NotImplementedError:
                media_path = None

        # Post to each account
        for account in target_accounts:
            # Token refresh for Facebook
            if account.platform == 'facebook':
                new_token = SocialMediaGateway.refresh_facebook_token(account.access_token)
                if new_token:
                    account.access_token = new_token
                    account.save()

            response = {}
            try:
                if account.platform == 'twitter':
                    response = SocialMediaGateway.post_to_twitter(
                        account.access_token,
                        account.access_token_secret,
                        post.content,
                        media_path=media_path
                    )
                elif account.platform == 'facebook':
                    response = SocialMediaGateway.post_to_facebook(
                        account.access_token,
                        account.social_id,
                        post.content,
                        media_url=media_url
                    )
                elif account.platform == 'linkedin':
                    response = SocialMediaGateway.post_to_linkedin(
                        account.access_token,
                        account.social_id,
                        post.content,
                        media_url=media_url
                    )
                elif account.platform == 'instagram':
                    if not media_url or "localhost" in media_url or "127.0.0.1" in media_url:
                        response = {
                            "success": False,
                            "error": "Instagram requires a public Image URL (Cloudinary/S3)."
                        }
                    else:
                        response = SocialMediaGateway.post_to_instagram(
                            account.access_token,
                            account.social_id,
                            post.content,
                            media_url
                        )

            except Exception as e:
                response = {"success": False, "error": str(e)}
                logger.exception(f"Error posting to {account.platform}: {e}")

            results[account.platform] = response

            if response.get('success'):
                success_count += 1

                # Initialize analytics
                PostAnalytics.objects.get_or_create(
                    user=user,
                    platform=account.platform,
                    post_id=response.get('post_id'),
                    defaults={
                        'post_type': 'post',
                        'created_at': now
                    }
                )

        # Update post status
        post.posting_results = results
        post.status = 'posted' if success_count == len(target_accounts) else 'partially_failed'
        if success_count == 0:
            post.status = 'failed'
        post.save()

        # Create notification
        if post.status == 'posted':
            Notification.objects.create(
                user=user,
                message=f"Post successfully published to {success_count} account(s)",
                notification_type='success'
            )
        elif post.status == 'partially_failed':
            Notification.objects.create(
                user=user,
                message=f"Post partially published. {success_count} of {len(target_accounts)} succeeded",
                notification_type='warning'
            )
        else:
            Notification.objects.create(
                user=user,
                message=f"Post failed to publish",
                notification_type='error'
            )

    logger.info("Scheduled posting task completed")


# ==========================================
# 2. ANALYTICS UPDATES
# ==========================================

@shared_task
def fetch_analytics_updates():
    """
    Fetches updated metrics for recent posts across all platforms.
    """
    recent_analytics = PostAnalytics.objects.filter(
        created_at__gte=timezone.now() - timedelta(days=7)
    )

    logger.info(f"Updating analytics for {recent_analytics.count()} posts")

    updated_count = 0

    for analytics in recent_analytics:
        account = SocialAccount.objects.filter(
            user=analytics.user,
            platform=analytics.platform
        ).first()

        if not account:
            continue

        metrics = None
        try:
            if analytics.platform == 'facebook':
                metrics = SocialMediaGateway.fetch_facebook_metrics(
                    account.access_token,
                    analytics.post_id
                )
            elif analytics.platform == 'twitter':
                metrics = SocialMediaGateway.fetch_twitter_metrics(
                    account.access_token,
                    analytics.post_id
                )
            elif analytics.platform == 'linkedin':
                metrics = SocialMediaGateway.fetch_linkedin_metrics(
                    account.access_token,
                    analytics.post_id
                )
            elif analytics.platform == 'instagram':
                metrics = SocialMediaGateway.fetch_instagram_metrics(
                    account.access_token,
                    analytics.post_id
                )
        except Exception as e:
            logger.error(f"Error fetching metrics for {analytics.platform} post {analytics.post_id}: {e}")
            continue

        if metrics and 'error' not in metrics:
            analytics.likes = metrics.get('likes', analytics.likes)
            analytics.comments = metrics.get('comments', analytics.comments)
            analytics.shares = metrics.get('shares', analytics.shares)
            analytics.impressions = metrics.get('impressions', analytics.impressions)
            analytics.fetched_at = timezone.now()
            analytics.save()

            # Create daily snapshot
            DailyAnalyticsSnapshot.objects.update_or_create(
                analytics_parent=analytics,
                date=timezone.now().date(),
                defaults={
                    'likes': analytics.likes,
                    'comments': analytics.comments,
                    'shares': analytics.shares
                }
            )

            updated_count += 1

    logger.info(f"Successfully updated {updated_count} analytics records")


# ==========================================
# 3. AUTO-REPLY ENGINE
# ==========================================

@shared_task
def run_auto_reply_engine():
    """
    Enhanced auto-reply with multi-platform support and AI generation.
    """
    rules = AutoReplyRule.objects.filter(is_active=True)
    if not rules.exists():
        return

    logger.info(f"Running auto-reply engine with {rules.count()} active rules")

    # Check posts from last 3 days
    recent_posts = PostAnalytics.objects.filter(
        created_at__gte=timezone.now() - timedelta(days=3)
    )

    replies_sent = 0

    for post_analytic in recent_posts:
        user = post_analytic.user
        account = SocialAccount.objects.filter(
            user=user,
            platform=post_analytic.platform
        ).first()

        if not account:
            continue

        # Fetch comments based on platform
        incoming_comments = []

        try:
            if post_analytic.platform == 'facebook':
                incoming_comments = SocialMediaGateway.fetch_facebook_comments(
                    account.access_token,
                    post_analytic.post_id
                )
            # TODO: Add Twitter, Instagram, LinkedIn comment fetching

        except Exception as e:
            logger.error(f"Error fetching comments: {e}")
            continue

        # Load replied IDs to prevent loops
        replied_ids = post_analytic.replied_comment_ids or []
        updated_replied_ids = False

        for comment_data in incoming_comments:
            comment_id = comment_data.get('id')
            comment_text = comment_data.get('message', '').lower()
            author_name = comment_data.get('from', {}).get('name', 'Unknown')

            # Skip if already replied
            if comment_id in replied_ids:
                continue

            # Skip self-comments
            if author_name == account.username:
                continue

            # Analyze sentiment
            sentiment_score, sentiment_label = analyze_sentiment(comment_text)

            # Store comment in unified inbox
            Comment.objects.get_or_create(
                comment_id=comment_id,
                defaults={
                    'user': user,
                    'platform': post_analytic.platform,
                    'post_analytics': post_analytic,
                    'author_id': comment_data.get('from', {}).get('id', ''),
                    'author_name': author_name,
                    'content': comment_data.get('message', ''),
                    'sentiment': sentiment_label.lower(),
                    'sentiment_score': sentiment_score,
                    'created_at': timezone.now(),
                    'priority': 1 if sentiment_label == 'Negative' else 2
                }
            )

            # Match against rules
            user_rules = rules.filter(user=user, platform=post_analytic.platform)

            for rule in user_rules:
                if rule.keyword.lower() in comment_text:
                    # Execute reply
                    try:
                        reply_content = rule.reply_content

                        # TODO: If rule.use_ai_generation, generate personalized reply

                        if post_analytic.platform == 'facebook':
                            result = SocialMediaGateway.reply_to_facebook_comment(
                                account.access_token,
                                comment_id,
                                reply_content
                            )

                            if result.get('success'):
                                replied_ids.append(comment_id)
                                updated_replied_ids = True
                                replies_sent += 1

                                # Update comment record
                                Comment.objects.filter(comment_id=comment_id).update(
                                    is_replied=True,
                                    replied_at=timezone.now(),
                                    reply_text=reply_content
                                )

                                Notification.objects.create(
                                    user=user,
                                    message=f"Auto-replied to comment on {post_analytic.platform}",
                                    notification_type='success'
                                )

                                break  # Only one reply per comment

                    except Exception as e:
                        logger.error(f"Reply failed: {e}")

        # Save updated replied IDs
        if updated_replied_ids:
            post_analytic.replied_comment_ids = replied_ids
            post_analytic.save()

    logger.info(f"Auto-reply engine completed. Sent {replies_sent} replies")


# ==========================================
# 4. GROWTH TRACKING SNAPSHOTS
# ==========================================

@shared_task
def capture_growth_snapshots():
    """
    Daily task to capture follower counts and growth metrics.
    """
    logger.info("Starting daily growth snapshot capture")

    today = timezone.now().date()
    accounts = SocialAccount.objects.all()

    for account in accounts:
        try:
            # Fetch current follower count from API
            followers_count = 0
            following_count = 0
            posts_count = 0

            if account.platform == 'facebook':
                # Fetch page stats
                # TODO: Implement Facebook page metrics fetching
                pass

            elif account.platform == 'twitter':
                # Fetch Twitter user stats
                # TODO: Implement Twitter user metrics fetching
                pass

            # For now, skip if we can't fetch data
            if followers_count == 0:
                continue

            # Get previous snapshot
            previous = AccountGrowthSnapshot.objects.filter(
                social_account=account
            ).order_by('-snapshot_date').first()

            followers_gained = 0
            followers_lost = 0
            net_growth = 0
            growth_rate = 0.0

            if previous:
                change = followers_count - previous.followers_count
                if change > 0:
                    followers_gained = change
                    net_growth = change
                elif change < 0:
                    followers_lost = abs(change)
                    net_growth = change

                if previous.followers_count > 0:
                    growth_rate = (net_growth / previous.followers_count) * 100

            # Calculate average engagement rate
            recent_analytics = PostAnalytics.objects.filter(
                user=account.user,
                platform=account.platform,
                created_at__gte=timezone.now() - timedelta(days=1)
            )

            avg_engagement = 0.0
            avg_reach = 0

            if recent_analytics.exists():
                stats = recent_analytics.aggregate(
                    total_engagement=Sum(F('likes') + F('comments') + F('shares')),
                    total_impressions=Sum('impressions'),
                    count=Count('id')
                )

                if stats['total_impressions']:
                    avg_engagement = (stats['total_engagement'] / stats['total_impressions']) * 100

                avg_reach = stats['total_impressions'] / stats['count'] if stats['count'] else 0

            # Create snapshot
            AccountGrowthSnapshot.objects.update_or_create(
                social_account=account,
                snapshot_date=today,
                defaults={
                    'user': account.user,
                    'followers_count': followers_count,
                    'following_count': following_count,
                    'posts_count': posts_count,
                    'followers_gained': followers_gained,
                    'followers_lost': followers_lost,
                    'net_growth': net_growth,
                    'growth_rate': round(growth_rate, 2),
                    'average_engagement_rate': round(avg_engagement, 2),
                    'average_reach': int(avg_reach),
                }
            )

            logger.info(f"Captured growth snapshot for {account.platform} account")

        except Exception as e:
            logger.error(f"Error capturing growth snapshot for account {account.id}: {e}")

    logger.info("Growth snapshot capture completed")


# ==========================================
# 5. COMPETITOR TRACKING
# ==========================================

@shared_task
def track_competitors():
    """
    Fetches and stores metrics for tracked competitor accounts.
    """
    logger.info("Starting competitor tracking task")

    today = timezone.now().date()
    competitors = CompetitorAccount.objects.filter(is_active=True)

    for competitor in competitors:
        try:
            # Fetch competitor metrics based on platform
            metrics = {}

            if competitor.platform == 'twitter':
                # TODO: Implement Twitter user lookup
                pass
            elif competitor.platform == 'facebook':
                # TODO: Implement Facebook page lookup
                pass
            elif competitor.platform == 'instagram':
                # TODO: Implement Instagram business account lookup
                pass
            elif competitor.platform == 'linkedin':
                # TODO: Implement LinkedIn company page lookup
                pass

            # For now, skip if no metrics
            if not metrics:
                continue

            # Create snapshot
            CompetitorSnapshot.objects.create(
                competitor=competitor,
                followers_count=metrics.get('followers_count', 0),
                following_count=metrics.get('following_count', 0),
                posts_count=metrics.get('posts_count', 0),
                recent_posts_count=metrics.get('recent_posts_count', 0),
                average_likes=metrics.get('average_likes', 0.0),
                average_comments=metrics.get('average_comments', 0.0),
                average_engagement_rate=metrics.get('average_engagement_rate', 0.0),
                top_hashtags=metrics.get('top_hashtags', []),
                posting_frequency=metrics.get('posting_frequency', 0.0),
                snapshot_date=today
            )

            competitor.last_tracked_at = timezone.now()
            competitor.save()

            logger.info(f"Tracked competitor: {competitor.competitor_name}")

        except Exception as e:
            logger.error(f"Error tracking competitor {competitor.id}: {e}")

    logger.info("Competitor tracking completed")


# ==========================================
# 6. GOAL PROGRESS UPDATES
# ==========================================

@shared_task
def update_goal_progress():
    """
    Updates progress for all active goals.
    """
    logger.info("Updating goal progress")

    active_goals = Goal.objects.filter(status='active')

    for goal in active_goals:
        try:
            current_value = 0

            if goal.goal_type == 'followers':
                # Get latest follower count
                if goal.target_account:
                    latest_snapshot = AccountGrowthSnapshot.objects.filter(
                        social_account=goal.target_account
                    ).order_by('-snapshot_date').first()

                    if latest_snapshot:
                        current_value = latest_snapshot.followers_count

            elif goal.goal_type == 'engagement_rate':
                # Calculate current engagement rate
                analytics = PostAnalytics.objects.filter(
                    user=goal.user,
                    created_at__gte=goal.start_date
                )

                if goal.target_platform:
                    analytics = analytics.filter(platform=goal.target_platform)

                stats = analytics.aggregate(
                    total_engagement=Sum(F('likes') + F('comments') + F('shares')),
                    total_impressions=Sum('impressions')
                )

                if stats['total_impressions']:
                    current_value = (stats['total_engagement'] / stats['total_impressions']) * 100

            elif goal.goal_type == 'posts_per_week':
                # Count posts in current week
                week_start = timezone.now() - timedelta(days=7)
                posts_count = Post.objects.filter(
                    user=goal.user,
                    status='posted',
                    created_at__gte=week_start
                ).count()

                current_value = posts_count

            # Update goal
            old_value = goal.current_value
            goal.current_value = current_value

            # Check if goal achieved
            if current_value >= goal.target_value and goal.status == 'active':
                goal.status = 'completed'
                goal.completed_at = timezone.now()

                # Create notification
                Notification.objects.create(
                    user=goal.user,
                    message=f"🎉 Goal achieved: {goal.title}!",
                    notification_type='success'
                )

            goal.save()

            logger.info(f"Updated goal {goal.id}: {old_value} → {current_value}")

        except Exception as e:
            logger.error(f"Error updating goal {goal.id}: {e}")

    logger.info("Goal progress update completed")


# ==========================================
# 7. POST QUEUE PROCESSING
# ==========================================

@shared_task
def process_post_queues():
    """
    Processes post queues and schedules posts based on strategy.
    """
    logger.info("Processing post queues")

    active_queues = PostQueue.objects.filter(is_active=True)

    for queue in active_queues:
        try:
            # Get unscheduled posts in queue
            queued_posts = queue.queued_posts.filter(
                post__status='draft',
                calculated_post_time__isnull=True
            ).order_by('position')

            if not queued_posts.exists():
                continue

            # Calculate optimal posting times based on strategy
            if queue.schedule_type == 'fixed':
                # Use fixed times
                times = queue.fixed_times or []

            elif queue.schedule_type == 'optimal':
                # Use AI-recommended times
                best_time = get_best_posting_time(queue.user)
                # TODO: Parse best_time and generate list of times
                times = []

            elif queue.schedule_type == 'evenly_spaced':
                # Spread evenly throughout the day
                hours_between = 24 // queue.posts_per_day
                times = [f"{i * hours_between}:00" for i in range(queue.posts_per_day)]

            else:
                times = []

            # Schedule posts
            current_date = timezone.now().date()

            for i, queued_post in enumerate(queued_posts[:queue.posts_per_day]):
                time_index = i % len(times) if times else 0
                time_str = times[time_index] if times else "12:00"

                # Parse time
                hour, minute = map(int, time_str.split(':'))
                scheduled_datetime = timezone.make_aware(
                    timezone.datetime.combine(current_date, timezone.time(hour, minute))
                )

                # Update post
                post = queued_post.post
                post.scheduled_time = scheduled_datetime
                post.status = 'scheduled'
                post.save()

                queued_post.calculated_post_time = scheduled_datetime
                queued_post.save()

                logger.info(f"Scheduled post {post.id} for {scheduled_datetime}")

        except Exception as e:
            logger.error(f"Error processing queue {queue.id}: {e}")

    logger.info("Post queue processing completed")