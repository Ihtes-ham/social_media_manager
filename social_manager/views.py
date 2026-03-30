import csv
import random
import requests
from datetime import timedelta, datetime
from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db.models import Sum, Avg, Count, Q, F, Max
from django.db.models.functions import TruncDate, TruncHour
from django.utils.dateparse import parse_datetime
from django.http import HttpResponse
import logging
from rest_framework.permissions import AllowAny # Ensure this is imported

from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.authentication import SessionAuthentication
from rest_framework_simplejwt.authentication import JWTAuthentication

# Caching Imports
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.vary import vary_on_headers

# PDF Generation
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

# Local Imports
from .models import (
    PostAnalytics,
    SocialAccount,
    Post,
    Notification,
    AutoReplyRule,
    DailyAnalyticsSnapshot,
    AccountGrowthSnapshot,
    PerformanceReport,
    Organization,
    OrganizationMember,
    SocialAccountPermission,
    MediaAsset,
    ContentTemplate,
    PostVersion,
    PostQueue,
    QueuedPost,
    Comment,
    SavedReply,
    CompetitorAccount,
    CompetitorSnapshot,
    CustomMetric,
    Goal,
    AuditLog
)
from .serializers import (
    UserRegisterSerializer,
    UserProfileSerializer,
    PostAnalyticsSerializer,
    SocialAccountSerializer,
    PostSerializer,
    AIInsightsSerializer,
    NotificationSerializer,
    AutoReplyRuleSerializer,
    AccountGrowthSnapshotSerializer,
    PerformanceReportSerializer,
    OrganizationSerializer,
    OrganizationMemberSerializer,
    InviteUserSerializer,
    SocialAccountPermissionSerializer,
    MediaAssetSerializer,
    ContentTemplateSerializer,
    PostVersionSerializer,
    PostQueueSerializer,
    QueuedPostSerializer,
    CommentSerializer,
    SavedReplySerializer,
    BulkReplySerializer,
    CompetitorAccountSerializer,
    CompetitorSnapshotSerializer,
    CompetitorComparisonSerializer,
    CustomMetricSerializer,
    GoalSerializer,
    AuditLogSerializer,
    AdvancedAnalyticsSummarySerializer,
    EngagementRateSerializer,
    PlatformComparisonSerializer,
    EnhancedAutoReplyRuleSerializer,
    EnhancedNotificationSerializer,
    NotificationPreferencesSerializer,
    GrowthChartDataSerializer
)
from .utils import OAuthHandler
from .ml_engine import (
    get_best_posting_time,
    analyze_sentiment,
    suggest_hashtags,
    generate_content_suggestions,
    generate_ai_caption
)
from .tasks import post_scheduled_posts

User = get_user_model()
logger = logging.getLogger(__name__)


# -------------------------------
# User Registration & Profile
# -------------------------------
class UserRegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = [permissions.AllowAny]
    serializer_class = UserRegisterSerializer


class UserProfileView(generics.RetrieveUpdateAPIView):
    queryset = User.objects.all()
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserProfileSerializer

    def get_object(self):
        return self.request.user


# -------------------------------
# Dashboard Analytics & Charts
# -------------------------------
class DashboardAnalyticsView(APIView):
    """
    Returns total aggregated stats (Likes, Comments, etc.) for the dashboard cards.
    """
    permission_classes = [permissions.IsAuthenticated]

    @method_decorator(cache_page(60 * 5))
    @method_decorator(vary_on_headers('Authorization'))
    def get(self, request):
        platform = request.GET.get('platform')
        post_type = request.GET.get('post_type')
        start_date = request.GET.get('start_date')
        end_date = request.GET.get('end_date')

        qs = PostAnalytics.objects.filter(user=request.user)

        if platform:
            qs = qs.filter(platform=platform)
        if post_type:
            qs = qs.filter(post_type=post_type)
        if start_date and end_date:
            start_dt = parse_datetime(start_date)
            end_dt = parse_datetime(end_date)
            if start_dt and end_dt:
                qs = qs.filter(created_at__range=[start_dt, end_dt])

        data = qs.aggregate(
            total_likes=Sum('likes'),
            total_comments=Sum('comments'),
            total_shares=Sum('shares'),
            total_impressions=Sum('impressions'),
        )
        data = {k: v or 0 for k, v in data.items()}
        return Response(data)


class DashboardChartDataView(APIView):
    """
    Returns data formatted for Chart.js (Line Chart).
    Aggregates engagement over the last 30 days using DailyAnalyticsSnapshot.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # Calculate start date (30 days ago)
        days = int(request.query_params.get("days", 30))
        thirty_days_ago = timezone.now() - timedelta(days=days)

        # Query the DailyAnalyticsSnapshot
        queryset = DailyAnalyticsSnapshot.objects.filter(
            analytics_parent__user=request.user,
            date__gte=thirty_days_ago.date()
        ).values('date').annotate(
            total_likes=Sum('likes'),
            total_comments=Sum('comments')
        ).order_by('date')

        # Format for Chart.js
        labels = []
        likes_data = []
        comments_data = []

        for entry in queryset:
            labels.append(entry['date'].strftime('%Y-%m-%d'))
            likes_data.append(entry['total_likes'])
            comments_data.append(entry['total_comments'])

        return Response({
            "labels": labels,
            "datasets": [
                {"label": "Likes", "data": likes_data, "borderColor": "#3b82f6"},
                {"label": "Comments", "data": comments_data, "borderColor": "#10b981"}
            ]
        })


# -------------------------------
# Analytics List & Summary
# -------------------------------
class AnalyticsListView(generics.ListAPIView):
    serializer_class = PostAnalyticsSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        platform = self.request.query_params.get('platform')
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')

        queryset = PostAnalytics.objects.filter(user=user)

        if platform:
            queryset = queryset.filter(platform=platform)
        if start_date and end_date:
            start_dt = parse_datetime(start_date)
            end_dt = parse_datetime(end_date)
            if start_dt and end_dt:
                queryset = queryset.filter(created_at__range=[start_dt, end_dt])

        return queryset


class AnalyticsSummaryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        platform = request.query_params.get('platform')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        queryset = PostAnalytics.objects.filter(user=user)

        if platform:
            queryset = queryset.filter(platform=platform)
        if start_date and end_date:
            start_dt = parse_datetime(start_date)
            end_dt = parse_datetime(end_date)
            if start_dt and end_dt:
                queryset = queryset.filter(created_at__range=[start_dt, end_dt])

        summary = queryset.aggregate(
            total_likes=Sum('likes'),
            total_comments=Sum('comments'),
            total_shares=Sum('shares'),
            total_impressions=Sum('impressions')
        )
        summary = {k: v or 0 for k, v in summary.items()}
        return Response(summary)


class GenerateDummyAnalyticsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        platforms = ['instagram', 'twitter', 'facebook', 'linkedin']
        post_types = ['post', 'reel', 'tweet', 'story', 'image', 'video', 'text', 'link']

        for _ in range(20):
            PostAnalytics.objects.create(
                user=request.user,
                platform=random.choice(platforms),
                post_type=random.choice(post_types),
                post_id=str(random.randint(10000, 99999)),
                likes=random.randint(10, 500),
                comments=random.randint(0, 200),
                shares=random.randint(0, 100),
                impressions=random.randint(100, 5000),
                created_at=timezone.now()
            )
        return Response({"message": "Dummy analytics generated successfully"})


# -------------------------------
# Social Accounts (CRUD)
# -------------------------------
class SocialAccountListView(generics.ListCreateAPIView):
    serializer_class = SocialAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SocialAccount.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class SocialAccountConnectView(generics.CreateAPIView):
    """
    Legacy Manual Connect (Paste Token) - Kept for backup/testing.
    """
    serializer_class = SocialAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class SocialAccountDisconnectView(generics.DestroyAPIView):
    serializer_class = SocialAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SocialAccount.objects.filter(user=self.request.user)


# -------------------------------
@csrf_exempt
@api_view(['GET', 'POST'])
@authentication_classes([SessionAuthentication, JWTAuthentication])  # <--- THIS IS THE FIX
@permission_classes([permissions.IsAuthenticated]) # Changed from AllowAny to IsAuthenticated
def exchange_oauth_token(request):
    """
    Exchanges a code for a token AND fetches profile info to save the account.

    GET: OAuth callback from Facebook/Instagram/LinkedIn (receives code + state)
    POST: Direct API call with {platform, code, redirect_uri}
    """

    # Handle GET request (OAuth callback)
    if request.method == 'GET':
        platform = request.query_params.get('platform') or request.GET.get('platform')
        code = request.query_params.get('code') or request.GET.get('code')
        redirect_uri = request.query_params.get('redirect_uri') or request.GET.get('redirect_uri')

        # Try to get platform from state parameter if not in query params
        if not platform:
            state = request.query_params.get('state') or request.GET.get('state')
            if state:
                try:
                    import json
                    import urllib.parse
                    decoded_state = urllib.parse.unquote(state)
                    state_data = json.loads(decoded_state)
                    platform = state_data.get('platform')
                    logger.info(f"✅ Platform from state: {platform}")
                except Exception as e:
                    logger.warning(f"⚠️ Could not parse state: {e}")
                    pass

        # ⭐ NEW: Twitter OAuth 1.0a uses oauth_verifier instead of code
        if platform == 'twitter':
            oauth_verifier = request.query_params.get('oauth_verifier') or request.GET.get('oauth_verifier')
            if oauth_verifier:
                code = oauth_verifier
                logger.info(f"📝 Twitter: Using oauth_verifier as code")

        # Default redirect_uri if not provided
        if not redirect_uri:
            redirect_uri = request.build_absolute_uri(request.path)

        # Must have platform and code
        if not platform or not code:
            return Response(
                {
                    "error": "Missing required parameters",
                    "details": "Platform and code are required for OAuth exchange"
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Get user from session if authenticated
        user = request.user if request.user.is_authenticated else None

        if not user:
            return Response(
                {
                    "error": "Authentication required",
                    "details": "Please log in first before connecting social accounts"
                },
                status=status.HTTP_401_UNAUTHORIZED
            )

        # Twitter specific: needs oauth_token from step 1
        extra_data = {}
        if platform == 'twitter':
            extra_data['oauth_token'] = request.query_params.get('oauth_token') or request.GET.get('oauth_token')
            logger.info(f"📝 Twitter oauth_token: {extra_data['oauth_token']}")

    # Handle POST request (direct API call)
    else:
        platform = request.data.get('platform')
        code = request.data.get('code')
        redirect_uri = request.data.get('redirect_uri')
        user = request.user

        if not user.is_authenticated:
            return Response(
                {"error": "Authentication required"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        # Twitter specific
        extra_data = {}
        if platform == 'twitter':
            extra_data['oauth_token'] = request.data.get('oauth_token')

    # 1. Exchange Code for Token
    logger.info(f"Exchanging OAuth code for platform: {platform}")
    token_data = OAuthHandler.exchange_code_for_token(platform, code, redirect_uri, extra_data)

    if not token_data or not token_data.get('success'):
        error_detail = token_data.get('error') if token_data else "Unknown error"
        logger.error(f"Token exchange failed: {error_detail}")
        return Response(
            {"error": "Token exchange failed", "details": error_detail},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 2. Handle different platform responses
    if platform == 'facebook' or platform == 'instagram':
        # These platforms return a list of pages to choose from
        pages = token_data.get('pages', [])

        if not pages:
            return Response(
                {"error": "No pages found", "details": "No Facebook Pages or Instagram accounts available"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # For simplicity, auto-select the first page
        # TODO: Let user select which page to connect
        page = pages[0]

        access_token = page.get('access_token')
        social_id = page.get('id')
        username = page.get('name')

        # For Instagram, get the IG account info
        if platform == 'instagram' and 'instagram' in page:
            ig_data = page['instagram']
            social_id = ig_data.get('id')
            username = ig_data.get('username')

    else:
        # LinkedIn, Twitter return direct token data
        access_token = token_data.get('access_token')
        access_token_secret = token_data.get('access_token_secret')  # Only for Twitter
        social_id = token_data.get('social_id')
        username = token_data.get('username', '')

    if not social_id:
        return Response(
            {"error": "Could not retrieve Social ID from provider."},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 3. Save or Update Account in DB
    account, created = SocialAccount.objects.update_or_create(
        user=user,
        platform=platform,
        social_id=social_id,
        defaults={
            'username': username,
            'access_token': access_token,
            'access_token_secret': access_token_secret if platform == 'twitter' else None,
            'connected_at': timezone.now()
        }
    )

    logger.info(f"✅ Social account {'created' if created else 'updated'}: {platform} - {username}")

    # For GET requests (OAuth callbacks), return HTML success page
    if request.method == 'GET':
        html_response = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Account Connected</title>
            <style>
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    height: 100vh;
                    margin: 0;
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                }}
                .container {{
                    background: white;
                    padding: 50px;
                    border-radius: 16px;
                    box-shadow: 0 20px 60px rgba(0,0,0,0.3);
                    text-align: center;
                    max-width: 500px;
                    animation: slideIn 0.3s ease-out;
                }}
                @keyframes slideIn {{
                    from {{
                        opacity: 0;
                        transform: translateY(-20px);
                    }}
                    to {{
                        opacity: 1;
                        transform: translateY(0);
                    }}
                }}
                .success-icon {{
                    font-size: 72px;
                    margin-bottom: 20px;
                    animation: bounce 0.6s ease-in-out;
                }}
                @keyframes bounce {{
                    0%, 100% {{ transform: scale(1); }}
                    50% {{ transform: scale(1.1); }}
                }}
                h1 {{
                    color: #28a745;
                    margin-bottom: 15px;
                    font-size: 28px;
                }}
                .details {{
                    background: #f8f9fa;
                    padding: 25px;
                    border-radius: 8px;
                    margin: 25px 0;
                }}
                .details p {{
                    margin: 12px 0;
                    color: #333;
                    font-size: 16px;
                }}
                .details strong {{
                    color: #667eea;
                }}
                .message {{
                    color: #666;
                    margin: 20px 0;
                    font-size: 14px;
                }}
                .btn {{
                    display: inline-block;
                    padding: 14px 32px;
                    background: #667eea;
                    color: white;
                    text-decoration: none;
                    border-radius: 8px;
                    margin-top: 20px;
                    font-weight: 600;
                    transition: background 0.3s;
                }}
                .btn:hover {{
                    background: #5568d3;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="success-icon">✅</div>
                <h1>Account Connected Successfully!</h1>
                <div class="details">
                    <p><strong>Platform:</strong> {platform.title()}</p>
                    <p><strong>Account:</strong> {username}</p>
                    <p><strong>Status:</strong> {'New Connection' if created else 'Updated'}</p>
                </div>
                <p class="message">You can now close this window and return to your app.</p>
                <a href="javascript:window.close();" class="btn">Close Window</a>
            </div>
            <script>
                // Auto-close after 5 seconds if opener exists
                if (window.opener) {{
                    setTimeout(function() {{
                        window.close();
                    }}, 5000);
                }}
            </script>
        </body>
        </html>
        """
        return HttpResponse(html_response)

    # For POST requests, return JSON
    return Response({
        "message": "Account connected successfully",
        "account": {
            "platform": account.platform,
            "username": account.username,
            "id": account.id
        }
    })

# -------------------------------
# Posts Management
# -------------------------------
class PostListCreateView(generics.ListCreateAPIView):
    serializer_class = PostSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Post.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        post = serializer.save(user=self.request.user)

        if not post.scheduled_time:
            post.scheduled_time = timezone.now()
            post.status = 'scheduled'
            post.save()
            post_scheduled_posts()


class PostRetrieveUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = PostSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Post.objects.filter(user=self.request.user)


# -------------------------------
# AI Insights Module
# -------------------------------
class AIInsightsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user

        # 1. Best Posting Time
        best_time = get_best_posting_time(user)

        # 2. Sentiment of last post
        last_post = Post.objects.filter(user=user).order_by('-created_at').first()
        if last_post:
            sentiment_score, sentiment_label = analyze_sentiment(last_post.content)
        else:
            sentiment_score, sentiment_label = 0, "No Posts Yet"

        # 3. Hashtags
        hashtags = suggest_hashtags(user)

        # 4. Engagement Summary
        summary = PostAnalytics.objects.filter(user=user).aggregate(
            avg_likes=Avg('likes'),
            avg_comments=Avg('comments')
        )
        summary = {k: round(v, 1) if v else 0 for k, v in summary.items()}

        # 5. Content Suggestions (Hybrid: Rule-based OR Generative)
        target_text = request.query_params.get('text')
        use_gen_ai = request.query_params.get('use_ai', 'false') == 'true'

        if not target_text and last_post:
            target_text = last_post.content

        content_suggestions = []
        if target_text:
            if use_gen_ai:
                # Use Gemini AI
                content_suggestions = generate_ai_caption(target_text)
            else:
                # Use Rule-based
                content_suggestions = generate_content_suggestions(target_text)

        data = {
            "best_posting_time": best_time,
            "sentiment_score": sentiment_score,
            "sentiment_label": sentiment_label,
            "recommended_hashtags": hashtags,
            "content_suggestions": content_suggestions,
            "engagement_summary": summary
        }

        serializer = AIInsightsSerializer(data)
        return Response(serializer.data)


class TextSentimentCheckView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        text = request.data.get('text', '')
        score, label = analyze_sentiment(text)
        return Response({'score': score, 'label': label})


# -------------------------------
# Notification Views
# -------------------------------
class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)


class MarkNotificationReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        notification_id = request.data.get('id')
        if notification_id:
            Notification.objects.filter(id=notification_id, user=request.user).update(is_read=True)
        else:
            Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({"message": "Notifications marked as read"})


class UnreadNotificationCountView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        count = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response({"unread_count": count})


# -------------------------------
# Admin Dashboard & Reporting
# -------------------------------
class AdminDashboardStatsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        total_users = User.objects.count()
        new_users = User.objects.filter(date_joined__date=timezone.now().date()).count()
        total_posts = Post.objects.count()
        posts_today = Post.objects.filter(created_at__date=timezone.now().date()).count()
        total_likes = PostAnalytics.objects.aggregate(Sum('likes'))['likes__sum'] or 0
        total_imp = PostAnalytics.objects.aggregate(Sum('impressions'))['impressions__sum'] or 0
        recent_users = User.objects.order_by('-date_joined')[:5].values('username', 'email', 'date_joined')

        data = {
            "user_stats": {"total_users": total_users, "new_users_today": new_users},
            "post_stats": {"total_posts": total_posts, "posts_today": posts_today},
            "engagement_stats": {"global_likes": total_likes, "global_impressions": total_imp},
            "recent_users": list(recent_users)
        }
        return Response(data)


class AdminExportDataView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        file_format = request.query_params.get('format', 'csv')
        if file_format == 'pdf':
            return self.export_pdf()
        return self.export_csv()

    def export_csv(self):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="system_report.csv"'
        writer = csv.writer(response)
        writer.writerow(['Username', 'Email', 'Date Joined', 'Total Posts', 'Total Likes'])
        users = User.objects.annotate(post_count=Count('post')).all()
        for user in users:
            user_likes = PostAnalytics.objects.filter(user=user).aggregate(Sum('likes'))['likes__sum'] or 0
            writer.writerow([user.username, user.email, user.date_joined, user.post_count, user_likes])
        return response

    def export_pdf(self):
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="system_report.pdf"'
        p = canvas.Canvas(response, pagesize=letter)
        p.setFont("Helvetica-Bold", 16)
        p.drawString(100, 800, "Social Media Manager - System Report")
        p.setFont("Helvetica", 10)
        p.drawString(100, 780, f"Generated on: {timezone.now().strftime('%Y-%m-%d %H:%M')}")

        y = 750
        p.drawString(100, y, f"Total Registered Users: {User.objects.count()}")
        p.drawString(100, y - 20, f"Total Posts Created: {Post.objects.count()}")
        p.line(100, y - 30, 500, y - 30)

        y -= 50
        p.setFont("Helvetica-Bold", 12)
        p.drawString(100, y, "Top Active Users:")
        p.setFont("Helvetica", 10)
        y -= 20
        users = User.objects.annotate(post_count=Count('post')).order_by('-post_count')[:10]

        for user in users:
            p.drawString(100, y, f"- {user.username}: {user.post_count} posts")
            y -= 15
            if y < 50:
                p.showPage()
                y = 800
        p.showPage()
        p.save()
        buffer.seek(0)
        response = HttpResponse(buffer, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="report_{pk}.pdf"'
        return response


class AutoReplyRuleListCreateView(generics.ListCreateAPIView):
    serializer_class = AutoReplyRuleSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return AutoReplyRule.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class SocialAuthUrlView(APIView):
    """
    Generates the OAuth URL to redirect the user to.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        platform = request.query_params.get('platform')
        redirect_uri = request.query_params.get('redirect_uri')

        if not platform or not redirect_uri:
            return Response({"error": "Platform and redirect_uri are required"}, status=400)

        result = OAuthHandler.get_auth_url(platform, redirect_uri, user=request.user)
        if isinstance(result, dict) and "error" in result:
            return Response(result, status=400)

        # For Twitter, we return a dict {url, oauth_token}
        if isinstance(result, dict):
            return Response(result)

        # For others, we return just the URL string
        return Response({"url": result})


# ==========================================
# 1. GROWTH TRACKING & PERFORMANCE REPORTS
# ==========================================

class GrowthTrackingView(generics.ListAPIView):
    """
    GET /api/growth/: List growth snapshots with filtering
    """
    serializer_class = AccountGrowthSnapshotSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = AccountGrowthSnapshot.objects.filter(user=user)

        # Filters
        platform = self.request.query_params.get('platform')
        days = self.request.query_params.get('days', 30)
        account_id = self.request.query_params.get('account_id')

        if platform:
            queryset = queryset.filter(social_account__platform=platform)

        if account_id:
            queryset = queryset.filter(social_account_id=account_id)

        # Date range
        start_date = timezone.now().date() - timedelta(days=int(days))
        queryset = queryset.filter(snapshot_date__gte=start_date)

        return queryset.order_by('-snapshot_date')


class GrowthChartDataView(APIView):
    """
    GET /api/growth/chart/: Returns chart-ready growth data
    Response: {labels: [], datasets: [{label, data, borderColor}]}
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        days = int(request.query_params.get('days', 30))
        platform = request.query_params.get('platform')
        account_id = request.query_params.get('account_id')

        start_date = timezone.now().date() - timedelta(days=days)

        queryset = AccountGrowthSnapshot.objects.filter(
            user=user,
            snapshot_date__gte=start_date
        )

        if platform:
            queryset = queryset.filter(social_account__platform=platform)

        if account_id:
            queryset = queryset.filter(social_account_id=account_id)

        queryset = queryset.order_by('snapshot_date')

        # Build chart data
        labels = []
        followers_data = []
        engagement_data = []

        for snapshot in queryset:
            labels.append(snapshot.snapshot_date.strftime('%Y-%m-%d'))
            followers_data.append(snapshot.followers_count)
            engagement_data.append(round(snapshot.average_engagement_rate, 2))

        data = {
            "labels": labels,
            "datasets": [
                {
                    "label": "Followers",
                    "data": followers_data,
                    "borderColor": "#3b82f6",
                    "yAxisID": "y"
                },
                {
                    "label": "Engagement Rate (%)",
                    "data": engagement_data,
                    "borderColor": "#10b981",
                    "yAxisID": "y1"
                }
            ]
        }

        serializer = GrowthChartDataSerializer(data)
        return Response(serializer.data)


class GeneratePerformanceReportView(APIView):
    """
    POST /api/reports/generate/: Generate a performance report
    Body: {report_type, start_date, end_date, include_pdf}
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        report_type = request.data.get('report_type', 'weekly')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        include_pdf = request.data.get('include_pdf', False)

        # Parse dates
        if start_date:
            start_date = datetime.fromisoformat(start_date).date()
        else:
            # Default to last 7 days for weekly
            start_date = timezone.now().date() - timedelta(days=7)

        if end_date:
            end_date = datetime.fromisoformat(end_date).date()
        else:
            end_date = timezone.now().date()

        # Aggregate analytics data
        analytics_qs = PostAnalytics.objects.filter(
            user=user,
            created_at__date__range=[start_date, end_date]
        )

        aggregates = analytics_qs.aggregate(
            total_posts=Count('id'),
            total_likes=Sum('likes'),
            total_comments=Sum('comments'),
            total_shares=Sum('shares'),
            total_impressions=Sum('impressions')
        )

        # Calculate engagement rate
        total_engagement = (
                (aggregates['total_likes'] or 0) +
                (aggregates['total_comments'] or 0) +
                (aggregates['total_shares'] or 0)
        )
        total_impressions = aggregates['total_impressions'] or 1  # Avoid division by zero
        engagement_rate = (total_engagement / total_impressions) * 100

        # Best performing platform
        platform_stats = analytics_qs.values('platform').annotate(
            total_engagement=Sum(F('likes') + F('comments') + F('shares'))
        ).order_by('-total_engagement').first()

        best_platform = platform_stats['platform'] if platform_stats else 'N/A'

        # Best post type
        post_type_stats = analytics_qs.values('post_type').annotate(
            total_engagement=Sum(F('likes') + F('comments') + F('shares'))
        ).order_by('-total_engagement').first()

        best_post_type = post_type_stats['post_type'] if post_type_stats else 'N/A'

        # Best posting time
        recommended_time = get_best_posting_time(user)

        # Comparison with previous period
        period_length = (end_date - start_date).days
        prev_start = start_date - timedelta(days=period_length)
        prev_end = start_date - timedelta(days=1)

        prev_analytics = PostAnalytics.objects.filter(
            user=user,
            created_at__date__range=[prev_start, prev_end]
        ).aggregate(
            total_likes=Sum('likes'),
            total_comments=Sum('comments'),
            total_shares=Sum('shares')
        )

        comparison_data = {
            "previous_period": {
                "start": str(prev_start),
                "end": str(prev_end),
                "likes": prev_analytics['total_likes'] or 0,
                "comments": prev_analytics['total_comments'] or 0,
                "shares": prev_analytics['total_shares'] or 0
            },
            "change": {
                "likes": ((aggregates['total_likes'] or 0) - (prev_analytics['total_likes'] or 0)),
                "comments": ((aggregates['total_comments'] or 0) - (prev_analytics['total_comments'] or 0)),
                "shares": ((aggregates['total_shares'] or 0) - (prev_analytics['total_shares'] or 0))
            }
        }

        # Create report
        report = PerformanceReport.objects.create(
            user=user,
            report_type=report_type,
            start_date=start_date,
            end_date=end_date,
            total_posts=aggregates['total_posts'] or 0,
            total_likes=aggregates['total_likes'] or 0,
            total_comments=aggregates['total_comments'] or 0,
            total_shares=aggregates['total_shares'] or 0,
            total_impressions=aggregates['total_impressions'] or 0,
            average_engagement_rate=round(engagement_rate, 2),
            best_performing_platform=best_platform,
            best_performing_post_type=best_post_type,
            recommended_posting_time=recommended_time,
            comparison_data=comparison_data
        )

        # Generate PDF if requested
        if include_pdf:
            pdf_path = self._generate_pdf_report(report)
            report.pdf_file = pdf_path
            report.save()

        serializer = PerformanceReportSerializer(report)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def _generate_pdf_report(self, report):
        """Generate PDF for the report"""
        # TODO: Implement comprehensive PDF generation with charts
        return None


class PerformanceReportListView(generics.ListAPIView):
    """
    GET /api/reports/: List all generated reports
    """
    serializer_class = PerformanceReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PerformanceReport.objects.filter(user=self.request.user)


# ==========================================
# 2. TEAM & ORGANIZATION MANAGEMENT
# ==========================================

class OrganizationListCreateView(generics.ListCreateAPIView):
    """
    GET /api/organizations/: List user's organizations
    POST /api/organizations/: Create new organization
    """
    serializer_class = OrganizationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return Organization.objects.filter(
            Q(owner=user) | Q(members=user)
        ).distinct()

    def perform_create(self, serializer):
        org = serializer.save(owner=self.request.user)

        # Automatically add owner as admin member
        OrganizationMember.objects.create(
            user=self.request.user,
            organization=org,
            role='owner',
            can_create_posts=True,
            can_delete_posts=True,
            can_manage_accounts=True,
            can_view_analytics=True,
            can_manage_team=True
        )


class OrganizationDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PUT/DELETE /api/organizations/<id>/
    """
    serializer_class = OrganizationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return Organization.objects.filter(
            Q(owner=user) | Q(members=user)
        ).distinct()


class InviteTeamMemberView(APIView):
    """
    POST /api/organizations/<org_id>/invite/
    Body: {email, role}
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, org_id):
        import uuid
        from django.core.mail import send_mail
        from django.utils import timezone
        from datetime import timedelta
        from .models import OrganizationInvitation

        user = request.user
        email = request.data.get('email')
        role = request.data.get('role', 'viewer')

        if not email:
            return Response({"error": "Email is required"}, status=400)

        try:
            org = Organization.objects.get(id=org_id)
        except Organization.DoesNotExist:
            return Response({"error": "Organization not found"}, status=404)

        # Check permission
        if org.owner != user:
            try:
                member = OrganizationMember.objects.get(user=user, organization=org)
                if not member.can_manage_team:
                    return Response({"error": "No permission to invite"}, status=403)
            except OrganizationMember.DoesNotExist:
                return Response({"error": "Not a member"}, status=403)

        # Check if already a member
        if User.objects.filter(email=email).exists():
            invited_user = User.objects.get(email=email)
            if OrganizationMember.objects.filter(user=invited_user, organization=org).exists():
                return Response({"error": "User is already a member"}, status=400)

        # Create invitation token
        token = uuid.uuid4().hex + uuid.uuid4().hex
        expires_at = timezone.now() + timedelta(days=7)

        # Delete old pending invite for same email
        OrganizationInvitation.objects.filter(
            organization=org, email=email, accepted=False
        ).delete()

        invite = OrganizationInvitation.objects.create(
            organization=org,
            invited_by=user,
            email=email,
            role=role,
            token=token,
            expires_at=expires_at
        )

        # Send invite email
        accept_url = f"http://127.0.0.1:8000/accept-invite/{token}/"
        try:
            send_mail(
                subject=f"You're invited to join {org.name} on SocialSync",
                message=f"""Hello,

{user.username} has invited you to join {org.name} on SocialSync as a {role}.

Click the link below to accept the invitation:
{accept_url}

This invitation expires in 7 days.

Best regards,
SocialSync Team""",
                from_email="ihteshamm480@gmail.com",
                recipient_list=[email],
                fail_silently=False,
            )
            return Response({"message": f"Invitation sent to {email}"}, status=201)
        except Exception as e:
            invite.delete()
            logger.error(f"Email failed: {e}")
            return Response({"error": f"Failed to send email: {str(e)}"}, status=500)

    def get(self, request, org_id):
        from .models import OrganizationInvitation
        try:
            org = Organization.objects.get(id=org_id)
        except Organization.DoesNotExist:
            return Response({"error": "Not found"}, status=404)
        invites = OrganizationInvitation.objects.filter(organization=org, accepted=False)
        data = [{"id": i.id, "email": i.email, "role": i.role, "created_at": str(i.created_at), "expires_at": str(i.expires_at)} for i in invites]
        return Response(data)


class AcceptInviteView(APIView):
    """
    GET /api/invitations/<token>/accept/
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request, token):
        from .models import OrganizationInvitation
        from django.utils import timezone

        try:
            invite = OrganizationInvitation.objects.get(token=token, accepted=False)
        except OrganizationInvitation.DoesNotExist:
            return Response({"error": "Invalid or expired invitation"}, status=404)

        if invite.is_expired():
            return Response({"error": "Invitation has expired"}, status=400)

        # Check if user exists
        try:
            invited_user = User.objects.get(email=invite.email)
        except User.DoesNotExist:
            # Return info to register first
            return Response({
                "message": "Please register first",
                "email": invite.email,
                "org": invite.organization.name,
                "token": token
            }, status=200)

        # Add to organization
        member, created = OrganizationMember.objects.get_or_create(
            user=invited_user,
            organization=invite.organization,
            defaults={
                'role': invite.role,
                'can_create_posts': True,
                'can_view_analytics': True,
                'invited_by': invite.invited_by
            }
        )

        invite.accepted = True
        invite.save()

        # Redirect to login
        from django.http import HttpResponseRedirect
        return HttpResponseRedirect('/login/?invited=1')


class RemoveTeamMemberView(APIView):
    """
    DELETE /api/organizations/<org_id>/members/<member_id>/
    """
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, org_id, member_id):
        user = request.user

        try:
            org = Organization.objects.get(id=org_id)
            requester = OrganizationMember.objects.get(user=user, organization=org)

            if not requester.can_manage_team and org.owner != user:
                return Response(
                    {"error": "You don't have permission to remove members"},
                    status=status.HTTP_403_FORBIDDEN
                )

            member_to_remove = OrganizationMember.objects.get(id=member_id, organization=org)

            # Can't remove owner
            if member_to_remove.role == 'owner':
                return Response(
                    {"error": "Cannot remove organization owner"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Audit log
            AuditLog.objects.create(
                user=user,
                organization=org,
                action='user_removed',
                resource_type='OrganizationMember',
                resource_id=member_to_remove.id,
                old_value={'user_id': member_to_remove.user.id, 'role': member_to_remove.role}
            )

            member_to_remove.delete()

            return Response(status=status.HTTP_204_NO_CONTENT)

        except (Organization.DoesNotExist, OrganizationMember.DoesNotExist):
            return Response(
                {"error": "Not found"},
                status=status.HTTP_404_NOT_FOUND
            )


class UpdateMemberRoleView(APIView):
    """
    PATCH /api/organizations/<org_id>/members/<member_id>/role/
    Body: {role, permissions}
    """
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, org_id, member_id):
        user = request.user

        try:
            org = Organization.objects.get(id=org_id)

            # Only owner or admins can change roles
            if org.owner != user:
                requester = OrganizationMember.objects.get(user=user, organization=org)
                if not requester.can_manage_team:
                    return Response(
                        {"error": "You don't have permission to change roles"},
                        status=status.HTTP_403_FORBIDDEN
                    )

            member = OrganizationMember.objects.get(id=member_id, organization=org)

            old_role = member.role

            # Update role and permissions
            if 'role' in request.data:
                member.role = request.data['role']

            if 'can_create_posts' in request.data:
                member.can_create_posts = request.data['can_create_posts']
            if 'can_delete_posts' in request.data:
                member.can_delete_posts = request.data['can_delete_posts']
            if 'can_manage_accounts' in request.data:
                member.can_manage_accounts = request.data['can_manage_accounts']
            if 'can_view_analytics' in request.data:
                member.can_view_analytics = request.data['can_view_analytics']
            if 'can_manage_team' in request.data:
                member.can_manage_team = request.data['can_manage_team']

            member.save()

            # Audit log
            AuditLog.objects.create(
                user=user,
                organization=org,
                action='role_changed',
                resource_type='OrganizationMember',
                resource_id=member.id,
                old_value={'role': old_role},
                new_value={'role': member.role}
            )

            return Response(OrganizationMemberSerializer(member).data)

        except (Organization.DoesNotExist, OrganizationMember.DoesNotExist):
            return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)


# ==========================================
# 3. CONTENT LIBRARY & ASSET MANAGEMENT
# ==========================================

class MediaAssetListCreateView(generics.ListCreateAPIView):
    """
    GET /api/media-library/: List media assets
    POST /api/media-library/: Upload new asset
    """
    serializer_class = MediaAssetSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = MediaAsset.objects.filter(user=user)

        # Filters
        asset_type = self.request.query_params.get('asset_type')
        folder = self.request.query_params.get('folder')
        tags = self.request.query_params.getlist('tags')

        if asset_type:
            queryset = queryset.filter(asset_type=asset_type)
        if folder:
            queryset = queryset.filter(folder=folder)
        if tags:
            queryset = queryset.filter(tags__contains=tags)

        return queryset

    def perform_create(self, serializer):
        file = self.request.FILES.get('file')

        # Calculate file metadata
        file_size = file.size if file else 0
        file_format = file.name.split('.')[-1] if file else ''

        serializer.save(
            user=self.request.user,
            file_size=file_size,
            file_format=file_format
        )


class MediaAssetDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PUT/DELETE /api/media-library/<id>/
    """
    serializer_class = MediaAssetSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return MediaAsset.objects.filter(user=self.request.user)


class ContentTemplateListCreateView(generics.ListCreateAPIView):
    """
    GET /api/templates/: List content templates
    POST /api/templates/: Create new template
    """
    serializer_class = ContentTemplateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = ContentTemplate.objects.filter(user=user)

        # Filters
        template_type = self.request.query_params.get('template_type')
        category = self.request.query_params.get('category')

        if template_type:
            queryset = queryset.filter(template_type=template_type)
        if category:
            queryset = queryset.filter(category=category)

        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ContentTemplateDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PUT/DELETE /api/templates/<id>/
    """
    serializer_class = ContentTemplateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return ContentTemplate.objects.filter(user=self.request.user)


# ==========================================
# 4. ENHANCED POST MANAGEMENT
# ==========================================

class PostQueueListCreateView(generics.ListCreateAPIView):
    """
    GET /api/post-queues/: List post queues
    POST /api/post-queues/: Create new queue
    """
    serializer_class = PostQueueSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PostQueue.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class PostQueueDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PUT/DELETE /api/post-queues/<id>/
    """
    serializer_class = PostQueueSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PostQueue.objects.filter(user=self.request.user)


class AddPostToQueueView(APIView):
    """
    POST /api/post-queues/<queue_id>/add-post/
    Body: {post_id}
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, queue_id):
        user = request.user
        post_id = request.data.get('post_id')

        try:
            queue = PostQueue.objects.get(id=queue_id, user=user)
            post = Post.objects.get(id=post_id, user=user)

            # Get next position
            last_position = QueuedPost.objects.filter(queue=queue).aggregate(
                Max('position')
            )['position__max'] or -1

            next_position = last_position + 1

            # Add to queue
            queued_post = QueuedPost.objects.create(
                queue=queue,
                post=post,
                position=next_position
            )

            # Calculate posting time
            # TODO: Implement AI-based scheduling

            return Response(
                QueuedPostSerializer(queued_post).data,
                status=status.HTTP_201_CREATED
            )

        except (PostQueue.DoesNotExist, Post.DoesNotExist):
            return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)


class PostVersionHistoryView(generics.ListAPIView):
    """
    GET /api/posts/<post_id>/versions/: List post version history
    """
    serializer_class = PostVersionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        post_id = self.kwargs['post_id']
        return PostVersion.objects.filter(post_id=post_id, post__user=self.request.user)


# ==========================================
# 5. ENGAGEMENT & COMMENT MANAGEMENT
# ==========================================

class UnifiedInboxView(generics.ListAPIView):
    """
    GET /api/inbox/: Unified inbox showing all comments across platforms
    Filters: platform, sentiment, is_replied, priority
    """
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Comment.objects.filter(user=user)

        # Filters
        platform = self.request.query_params.get('platform')
        sentiment = self.request.query_params.get('sentiment')
        is_replied = self.request.query_params.get('is_replied')
        priority = self.request.query_params.get('priority')
        is_flagged = self.request.query_params.get('is_flagged')

        if platform:
            queryset = queryset.filter(platform=platform)
        if sentiment:
            queryset = queryset.filter(sentiment=sentiment)
        if is_replied is not None:
            queryset = queryset.filter(is_replied=is_replied.lower() == 'true')
        if priority:
            queryset = queryset.filter(priority=int(priority))
        if is_flagged is not None:
            queryset = queryset.filter(is_flagged=is_flagged.lower() == 'true')

        # Sort by priority and date
        return queryset.order_by('priority', '-created_at')


class ReplyToCommentView(APIView):
    """
    POST /api/inbox/<comment_id>/reply/
    Body: {reply_text}
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, comment_id):
        user = request.user
        reply_text = request.data.get('reply_text')

        if not reply_text:
            return Response(
                {"error": "reply_text is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            comment = Comment.objects.get(id=comment_id, user=user)

            if comment.is_replied:
                return Response(
                    {"error": "Comment already replied to"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Get social account
            account = SocialAccount.objects.filter(
                user=user,
                platform=comment.platform
            ).first()

            if not account:
                return Response(
                    {"error": f"No connected {comment.platform} account found"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Post reply using services
            from .services import SocialMediaGateway

            success = False
            error_msg = None

            if comment.platform == 'facebook':
                result = SocialMediaGateway.reply_to_facebook_comment(
                    account.access_token,
                    comment.comment_id,
                    reply_text
                )
                success = result.get('success', False)
                error_msg = result.get('error')

            elif comment.platform == 'instagram':
                # TODO: Implement Instagram comment reply
                error_msg = "Instagram comment reply not yet implemented"

            elif comment.platform == 'twitter':
                # TODO: Implement Twitter reply
                error_msg = "Twitter reply not yet implemented"

            elif comment.platform == 'linkedin':
                # TODO: Implement LinkedIn reply
                error_msg = "LinkedIn reply not yet implemented"

            if success:
                # Update comment
                comment.is_replied = True
                comment.replied_at = timezone.now()
                comment.reply_text = reply_text
                comment.save()

                return Response(
                    CommentSerializer(comment).data,
                    status=status.HTTP_200_OK
                )
            else:
                return Response(
                    {"error": error_msg or "Failed to post reply"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

        except Comment.DoesNotExist:
            return Response(
                {"error": "Comment not found"},
                status=status.HTTP_404_NOT_FOUND
            )


class BulkReplyView(APIView):
    """
    POST /api/inbox/bulk-reply/
    Body: {comment_ids: [], reply_text: str, use_template: int (optional)}
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        serializer = BulkReplySerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        comment_ids = serializer.validated_data['comment_ids']
        reply_text = serializer.validated_data.get('reply_text')
        template_id = serializer.validated_data.get('use_template')

        # If using template, fetch it
        if template_id:
            try:
                template = SavedReply.objects.get(id=template_id, user=user)
                reply_text = template.content
                template.usage_count += 1
                template.save()
            except SavedReply.DoesNotExist:
                return Response(
                    {"error": "Template not found"},
                    status=status.HTTP_404_NOT_FOUND
                )

        # Reply to all comments
        results = []
        for comment_id in comment_ids:
            try:
                comment = Comment.objects.get(id=comment_id, user=user)

                if comment.is_replied:
                    results.append({
                        "comment_id": comment_id,
                        "success": False,
                        "error": "Already replied"
                    })
                    continue

                # TODO: Implement actual reply logic per platform
                # For now, just mark as replied
                comment.is_replied = True
                comment.replied_at = timezone.now()
                comment.reply_text = reply_text
                comment.save()

                results.append({
                    "comment_id": comment_id,
                    "success": True
                })

            except Comment.DoesNotExist:
                results.append({
                    "comment_id": comment_id,
                    "success": False,
                    "error": "Comment not found"
                })

        return Response({"results": results}, status=status.HTTP_200_OK)


class FlagCommentView(APIView):
    """
    POST /api/inbox/<comment_id>/flag/
    Body: {reason: str}
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, comment_id):
        user = request.user
        reason = request.data.get('reason', 'Flagged for review')

        try:
            comment = Comment.objects.get(id=comment_id, user=user)
            comment.is_flagged = True
            comment.flagged_reason = reason
            comment.save()

            return Response(CommentSerializer(comment).data)

        except Comment.DoesNotExist:
            return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)


class SavedReplyListCreateView(generics.ListCreateAPIView):
    """
    GET /api/saved-replies/: List saved reply templates
    POST /api/saved-replies/: Create new template
    """
    serializer_class = SavedReplySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = SavedReply.objects.filter(user=user)

        category = self.request.query_params.get('category')
        if category:
            queryset = queryset.filter(category=category)

        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class SavedReplyDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PUT/DELETE /api/saved-replies/<id>/
    """
    serializer_class = SavedReplySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SavedReply.objects.filter(user=self.request.user)


# ==========================================
# 6. COMPETITOR ANALYSIS
# ==========================================

class CompetitorAccountListCreateView(generics.ListCreateAPIView):
    """
    GET /api/competitors/: List tracked competitors
    POST /api/competitors/: Add new competitor to track
    """
    serializer_class = CompetitorAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = CompetitorAccount.objects.filter(user=user)

        platform = self.request.query_params.get('platform')
        if platform:
            queryset = queryset.filter(platform=platform)

        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CompetitorAccountDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PUT/DELETE /api/competitors/<id>/
    """
    serializer_class = CompetitorAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CompetitorAccount.objects.filter(user=self.request.user)


class CompetitorSnapshotsView(generics.ListAPIView):
    """
    GET /api/competitors/<competitor_id>/snapshots/: View competitor growth over time
    """
    serializer_class = CompetitorSnapshotSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        competitor_id = self.kwargs['competitor_id']
        days = int(self.request.query_params.get('days', 30))

        start_date = timezone.now().date() - timedelta(days=days)

        return CompetitorSnapshot.objects.filter(
            competitor_id=competitor_id,
            competitor__user=self.request.user,
            snapshot_date__gte=start_date
        ).order_by('snapshot_date')


class CompetitorComparisonView(APIView):
    """
    GET /api/competitors/compare/: Compare your performance vs competitors
    Query params: competitor_ids (comma-separated)
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        competitor_ids = request.query_params.get('competitor_ids', '').split(',')

        if not competitor_ids or competitor_ids == ['']:
            return Response(
                {"error": "competitor_ids parameter required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Get your metrics
        your_growth = AccountGrowthSnapshot.objects.filter(user=user).order_by('-snapshot_date').first()

        if not your_growth:
            return Response(
                {"error": "No growth data found for your account"},
                status=status.HTTP_404_NOT_FOUND
            )

        your_metrics = {
            "followers": your_growth.followers_count,
            "engagement_rate": round(your_growth.average_engagement_rate, 2),
            "posts_count": your_growth.posts_count
        }

        # Compare with each competitor
        comparisons = []

        for comp_id in competitor_ids:
            try:
                competitor = CompetitorAccount.objects.get(id=int(comp_id), user=user)
                latest_snapshot = competitor.snapshots.order_by('-snapshot_date').first()

                if not latest_snapshot:
                    continue

                comp_metrics = {
                    "followers": latest_snapshot.followers_count,
                    "engagement_rate": round(latest_snapshot.average_engagement_rate, 2),
                    "posts_count": latest_snapshot.posts_count
                }

                # Calculate differences
                difference = {
                    "followers": your_metrics["followers"] - comp_metrics["followers"],
                    "engagement_rate": round(your_metrics["engagement_rate"] - comp_metrics["engagement_rate"], 2),
                    "posts_count": your_metrics["posts_count"] - comp_metrics["posts_count"]
                }

                comparisons.append({
                    "competitor_name": competitor.competitor_name,
                    "your_metrics": your_metrics,
                    "competitor_metrics": comp_metrics,
                    "difference": difference
                })

            except (CompetitorAccount.DoesNotExist, ValueError):
                continue

        serializer = CompetitorComparisonSerializer(comparisons, many=True)
        return Response(serializer.data)


# ==========================================
# 7. ADVANCED ANALYTICS
# ==========================================

class AdvancedAnalyticsSummaryView(APIView):
    """
    GET /api/analytics/advanced/: Comprehensive analytics dashboard
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        platform = request.query_params.get('platform', None)
        days = int(request.query_params.get('days', 30))

        start_date = timezone.now() - timedelta(days=days)

        # Overview metrics
        base_qs = PostAnalytics.objects.filter(user=user, created_at__gte=start_date)
        if platform:
            base_qs = base_qs.filter(platform=platform)
        total_analytics = base_qs.aggregate(
            total_posts=Count('id'),
            total_likes=Sum('likes'),
            total_comments=Sum('comments'),
            total_shares=Sum('shares'),
            total_impressions=Sum('impressions')
        )

        total_engagement = (
                (total_analytics['total_likes'] or 0) +
                (total_analytics['total_comments'] or 0) +
                (total_analytics['total_shares'] or 0)
        )

        avg_engagement_rate = 0
        total_posts = total_analytics['total_posts'] or 0
        if total_posts > 0:
            avg_engagement_rate = round(
                (total_engagement / total_posts),
                2
            )

        overview = {
            "total_posts": total_analytics['total_posts'] or 0,
            "total_engagement": total_engagement,
            "average_engagement_rate": avg_engagement_rate,
            "total_impressions": total_analytics['total_impressions'] or 0
        }

        # Platform breakdown
        platform_stats = base_qs.values('platform').annotate(
            posts=Count('id'),
            likes=Sum('likes'),
            comments=Sum('comments'),
            shares=Sum('shares'),
            impressions=Sum('impressions')
        )

        platform_breakdown = {}
        for stat in platform_stats:
            platform = stat['platform']
            engagement = (stat['likes'] or 0) + (stat['comments'] or 0) + (stat['shares'] or 0)
            eng_rate = 0
            if stat['impressions']:
                eng_rate = round((engagement / stat['impressions']) * 100, 2)

            platform_breakdown[platform] = {
                "posts": stat['posts'],
                "engagement": engagement,
                "engagement_rate": eng_rate,
                "impressions": stat['impressions'] or 0
            }

        # Engagement trends (daily)
        daily_trends = base_qs.annotate(
            date=TruncDate('created_at')
        ).values('date').annotate(
            engagement=Sum(F('likes') + F('comments') + F('shares'))
        ).order_by('date')

        engagement_trends = [
            {
                "date": trend['date'].strftime('%Y-%m-%d'),
                "engagement": trend['engagement']
            }
            for trend in daily_trends
        ]

        # Top performing posts
        top_posts_qs = PostAnalytics.objects.filter(
            user=user,
            created_at__gte=start_date
        ).annotate(
            engagement_score=F('likes') + F('comments') * 2 + F('shares') * 3
        ).order_by('-engagement_score')[:5]

        top_posts = [
            {
                "post_id": post.post_id,
                "platform": post.platform,
                "post_type": post.post_type,
                "likes": post.likes,
                "comments": post.comments,
                "shares": post.shares,
                "engagement_score": post.likes + (post.comments * 2) + (post.shares * 3)
            }
            for post in top_posts_qs
        ]

        # Audience insights
        audience_insights = {
            "most_active_time": get_best_posting_time(user),
            "best_platform": max(platform_breakdown.items(), key=lambda x: x[1]['engagement_rate'])[
                0] if platform_breakdown else "N/A",
            "best_post_type": "N/A"  # TODO: Implement
        }

        # Recommendations
        recommendations = []

        # Check posting frequency
        posts_per_day = (total_analytics['total_posts'] or 0) / days
        if posts_per_day < 1:
            recommendations.append("Consider increasing posting frequency to at least once per day")

        # Check engagement rate
        if avg_engagement_rate < 2:
            recommendations.append(
                "Your engagement rate is below average. Try posting at peak times and use more engaging content")

        # Platform recommendation
        if platform_breakdown:
            best_platform = max(platform_breakdown.items(), key=lambda x: x[1]['engagement_rate'])[0]
            recommendations.append(
                f"{best_platform.capitalize()} performs best for you. Consider focusing more content there")

        data = {
            "overview": overview,
            "platform_breakdown": platform_breakdown,
            "engagement_trends": engagement_trends,
            "top_posts": top_posts,
            "audience_insights": audience_insights,
            "recommendations": recommendations
        }

        serializer = AdvancedAnalyticsSummarySerializer(data)
        return Response(serializer.data)


class EngagementRateCalculationView(APIView):
    """
    GET /api/analytics/engagement-rate/: Calculate engagement rates for all posts
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        platform = request.query_params.get('platform')

        queryset = PostAnalytics.objects.filter(user=user)

        if platform:
            queryset = queryset.filter(platform=platform)

        results = []
        for analytics in queryset:
            engagement = analytics.likes + analytics.comments + analytics.shares
            engagement_rate = 0

            if analytics.impressions > 0:
                engagement_rate = round((engagement / analytics.impressions) * 100, 2)

            results.append({
                "platform": analytics.platform,
                "post_id": analytics.post_id,
                "engagement_rate": engagement_rate,
                "likes": analytics.likes,
                "comments": analytics.comments,
                "shares": analytics.shares,
                "impressions": analytics.impressions
            })

        serializer = EngagementRateSerializer(results, many=True)
        return Response(serializer.data)


class PlatformComparisonView(APIView):
    """
    GET /api/analytics/platform-comparison/: Compare performance across platforms
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        days = int(request.query_params.get('days', 30))

        start_date = timezone.now() - timedelta(days=days)

        platforms = PostAnalytics.objects.filter(
            user=user,
            created_at__gte=start_date
        ).values('platform').annotate(
            total_posts=Count('id'),
            total_engagement=Sum(F('likes') + F('comments') + F('shares')),
            total_impressions=Sum('impressions')
        )

        results = []
        for platform_data in platforms:
            platform = platform_data['platform']
            total_posts = platform_data['total_posts']
            total_engagement = platform_data['total_engagement'] or 0
            total_impressions = platform_data['total_impressions'] or 1

            avg_engagement_rate = round((total_engagement / total_impressions) * 100, 2)

            # Get follower growth
            growth = AccountGrowthSnapshot.objects.filter(
                user=user,
                social_account__platform=platform,
                snapshot_date__gte=start_date.date()
            ).aggregate(
                total_growth=Sum('net_growth')
            )

            follower_growth = growth['total_growth'] or 0

            results.append({
                "platform": platform,
                "total_posts": total_posts,
                "total_engagement": total_engagement,
                "average_engagement_rate": avg_engagement_rate,
                "follower_growth": follower_growth
            })

        serializer = PlatformComparisonSerializer(results, many=True)
        return Response(serializer.data)


# ==========================================
# 8. GOALS & CUSTOM METRICS
# ==========================================

class GoalListCreateView(generics.ListCreateAPIView):
    """
    GET /api/goals/: List goals
    POST /api/goals/: Create new goal
    """
    serializer_class = GoalSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Goal.objects.filter(user=user)

        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class GoalDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PUT/DELETE /api/goals/<id>/
    """
    serializer_class = GoalSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Goal.objects.filter(user=self.request.user)


class CustomMetricListCreateView(generics.ListCreateAPIView):
    """
    GET /api/custom-metrics/: List custom metrics
    POST /api/custom-metrics/: Create new custom metric
    """
    serializer_class = CustomMetricSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CustomMetric.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class CustomMetricDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PUT/DELETE /api/custom-metrics/<id>/
    """
    serializer_class = CustomMetricSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CustomMetric.objects.filter(user=self.request.user)


# ==========================================
# 9. AUDIT LOGS
# ==========================================

class AuditLogListView(generics.ListAPIView):
    """
    GET /api/audit-logs/: View audit trail
    (Admin or organization owner only)
    """
    serializer_class = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        # Get logs for user's own actions
        queryset = AuditLog.objects.filter(user=user)

        # If user is org owner, include org logs
        owned_orgs = Organization.objects.filter(owner=user)
        if owned_orgs.exists():
            org_logs = AuditLog.objects.filter(organization__in=owned_orgs)
            queryset = queryset | org_logs

        # Filters
        action = self.request.query_params.get('action')
        resource_type = self.request.query_params.get('resource_type')

        if action:
            queryset = queryset.filter(action=action)
        if resource_type:
            queryset = queryset.filter(resource_type=resource_type)

        return queryset.distinct().order_by('-timestamp')

class PerformanceReportDetailView(generics.RetrieveDestroyAPIView):
    """
    GET/DELETE /api/reports/<pk>/
    """
    serializer_class = PerformanceReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PerformanceReport.objects.filter(user=self.request.user)


class PerformanceReportDownloadView(APIView):
    """
    GET /api/reports/<pk>/download/: Download report as PDF
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        from io import BytesIO
        try:
            report = PerformanceReport.objects.get(pk=pk, user=request.user)
        except PerformanceReport.DoesNotExist:
            return Response({"error": "Report not found"}, status=404)

        buffer = BytesIO()
        p = canvas.Canvas(buffer, pagesize=letter)
        p.setFont("Helvetica-Bold", 18)
        p.drawString(100, 780, "SocialSync - Performance Report")
        p.setFont("Helvetica", 12)
        p.drawString(100, 750, f"Type: {report.report_type.title()}")
        p.drawString(100, 730, f"Period: {report.start_date} to {report.end_date}")
        p.drawString(100, 700, f"Total Posts: {report.total_posts}")
        p.drawString(100, 680, f"Total Likes: {report.total_likes}")
        p.drawString(100, 660, f"Total Comments: {report.total_comments}")
        p.drawString(100, 640, f"Total Shares: {report.total_shares}")
        p.drawString(100, 620, f"Total Impressions: {report.total_impressions}")
        p.drawString(100, 600, f"Avg Engagement Rate: {report.average_engagement_rate}%")
        p.drawString(100, 580, f"Best Platform: {report.best_performing_platform}")
        p.drawString(100, 560, f"Best Post Type: {report.best_performing_post_type}")
        p.drawString(100, 540, f"Recommended Posting Time: {report.recommended_posting_time}")
        p.drawString(100, 510, f"Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M')}")
        p.showPage()
        p.save()
        buffer.seek(0)
        response = HttpResponse(buffer, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="report_{pk}.pdf"'
        return response
