from django.db import models
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.utils import timezone
from django_cryptography.fields import encrypt


# -------------------------------
# Custom User Model
# -------------------------------
class User(AbstractUser):
    """
    Custom user model to allow future extensions (e.g., bio, phone number).
    """
    profile_picture = models.ImageField(upload_to='profiles/', null=True, blank=True)

    def __str__(self):
        return self.username


# -------------------------------
# Social Media Accounts
# -------------------------------
class SocialAccount(models.Model):
    SOCIAL_CHOICES = (
        ('twitter', 'Twitter'),
        ('instagram', 'Instagram'),
        ('facebook', 'Facebook'),
        ('linkedin', 'LinkedIn'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='social_accounts')
    platform = models.CharField(max_length=20, choices=SOCIAL_CHOICES)

    social_id = models.CharField(max_length=255)
    username = models.CharField(max_length=255, blank=True)

    access_token = encrypt(models.TextField())
    access_token_secret = encrypt(models.TextField(blank=True, null=True))
    refresh_token = encrypt(models.TextField(blank=True, null=True))
    token_expiry = models.DateTimeField(blank=True, null=True)

    meta_data = models.JSONField(default=dict, blank=True)
    connected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'platform', 'social_id')

    def __str__(self):
        return f"{self.platform} - {self.username or self.social_id}"

# -------------------------------
# Posts (Content Management)
# -------------------------------
class Post(models.Model):
    """
    Represents a social media post that can be drafted, scheduled, or posted.
    """
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('scheduled', 'Scheduled'),
        ('posted', 'Posted'),
        ('failed', 'Failed'),
        ('partially_failed', 'Partially Failed'),
    ]

    # FIX: Changed 'User' to settings.AUTH_USER_MODEL to prevent circular import/registry issues
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    content = models.TextField()
    media = models.FileField(upload_to='posts_media', null=True, blank=True)

    target_accounts = models.ManyToManyField(SocialAccount, related_name='scheduled_posts')

    scheduled_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')

    posting_results = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        # We can still access .username because the ForeignKey resolves to the User model object
        return f"{self.user.username} - {self.status}"

    def clean(self):
        """Validate that scheduled_time is in the future"""
        if self.scheduled_time and self.scheduled_time < timezone.now():
            raise ValidationError("Scheduled time must be in the future")


# -------------------------------
# Post Analytics (Reporting)
# -------------------------------
class PostAnalytics(models.Model):
    """
    Stores performance metrics for a specific post on a specific platform.
    """
    POST_TYPE_CHOICES = (
        ('post', 'Post'),
        ('reel', 'Reel'),
        ('story', 'Story'),
        ('tweet', 'Tweet'),
        ('image', 'Image'),
        ('video', 'Video'),
        ('text', 'Text'),
        ('link', 'Link'),
    )

    PLATFORM_CHOICES = (
        ('twitter', 'Twitter'),
        ('instagram', 'Instagram'),
        ('facebook', 'Facebook'),
        ('linkedin', 'LinkedIn'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='analytics')
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    post_type = models.CharField(max_length=20, choices=POST_TYPE_CHOICES)

    post_id = models.CharField(max_length=100)

    likes = models.IntegerField(default=0)
    comments = models.IntegerField(default=0)
    shares = models.IntegerField(default=0)
    impressions = models.IntegerField(default=0)

    created_at = models.DateTimeField()
    fetched_at = models.DateTimeField(auto_now=True)

    replied_comment_ids = models.JSONField(default=list, blank=True)

    class Meta:
        unique_together = ('platform', 'post_id')
        indexes = [models.Index(fields=['platform', 'post_id'])]
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} | {self.platform} | {self.post_id}"


# -------------------------------
# Notifications
# -------------------------------
class Notification(models.Model):
    TYPE_CHOICES = (
        ('info', 'Info'),
        ('success', 'Success'),
        ('warning', 'Warning'),
        ('error', 'Error'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    notification_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='info')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} - {self.notification_type}"


# -------------------------------
# Auto Reply Automation
# -------------------------------
class AutoReplyRule(models.Model):
    """
    Rules for the Automation Engine to reply to comments automatically.
    """
    # FIX: Changed 'User' to settings.AUTH_USER_MODEL
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    keyword = models.CharField(max_length=50)
    reply_content = models.TextField()
    platform = models.CharField(max_length=20, choices=SocialAccount.SOCIAL_CHOICES)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} - {self.keyword}"


# -------------------------------
# Daily Analytics Snapshot (For Graphs)
# -------------------------------
class DailyAnalyticsSnapshot(models.Model):
    """
    Stores a daily freeze of analytics to generate time-series graphs.
    """
    analytics_parent = models.ForeignKey(PostAnalytics, on_delete=models.CASCADE, related_name='snapshots')
    date = models.DateField()

    likes = models.IntegerField(default=0)
    comments = models.IntegerField(default=0)
    shares = models.IntegerField(default=0)

    class Meta:
        unique_together = ('analytics_parent', 'date')
        ordering = ['date']

    def __str__(self):
        return f"{self.date} - {self.analytics_parent.platform}"


# ==========================================
# 1. GROWTH TRACKING & PERFORMANCE
# ==========================================

class AccountGrowthSnapshot(models.Model):
    """
    Daily snapshot of account follower/subscriber counts for growth tracking.
    Allows plotting growth curves over time.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='growth_snapshots')
    social_account = models.ForeignKey('SocialAccount', on_delete=models.CASCADE, related_name='growth_data')

    # Metrics
    followers_count = models.IntegerField(default=0, help_text="Total followers at snapshot time")
    following_count = models.IntegerField(default=0, help_text="Accounts following")
    posts_count = models.IntegerField(default=0, help_text="Total posts published")

    # Growth calculations (vs previous snapshot)
    followers_gained = models.IntegerField(default=0, help_text="New followers since last snapshot")
    followers_lost = models.IntegerField(default=0, help_text="Unfollows since last snapshot")
    net_growth = models.IntegerField(default=0, help_text="followers_gained - followers_lost")
    growth_rate = models.FloatField(default=0.0, help_text="Percentage growth rate")

    # Engagement metrics
    average_engagement_rate = models.FloatField(default=0.0, help_text="Avg engagement % for period")
    average_reach = models.IntegerField(default=0, help_text="Average impressions per post")

    snapshot_date = models.DateField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('social_account', 'snapshot_date')
        ordering = ['-snapshot_date']
        indexes = [
            models.Index(fields=['user', 'snapshot_date']),
            models.Index(fields=['social_account', 'snapshot_date']),
        ]

    def __str__(self):
        return f"{self.social_account.platform} - {self.snapshot_date}: {self.followers_count} followers"


class PerformanceReport(models.Model):
    """
    Generated performance reports comparing metrics across time periods.
    E.g., "This Week vs Last Week", "Monthly Performance"
    """
    REPORT_TYPE_CHOICES = [
        ('daily', 'Daily Report'),
        ('weekly', 'Weekly Report'),
        ('monthly', 'Monthly Report'),
        ('quarterly', 'Quarterly Report'),
        ('custom', 'Custom Date Range'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='performance_reports')
    report_type = models.CharField(max_length=20, choices=REPORT_TYPE_CHOICES)

    # Time period
    start_date = models.DateField()
    end_date = models.DateField()

    # Aggregated metrics
    total_posts = models.IntegerField(default=0)
    total_likes = models.IntegerField(default=0)
    total_comments = models.IntegerField(default=0)
    total_shares = models.IntegerField(default=0)
    total_impressions = models.IntegerField(default=0)

    # Calculated insights
    average_engagement_rate = models.FloatField(default=0.0)
    best_performing_platform = models.CharField(max_length=20, blank=True)
    best_performing_post_type = models.CharField(max_length=20, blank=True)
    recommended_posting_time = models.CharField(max_length=50, blank=True)

    # Comparison with previous period
    comparison_data = models.JSONField(default=dict, blank=True, help_text="Metrics vs previous period")

    # File exports
    pdf_file = models.FileField(upload_to='reports/', null=True, blank=True)

    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-generated_at']
        indexes = [
            models.Index(fields=['user', 'report_type', '-generated_at']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.report_type} - {self.start_date} to {self.end_date}"


# ==========================================
# 2. TEAM & ROLE MANAGEMENT
# ==========================================

class Organization(models.Model):
    """
    Represents a company/team/agency. Users can belong to organizations.
    """
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='owned_organizations')

    # Specify through_fields to remove ambiguity
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through='OrganizationMember',
        through_fields=('organization', 'user'),
        related_name='organizations'
    )

    # Subscription/Plan info
    plan_type = models.CharField(max_length=50, default='free', help_text="free, basic, pro, enterprise")
    max_social_accounts = models.IntegerField(default=5, help_text="Maximum social accounts allowed")
    max_users = models.IntegerField(default=1, help_text="Maximum team members")

    logo = models.ImageField(upload_to='organization_logos/', null=True, blank=True)
    website = models.URLField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class OrganizationMember(models.Model):
    """
    Through model for User-Organization relationship with roles.
    """
    ROLE_CHOICES = [
        ('owner', 'Owner'),
        ('admin', 'Administrator'),
        ('manager', 'Manager'),
        ('editor', 'Editor'),
        ('viewer', 'Viewer'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='viewer')

    # Permissions
    can_create_posts = models.BooleanField(default=False)
    can_delete_posts = models.BooleanField(default=False)
    can_manage_accounts = models.BooleanField(default=False)
    can_view_analytics = models.BooleanField(default=True)
    can_manage_team = models.BooleanField(default=False)

    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='invited_members'
    )

    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'organization')

    def __str__(self):
        return f"{self.user.username} - {self.organization.name} ({self.role})"


class SocialAccountPermission(models.Model):
    """
    Granular permissions for social accounts within an organization.
    Allows restricting which users can post to which accounts.
    """
    social_account = models.ForeignKey('SocialAccount', on_delete=models.CASCADE, related_name='permissions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    can_post = models.BooleanField(default=True)
    can_reply = models.BooleanField(default=True)
    can_view_analytics = models.BooleanField(default=True)
    can_disconnect = models.BooleanField(default=False)

    granted_at = models.DateTimeField(auto_now_add=True)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='granted_permissions'
    )

    class Meta:
        unique_together = ('social_account', 'user')

    def __str__(self):
        return f"{self.user.username} - {self.social_account}"


# ==========================================
# 3. CONTENT LIBRARY & ASSET MANAGEMENT
# ==========================================

class MediaAsset(models.Model):
    """
    Reusable media library for images, videos, and files.
    """
    ASSET_TYPE_CHOICES = [
        ('image', 'Image'),
        ('video', 'Video'),
        ('gif', 'GIF'),
        ('document', 'Document'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='media_assets')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True,
                                     related_name='media_assets')

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    asset_type = models.CharField(max_length=20, choices=ASSET_TYPE_CHOICES)

    file = models.FileField(upload_to='media_library/')
    thumbnail = models.ImageField(upload_to='media_library/thumbnails/', null=True, blank=True)

    # Metadata
    file_size = models.IntegerField(help_text="Size in bytes")
    file_format = models.CharField(max_length=10, help_text="e.g., jpg, mp4, pdf")
    width = models.IntegerField(null=True, blank=True, help_text="For images/videos")
    height = models.IntegerField(null=True, blank=True, help_text="For images/videos")
    duration = models.IntegerField(null=True, blank=True, help_text="For videos in seconds")

    # Organization & tagging
    tags = models.JSONField(default=list, blank=True, help_text="List of tags for categorization")
    folder = models.CharField(max_length=100, blank=True, help_text="Folder path for organization")

    # Usage tracking
    usage_count = models.IntegerField(default=0, help_text="How many times used in posts")

    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-uploaded_at']
        indexes = [
            models.Index(fields=['user', 'asset_type']),
            models.Index(fields=['organization', '-uploaded_at']),
        ]

    def __str__(self):
        return f"{self.title} ({self.asset_type})"


class ContentTemplate(models.Model):
    """
    Saved content templates for quick post creation.
    """
    TEMPLATE_TYPE_CHOICES = [
        ('text_only', 'Text Only'),
        ('image_post', 'Image Post'),
        ('video_post', 'Video Post'),
        ('story', 'Story Template'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='content_templates')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True)

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    template_type = models.CharField(max_length=20, choices=TEMPLATE_TYPE_CHOICES)

    # Content
    content_template = models.TextField(help_text="Template with placeholders like {{company_name}}")
    default_media = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True)

    # Platform targeting
    target_platforms = models.JSONField(default=list, help_text="List of platforms: ['twitter', 'facebook']")

    # Metadata
    category = models.CharField(max_length=50, blank=True, help_text="e.g., promotions, announcements")
    tags = models.JSONField(default=list, blank=True)

    usage_count = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-usage_count', 'name']

    def __str__(self):
        return f"{self.name} ({self.template_type})"


# ==========================================
# 4. ENHANCED POST MANAGEMENT
# ==========================================

class PostVersion(models.Model):
    """
    Version history for posts (drafts, edits).
    """
    post = models.ForeignKey('Post', on_delete=models.CASCADE, related_name='versions')

    version_number = models.IntegerField(default=1)
    content = models.TextField()
    media = models.FileField(upload_to='post_versions/', null=True, blank=True)

    # Who made this version
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    change_description = models.TextField(blank=True, help_text="What changed in this version")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-version_number']
        unique_together = ('post', 'version_number')

    def __str__(self):
        return f"Post {self.post.id} - Version {self.version_number}"


class PostQueue(models.Model):
    """
    Organized queue of posts for optimal scheduling.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='post_queues')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True)

    name = models.CharField(max_length=200, help_text="e.g., 'Daily Morning Posts', 'Weekly Promotions'")
    description = models.TextField(blank=True)

    # Queue settings
    is_active = models.BooleanField(default=True)
    posts_per_day = models.IntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(50)])

    # Timing strategy
    schedule_type = models.CharField(
        max_length=20,
        choices=[
            ('fixed', 'Fixed Times'),
            ('optimal', 'AI-Optimized Times'),
            ('evenly_spaced', 'Evenly Spaced'),
        ],
        default='optimal'
    )

    fixed_times = models.JSONField(default=list, blank=True, help_text="List of times: ['09:00', '15:00', '20:00']")

    # Target platforms
    target_accounts = models.ManyToManyField('SocialAccount', related_name='post_queues')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.posts_per_day}/day)"


class QueuedPost(models.Model):
    """
    Posts in a queue, with their position and scheduling info.
    """
    queue = models.ForeignKey(PostQueue, on_delete=models.CASCADE, related_name='queued_posts')
    post = models.ForeignKey('Post', on_delete=models.CASCADE, related_name='queue_position')

    position = models.IntegerField(help_text="Order in queue (0 = next to post)")

    # Calculated scheduling
    calculated_post_time = models.DateTimeField(null=True, blank=True, help_text="AI-calculated optimal time")

    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['queue', 'position']
        unique_together = ('queue', 'position')

    def __str__(self):
        return f"Queue: {self.queue.name} - Position {self.position}"


# ==========================================
# 5. ENGAGEMENT & COMMENT MANAGEMENT
# ==========================================

class Comment(models.Model):
    """
    Unified model for comments/replies from all platforms.
    Allows management from one place.
    """
    PLATFORM_CHOICES = [
        ('twitter', 'Twitter'),
        ('instagram', 'Instagram'),
        ('facebook', 'Facebook'),
        ('linkedin', 'LinkedIn'),
    ]

    SENTIMENT_CHOICES = [
        ('positive', 'Positive'),
        ('neutral', 'Neutral'),
        ('negative', 'Negative'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_comments')
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)

    # Reference to original post
    post_analytics = models.ForeignKey('PostAnalytics', on_delete=models.CASCADE, related_name='comment_set', null=True)

    # Comment details
    comment_id = models.CharField(max_length=100, unique=True, db_index=True)
    author_id = models.CharField(max_length=100, help_text="Social media user ID of commenter")
    author_name = models.CharField(max_length=200)
    author_profile_url = models.URLField(blank=True)

    content = models.TextField()

    # AI Analysis
    sentiment = models.CharField(max_length=20, choices=SENTIMENT_CHOICES, blank=True)
    sentiment_score = models.FloatField(null=True, blank=True, help_text="-1 to 1")

    # Management
    is_replied = models.BooleanField(default=False)
    replied_at = models.DateTimeField(null=True, blank=True)
    reply_text = models.TextField(blank=True)

    is_hidden = models.BooleanField(default=False, help_text="Hidden/deleted on platform")
    is_flagged = models.BooleanField(default=False, help_text="Flagged for review")
    flagged_reason = models.CharField(max_length=200, blank=True)

    # Priority for response
    priority = models.IntegerField(
        default=2,
        choices=[(1, 'High'), (2, 'Medium'), (3, 'Low')],
        help_text="Response priority"
    )

    created_at = models.DateTimeField(help_text="When comment was posted on social media")
    fetched_at = models.DateTimeField(auto_now_add=True, help_text="When we fetched it")

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'platform', '-created_at']),
            models.Index(fields=['is_replied', 'sentiment']),
            models.Index(fields=['priority', '-created_at']),
        ]

    def __str__(self):
        return f"{self.author_name} on {self.platform}: {self.content[:50]}..."


class SavedReply(models.Model):
    """
    Pre-written reply templates for quick responses.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='saved_replies')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True)

    title = models.CharField(max_length=200, help_text="e.g., 'Thank you for feedback'")
    content = models.TextField(help_text="Reply text (can include placeholders)")

    # Categorization
    category = models.CharField(max_length=50, blank=True, help_text="e.g., 'support', 'appreciation'")
    tags = models.JSONField(default=list, blank=True)

    # Usage
    usage_count = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-usage_count', 'title']

    def __str__(self):
        return self.title


# ==========================================
# 6. COMPETITOR ANALYSIS
# ==========================================

class CompetitorAccount(models.Model):
    """
    Track competitor accounts for benchmarking.
    """
    PLATFORM_CHOICES = [
        ('twitter', 'Twitter'),
        ('instagram', 'Instagram'),
        ('facebook', 'Facebook'),
        ('linkedin', 'LinkedIn'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='competitor_accounts')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True)

    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    competitor_id = models.CharField(max_length=100, help_text="Username or page ID")
    competitor_name = models.CharField(max_length=200)

    # Tracking settings
    is_active = models.BooleanField(default=True)
    track_frequency = models.CharField(
        max_length=20,
        choices=[
            ('daily', 'Daily'),
            ('weekly', 'Weekly'),
            ('monthly', 'Monthly'),
        ],
        default='weekly'
    )

    # Notes
    notes = models.TextField(blank=True, help_text="Why tracking this competitor")
    tags = models.JSONField(default=list, blank=True)

    added_at = models.DateTimeField(auto_now_add=True)
    last_tracked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('user', 'platform', 'competitor_id')
        indexes = [
            models.Index(fields=['user', 'is_active']),
        ]

    def __str__(self):
        return f"{self.competitor_name} ({self.platform})"


class CompetitorSnapshot(models.Model):
    """
    Periodic snapshot of competitor metrics.
    """
    competitor = models.ForeignKey(CompetitorAccount, on_delete=models.CASCADE, related_name='snapshots')

    # Metrics
    followers_count = models.IntegerField(default=0)
    following_count = models.IntegerField(default=0)
    posts_count = models.IntegerField(default=0)

    # Recent performance
    recent_posts_count = models.IntegerField(default=0, help_text="Posts in last 7 days")
    average_likes = models.FloatField(default=0.0, help_text="Avg likes on recent posts")
    average_comments = models.FloatField(default=0.0)
    average_engagement_rate = models.FloatField(default=0.0)

    # Content analysis
    top_hashtags = models.JSONField(default=list, blank=True, help_text="Most used hashtags")
    posting_frequency = models.FloatField(default=0.0, help_text="Posts per day")

    snapshot_date = models.DateField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('competitor', 'snapshot_date')
        ordering = ['-snapshot_date']

    def __str__(self):
        return f"{self.competitor.competitor_name} - {self.snapshot_date}"


# ==========================================
# 7. ADVANCED ANALYTICS
# ==========================================

class CustomMetric(models.Model):
    """
    User-defined custom metrics for tracking.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='custom_metrics')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True)

    name = models.CharField(max_length=200, help_text="e.g., 'Video View Rate'")
    description = models.TextField(blank=True)

    # Calculation formula (simple expression)
    formula = models.CharField(
        max_length=500,
        help_text="e.g., '(comments + shares) / likes * 100'"
    )

    # Target/Goal
    target_value = models.FloatField(null=True, blank=True, help_text="Goal to achieve")

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Goal(models.Model):
    """
    User-defined goals for growth tracking.
    """
    GOAL_TYPE_CHOICES = [
        ('followers', 'Follower Count'),
        ('engagement_rate', 'Engagement Rate'),
        ('posts_per_week', 'Posts Per Week'),
        ('custom', 'Custom Metric'),
    ]

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='goals')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True)

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    goal_type = models.CharField(max_length=50, choices=GOAL_TYPE_CHOICES)
    custom_metric = models.ForeignKey(CustomMetric, on_delete=models.SET_NULL, null=True, blank=True)

    # Target
    target_value = models.FloatField(help_text="Goal to reach")
    current_value = models.FloatField(default=0.0, help_text="Current progress")

    # Time frame
    start_date = models.DateField()
    target_date = models.DateField()

    # Platform/Account specific
    target_platform = models.CharField(max_length=20, blank=True)
    target_account = models.ForeignKey('SocialAccount', on_delete=models.SET_NULL, null=True, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')

    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.current_value}/{self.target_value})"


# ==========================================
# 8. AUDIT LOGGING
# ==========================================

class AuditLog(models.Model):
    """
    Comprehensive audit trail for team actions.
    """
    ACTION_CHOICES = [
        ('post_created', 'Post Created'),
        ('post_edited', 'Post Edited'),
        ('post_deleted', 'Post Deleted'),
        ('post_published', 'Post Published'),
        ('account_connected', 'Social Account Connected'),
        ('account_disconnected', 'Social Account Disconnected'),
        ('user_invited', 'User Invited to Team'),
        ('user_removed', 'User Removed from Team'),
        ('role_changed', 'User Role Changed'),
        ('settings_changed', 'Settings Modified'),
        ('report_generated', 'Report Generated'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='audit_logs')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True)

    action = models.CharField(max_length=50, choices=ACTION_CHOICES)

    # Details
    resource_type = models.CharField(max_length=50, help_text="Model name: Post, SocialAccount, etc.")
    resource_id = models.IntegerField(help_text="ID of affected resource")

    old_value = models.JSONField(null=True, blank=True, help_text="Previous state")
    new_value = models.JSONField(null=True, blank=True, help_text="New state")

    # Request info
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)

    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', '-timestamp']),
            models.Index(fields=['organization', '-timestamp']),
            models.Index(fields=['resource_type', 'resource_id']),
        ]

    def __str__(self):
        return f"{self.user.username if self.user else 'System'} - {self.action} at {self.timestamp}"

class OrganizationInvitation(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='invitations')
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_invitations')
    email = models.EmailField()
    role = models.CharField(max_length=50, default='viewer')
    token = models.CharField(max_length=64, unique=True)
    accepted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ['-created_at']

    def is_expired(self):
        from django.utils import timezone
        return timezone.now() > self.expires_at
