from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone

from .models import (
    PostAnalytics,
    SocialAccount,
    Post,
    Notification,
    AutoReplyRule,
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

User = get_user_model()


# -------------------------------
# User Registration Serializer
# -------------------------------
class UserRegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password2 = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'password', 'password2', 'profile_picture')

    def validate(self, attrs):
        if attrs.get('password') != attrs.get('password2'):
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        password = validated_data.pop('password')
        # This correctly handles profile_picture if passed in request
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


# -------------------------------
# User Profile Serializer
# -------------------------------
class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'profile_picture')
        read_only_fields = ('username', 'email')  # Usually, we don't let users change email/username easily


# -------------------------------
# Post Analytics Serializer
# -------------------------------
class PostAnalyticsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostAnalytics
        fields = '__all__'
        read_only_fields = ('user', 'fetched_at')


# -------------------------------
# Social Account Serializer
# -------------------------------
class SocialAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = SocialAccount
        fields = ('id', 'platform', 'social_id', 'username', 'access_token', 'access_token_secret', 'connected_at',
                  'meta_data')
        read_only_fields = ('connected_at', 'id')
        extra_kwargs = {
            'access_token': {'write_only': True},
            'access_token_secret': {'write_only': True}
        }

    def validate(self, attrs):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        platform = attrs.get('platform')
        social_id = attrs.get('social_id')

        # FIXED LOGIC: Check platform AND social_id together.
        if user and platform and social_id:
            # Check if this specific account is already linked to THIS user
            if SocialAccount.objects.filter(user=user, platform=platform, social_id=social_id).exists():
                raise serializers.ValidationError('This specific social account is already connected.')

        return attrs


# -------------------------------
# Post Serializer
# -------------------------------
class PostSerializer(serializers.ModelSerializer):
    # Field to accept list of IDs from frontend (e.g., [1, 4])
    account_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=True,
        help_text="List of SocialAccount IDs to post to."
    )

    # Field to display connected accounts in response (Nested Serializer)
    target_accounts = SocialAccountSerializer(many=True, read_only=True)

    class Meta:
        model = Post
        fields = '__all__'
        read_only_fields = ('user', 'status', 'created_at', 'updated_at', 'posting_results')

    def create(self, validated_data):
        # 1. Remove 'account_ids' from data
        account_ids = validated_data.pop('account_ids', [])

        # 2. Remove 'user' from data (THE FIX)
        # This prevents the "multiple values for keyword argument" error
        # It takes 'user' out of validated_data and stores it in the variable 'user'
        user = validated_data.pop('user', self.context['request'].user)

        # 3. Validate ownership (Security)
        valid_accounts = SocialAccount.objects.filter(id__in=account_ids, user=user)

        if len(valid_accounts) != len(account_ids):
            raise serializers.ValidationError("One or more invalid social account IDs provided.")

        if not valid_accounts:
            raise serializers.ValidationError("You must select at least one valid social account.")

        # 4. Create Post
        # Now validated_data is clean (no 'user' inside), so we pass 'user' manually
        post = Post.objects.create(user=user, **validated_data)

        # 5. Associate Accounts
        post.target_accounts.set(valid_accounts)

        return post

# -------------------------------
# AI Insights Serializer
# -------------------------------
class AIInsightsSerializer(serializers.Serializer):
    best_posting_time = serializers.CharField()
    sentiment_score = serializers.FloatField()
    sentiment_label = serializers.CharField()
    recommended_hashtags = serializers.ListField(child=serializers.CharField())
    content_suggestions = serializers.ListField(child=serializers.CharField(), required=False)
    engagement_summary = serializers.DictField()


# -------------------------------
# Notification Serializer
# -------------------------------
class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'message', 'notification_type', 'is_read', 'created_at']
        read_only_fields = ['created_at']


# -------------------------------
# Auto Reply Rule Serializer
# -------------------------------
class AutoReplyRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AutoReplyRule
        fields = '__all__'
        read_only_fields = ('user',)


# ==========================================
# GROWTH & PERFORMANCE SERIALIZERS
# ==========================================

class AccountGrowthSnapshotSerializer(serializers.ModelSerializer):
    """Serializer for growth tracking data"""
    platform = serializers.CharField(source='social_account.platform', read_only=True)
    account_name = serializers.CharField(source='social_account.username', read_only=True)

    class Meta:
        model = AccountGrowthSnapshot
        fields = [
            'id', 'platform', 'account_name', 'followers_count', 'following_count',
            'posts_count', 'followers_gained', 'followers_lost', 'net_growth',
            'growth_rate', 'average_engagement_rate', 'average_reach',
            'snapshot_date', 'created_at'
        ]
        read_only_fields = ['created_at']


class PerformanceReportSerializer(serializers.ModelSerializer):
    """Serializer for generated performance reports"""

    class Meta:
        model = PerformanceReport
        fields = [
            'id', 'report_type', 'start_date', 'end_date', 'total_posts',
            'total_likes', 'total_comments', 'total_shares', 'total_impressions',
            'average_engagement_rate', 'best_performing_platform',
            'best_performing_post_type', 'recommended_posting_time',
            'comparison_data', 'pdf_file', 'generated_at'
        ]
        read_only_fields = ['generated_at']


class GrowthChartDataSerializer(serializers.Serializer):
    """Serializer for chart data"""
    labels = serializers.ListField(child=serializers.CharField())
    datasets = serializers.ListField(child=serializers.DictField())


# ==========================================
# TEAM & ORGANIZATION SERIALIZERS
# ==========================================

class OrganizationMemberSerializer(serializers.ModelSerializer):
    """Serializer for organization members"""
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    invited_by_name = serializers.CharField(source='invited_by.username', read_only=True)

    class Meta:
        model = OrganizationMember
        fields = [
            'id', 'user', 'username', 'email', 'role', 'can_create_posts',
            'can_delete_posts', 'can_manage_accounts', 'can_view_analytics',
            'can_manage_team', 'invited_by', 'invited_by_name', 'joined_at'
        ]
        read_only_fields = ['joined_at']


class OrganizationSerializer(serializers.ModelSerializer):
    """Serializer for organizations/teams"""
    owner_name = serializers.CharField(source='owner.username', read_only=True)
    member_count = serializers.SerializerMethodField()
    members = OrganizationMemberSerializer(source='organizationmember_set', many=True, read_only=True)

    class Meta:
        model = Organization
        fields = [
            'id', 'name', 'description', 'owner', 'owner_name', 'member_count',
            'members', 'plan_type', 'max_social_accounts', 'max_users',
            'logo', 'website', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']

    def get_member_count(self, obj):
        return obj.members.count()


class InviteUserSerializer(serializers.Serializer):
    """Serializer for inviting users to organization"""
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=OrganizationMember.ROLE_CHOICES)
    can_create_posts = serializers.BooleanField(default=False)
    can_delete_posts = serializers.BooleanField(default=False)
    can_manage_accounts = serializers.BooleanField(default=False)
    can_view_analytics = serializers.BooleanField(default=True)
    can_manage_team = serializers.BooleanField(default=False)


class SocialAccountPermissionSerializer(serializers.ModelSerializer):
    """Serializer for social account permissions"""
    account_platform = serializers.CharField(source='social_account.platform', read_only=True)
    account_username = serializers.CharField(source='social_account.username', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = SocialAccountPermission
        fields = [
            'id', 'social_account', 'account_platform', 'account_username',
            'user', 'user_name', 'can_post', 'can_reply', 'can_view_analytics',
            'can_disconnect', 'granted_at', 'granted_by'
        ]
        read_only_fields = ['granted_at']


# ==========================================
# CONTENT LIBRARY SERIALIZERS
# ==========================================

class MediaAssetSerializer(serializers.ModelSerializer):
    """Serializer for media library assets"""
    uploaded_by = serializers.CharField(source='user.username', read_only=True)
    file_url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = MediaAsset
        fields = [
            'id', 'title', 'description', 'asset_type', 'file', 'file_url',
            'thumbnail', 'thumbnail_url', 'file_size', 'file_format',
            'width', 'height', 'duration', 'tags', 'folder', 'usage_count',
            'uploaded_by', 'uploaded_at', 'updated_at'
        ]
        # FIX: Added technical fields here so the API doesn't ask the user for them
        read_only_fields = [
            'uploaded_at', 'updated_at', 'usage_count',
            'file_size', 'file_format', 'width', 'height', 'duration'
        ]

    def get_file_url(self, obj):
        if obj.file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.file.url)
            return obj.file.url
        return None

    def get_thumbnail_url(self, obj):
        if obj.thumbnail:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.thumbnail.url)
            return obj.thumbnail.url
        return None

    # Optional: Auto-detect asset_type (image/video) based on file extension
    def validate(self, attrs):
        # If user didn't provide asset_type, try to guess it from the file
        if 'file' in attrs and 'asset_type' not in attrs:
            content_type = attrs['file'].content_type
            if 'image' in content_type:
                attrs['asset_type'] = 'image'
            elif 'video' in content_type:
                attrs['asset_type'] = 'video'
        return attrs

class ContentTemplateSerializer(serializers.ModelSerializer):
    """Serializer for content templates"""
    created_by = serializers.CharField(source='user.username', read_only=True)
    default_media_details = MediaAssetSerializer(source='default_media', read_only=True)

    class Meta:
        model = ContentTemplate
        fields = [
            'id', 'name', 'description', 'template_type', 'content_template',
            'default_media', 'default_media_details', 'target_platforms',
            'category', 'tags', 'usage_count', 'created_by', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'usage_count']


# ==========================================
# ENHANCED POST MANAGEMENT SERIALIZERS
# ==========================================

class PostVersionSerializer(serializers.ModelSerializer):
    """Serializer for post version history"""
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = PostVersion
        fields = [
            'id', 'post', 'version_number', 'content', 'media',
            'created_by', 'created_by_name', 'change_description', 'created_at'
        ]
        read_only_fields = ['created_at']


class PostQueueSerializer(serializers.ModelSerializer):
    """Serializer for post queues"""
    target_accounts_details = SocialAccountSerializer(source='target_accounts', many=True, read_only=True)
    queued_posts_count = serializers.SerializerMethodField()

    class Meta:
        model = PostQueue
        fields = [
            'id', 'name', 'description', 'is_active', 'posts_per_day',
            'schedule_type', 'fixed_times', 'target_accounts', 'target_accounts_details',
            'queued_posts_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']

    def get_queued_posts_count(self, obj):
        return obj.queued_posts.count()


class QueuedPostSerializer(serializers.ModelSerializer):
    """Serializer for posts in queue"""
    post_details = PostSerializer(source='post', read_only=True)
    queue_name = serializers.CharField(source='queue.name', read_only=True)

    class Meta:
        model = QueuedPost
        fields = [
            'id', 'queue', 'queue_name', 'post', 'post_details',
            'position', 'calculated_post_time', 'added_at'
        ]
        read_only_fields = ['added_at', 'calculated_post_time']


# ==========================================
# ENGAGEMENT & COMMENT SERIALIZERS
# ==========================================

class CommentSerializer(serializers.ModelSerializer):
    """Serializer for unified comment management"""
    post_content = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = [
            'id', 'platform', 'comment_id', 'author_id', 'author_name',
            'author_profile_url', 'content', 'sentiment', 'sentiment_score',
            'is_replied', 'replied_at', 'reply_text', 'is_hidden', 'is_flagged',
            'flagged_reason', 'priority', 'post_content', 'created_at', 'fetched_at'
        ]
        read_only_fields = ['fetched_at', 'sentiment', 'sentiment_score']

    def get_post_content(self, obj):
        if obj.post_analytics:
            return obj.post_analytics.post_id
        return None


class SavedReplySerializer(serializers.ModelSerializer):
    """Serializer for saved reply templates"""

    class Meta:
        model = SavedReply
        fields = [
            'id', 'title', 'content', 'category', 'tags', 'usage_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'usage_count']


class BulkReplySerializer(serializers.Serializer):
    """Serializer for bulk replying to comments"""
    comment_ids = serializers.ListField(child=serializers.IntegerField())
    reply_text = serializers.CharField(max_length=5000)
    use_template = serializers.IntegerField(required=False, help_text="SavedReply ID")


# ==========================================
# COMPETITOR ANALYSIS SERIALIZERS
# ==========================================

class CompetitorSnapshotSerializer(serializers.ModelSerializer):
    """Serializer for competitor snapshots"""

    class Meta:
        model = CompetitorSnapshot
        fields = [
            'id', 'followers_count', 'following_count', 'posts_count',
            'recent_posts_count', 'average_likes', 'average_comments',
            'average_engagement_rate', 'top_hashtags', 'posting_frequency',
            'snapshot_date', 'created_at'
        ]
        read_only_fields = ['created_at']


class CompetitorAccountSerializer(serializers.ModelSerializer):
    """Serializer for competitor tracking"""
    latest_snapshot = serializers.SerializerMethodField()
    snapshots_count = serializers.SerializerMethodField()

    class Meta:
        model = CompetitorAccount
        fields = [
            'id', 'platform', 'competitor_id', 'competitor_name', 'is_active',
            'track_frequency', 'notes', 'tags', 'latest_snapshot', 'snapshots_count',
            'added_at', 'last_tracked_at'
        ]
        read_only_fields = ['added_at', 'last_tracked_at']

    def get_latest_snapshot(self, obj):
        latest = obj.snapshots.order_by('-snapshot_date').first()
        if latest:
            return CompetitorSnapshotSerializer(latest).data
        return None

    def get_snapshots_count(self, obj):
        return obj.snapshots.count()


class CompetitorComparisonSerializer(serializers.Serializer):
    """Serializer for competitor comparison data"""
    competitor_name = serializers.CharField()
    your_metrics = serializers.DictField()
    competitor_metrics = serializers.DictField()
    difference = serializers.DictField()


# ==========================================
# ADVANCED ANALYTICS SERIALIZERS
# ==========================================

class CustomMetricSerializer(serializers.ModelSerializer):
    """Serializer for custom metrics"""
    current_value = serializers.SerializerMethodField()

    class Meta:
        model = CustomMetric
        fields = [
            'id', 'name', 'description', 'formula', 'target_value',
            'current_value', 'is_active', 'created_at'
        ]
        read_only_fields = ['created_at']

    def get_current_value(self, obj):
        # TODO: Calculate based on formula
        return None


class GoalSerializer(serializers.ModelSerializer):
    """Serializer for goals"""
    progress_percentage = serializers.SerializerMethodField()
    days_remaining = serializers.SerializerMethodField()
    custom_metric_name = serializers.CharField(source='custom_metric.name', read_only=True)
    account_name = serializers.CharField(source='target_account.username', read_only=True)

    class Meta:
        model = Goal
        fields = [
            'id', 'title', 'description', 'goal_type', 'custom_metric',
            'custom_metric_name', 'target_value', 'current_value',
            'progress_percentage', 'start_date', 'target_date', 'days_remaining',
            'target_platform', 'target_account', 'account_name', 'status',
            'completed_at', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'completed_at']

    def get_progress_percentage(self, obj):
        if obj.target_value > 0:
            return round((obj.current_value / obj.target_value) * 100, 2)
        return 0.0

    def get_days_remaining(self, obj):
        if obj.status == 'active':
            delta = obj.target_date - timezone.now().date()
            return delta.days
        return 0


# ==========================================
# AUDIT LOG SERIALIZER
# ==========================================

class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for audit logs"""
    username = serializers.CharField(source='user.username', read_only=True)
    organization_name = serializers.CharField(source='organization.name', read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            'id', 'user', 'username', 'organization', 'organization_name',
            'action', 'resource_type', 'resource_id', 'old_value', 'new_value',
            'ip_address', 'user_agent', 'timestamp'
        ]
        read_only_fields = ['timestamp']


# ==========================================
# ENHANCED ANALYTICS SERIALIZERS
# ==========================================

class AdvancedAnalyticsSummarySerializer(serializers.Serializer):
    """Comprehensive analytics summary"""
    overview = serializers.DictField()
    platform_breakdown = serializers.DictField()
    engagement_trends = serializers.ListField()
    top_posts = serializers.ListField()
    audience_insights = serializers.DictField()
    recommendations = serializers.ListField()


class EngagementRateSerializer(serializers.Serializer):
    """Engagement rate calculations"""
    platform = serializers.CharField()
    post_id = serializers.CharField()
    engagement_rate = serializers.FloatField()
    likes = serializers.IntegerField()
    comments = serializers.IntegerField()
    shares = serializers.IntegerField()
    impressions = serializers.IntegerField()


class PlatformComparisonSerializer(serializers.Serializer):
    """Platform comparison data"""
    platform = serializers.CharField()
    total_posts = serializers.IntegerField()
    total_engagement = serializers.IntegerField()
    average_engagement_rate = serializers.FloatField()
    follower_growth = serializers.FloatField()


# ==========================================
# ENHANCED AUTO-REPLY SERIALIZERS
# ==========================================

class EnhancedAutoReplyRuleSerializer(serializers.ModelSerializer):
    """Enhanced auto-reply with AI generation"""
    platform_name = serializers.CharField(source='get_platform_display', read_only=True)
    usage_stats = serializers.SerializerMethodField()

    # New fields for enhanced features
    priority = serializers.IntegerField(default=2, help_text="1=High, 2=Medium, 3=Low")
    sentiment_filter = serializers.ChoiceField(
        choices=[('all', 'All'), ('positive', 'Positive'), ('negative', 'Negative'), ('neutral', 'Neutral')],
        default='all',
        required=False
    )
    use_ai_generation = serializers.BooleanField(default=False, help_text="Use AI to generate personalized reply")

    class Meta:
        model = AutoReplyRule
        fields = [
            'id', 'keyword', 'reply_content', 'platform', 'platform_name',
            'is_active', 'priority', 'sentiment_filter', 'use_ai_generation',
            'usage_stats'
        ]
        read_only_fields = ['usage_stats']

    def get_usage_stats(self, obj):
        # Count how many times this rule was triggered
        # This would need to be tracked in Comment model
        return {
            'times_triggered': 0,  # TODO: Implement counter
            'last_triggered': None
        }


# ==========================================
# NOTIFICATION ENHANCEMENT SERIALIZERS
# ==========================================

class EnhancedNotificationSerializer(serializers.ModelSerializer):
    """Enhanced notification with actions"""
    action_url = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            'id', 'message', 'notification_type', 'is_read', 'action_url',
            'created_at'
        ]
        read_only_fields = ['created_at']

    def get_action_url(self, obj):
        # Generate action URL based on notification type
        # E.g., link to the post, comment, etc.
        return None  # TODO: Implement based on notification metadata


class NotificationPreferencesSerializer(serializers.Serializer):
    """User notification preferences"""
    email_on_comment = serializers.BooleanField(default=True)
    email_on_mention = serializers.BooleanField(default=True)
    email_on_post_published = serializers.BooleanField(default=False)
    email_on_goal_achieved = serializers.BooleanField(default=True)
    email_digest_frequency = serializers.ChoiceField(
        choices=[('daily', 'Daily'), ('weekly', 'Weekly'), ('never', 'Never')],
        default='weekly'
    )
    push_notifications = serializers.BooleanField(default=True)