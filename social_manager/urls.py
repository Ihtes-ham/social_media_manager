from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import (
    # Core views
    UserRegisterView,
    UserProfileView,
    PostListCreateView,
    PostRetrieveUpdateDeleteView,
    AnalyticsListView,
    AnalyticsSummaryView,
    DashboardAnalyticsView,
    DashboardChartDataView,
    SocialAccountListView,
    SocialAccountConnectView,
    SocialAccountDisconnectView,
    GenerateDummyAnalyticsView,
    AIInsightsView,
    TextSentimentCheckView,
    MarkNotificationReadView,
    NotificationListView,
    UnreadNotificationCountView,
    AdminDashboardStatsView,
    AdminExportDataView,
    AutoReplyRuleListCreateView,
    exchange_oauth_token,
    SocialAuthUrlView,

    # Growth Tracking
    GrowthTrackingView,
    GrowthChartDataView,

    # Performance Reports
    GeneratePerformanceReportView,
    PerformanceReportListView,
    PerformanceReportDetailView,
    PerformanceReportDownloadView,

    # Organization & Team Management
    OrganizationListCreateView,
    OrganizationDetailView,
    InviteTeamMemberView,
    AcceptInviteView,
    RemoveTeamMemberView,
    UpdateMemberRoleView,

    # Content Library
    MediaAssetListCreateView,
    MediaAssetDetailView,
    ContentTemplateListCreateView,
    ContentTemplateDetailView,

    # Enhanced Post Management
    PostQueueListCreateView,
    PostQueueDetailView,
    AddPostToQueueView,
    PostVersionHistoryView,

    # Engagement & Comments
    UnifiedInboxView,
    ReplyToCommentView,
    BulkReplyView,
    FlagCommentView,
    SavedReplyListCreateView,
    SavedReplyDetailView,

    # Competitor Analysis
    CompetitorAccountListCreateView,
    CompetitorAccountDetailView,
    CompetitorSnapshotsView,
    CompetitorComparisonView,

    # Advanced Analytics
    AdvancedAnalyticsSummaryView,
    EngagementRateCalculationView,
    PlatformComparisonView,

    # Goals & Custom Metrics
    GoalListCreateView,
    GoalDetailView,
    CustomMetricListCreateView,
    CustomMetricDetailView,

    # Audit Logs
    AuditLogListView,
)

urlpatterns = [
    # ========================================
    # AUTHENTICATION & USER MANAGEMENT
    # ========================================
    path('auth/register/', UserRegisterView.as_view(), name='register'),
    path('auth/login/', TokenObtainPairView.as_view(), name='login'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('auth/profile/', UserProfileView.as_view(), name='profile'),

    # ========================================
    # DASHBOARD & ANALYTICS
    # ========================================
    path('dashboard/totals/', DashboardAnalyticsView.as_view(), name='dashboard-totals'),
    path('dashboard/charts/', DashboardChartDataView.as_view(), name='dashboard-charts'),

    # Advanced Analytics
    path('analytics/', AnalyticsListView.as_view(), name='analytics-list'),
    path('analytics/summary/', AnalyticsSummaryView.as_view(), name='analytics-summary'),
    path('analytics/advanced/', AdvancedAnalyticsSummaryView.as_view(), name='analytics-advanced'),
    path('analytics/engagement-rate/', EngagementRateCalculationView.as_view(), name='analytics-engagement-rate'),
    path('analytics/platform-comparison/', PlatformComparisonView.as_view(), name='analytics-platform-comparison'),
    path('analytics/dummy/', GenerateDummyAnalyticsView.as_view(), name='analytics-dummy'),

    # ========================================
    # GROWTH TRACKING & REPORTS
    # ========================================
    path('growth/', GrowthTrackingView.as_view(), name='growth-list'),
    path('growth/chart/', GrowthChartDataView.as_view(), name='growth-chart'),

    path('reports/', PerformanceReportListView.as_view(), name='reports-list'),
    path('reports/generate/', GeneratePerformanceReportView.as_view(), name='reports-generate'),
    path('reports/<int:pk>/', PerformanceReportDetailView.as_view(), name='reports-detail'),
    path('reports/<int:pk>/download/', PerformanceReportDownloadView.as_view(), name='reports-download'),

    # ========================================
    # ORGANIZATION & TEAM MANAGEMENT
    # ========================================
    path('organizations/', OrganizationListCreateView.as_view(), name='organization-list'),
    path('organizations/<int:pk>/', OrganizationDetailView.as_view(), name='organization-detail'),
    path('organizations/<int:org_id>/invite/', InviteTeamMemberView.as_view(), name='organization-invite'),
    path('invitations/<str:token>/accept/', AcceptInviteView.as_view(), name='accept-invite'),
    path('organizations/<int:org_id>/members/<int:member_id>/', RemoveTeamMemberView.as_view(),
         name='organization-remove-member'),
    path('organizations/<int:org_id>/members/<int:member_id>/role/', UpdateMemberRoleView.as_view(),
         name='organization-update-role'),

    # ========================================
    # CONTENT LIBRARY & ASSET MANAGEMENT
    # ========================================
    path('media-library/', MediaAssetListCreateView.as_view(), name='media-library-list'),
    path('media-library/<int:pk>/', MediaAssetDetailView.as_view(), name='media-library-detail'),

    path('templates/', ContentTemplateListCreateView.as_view(), name='template-list'),
    path('templates/<int:pk>/', ContentTemplateDetailView.as_view(), name='template-detail'),

    # ========================================
    # POSTS & CONTENT MANAGEMENT
    # ========================================
    path('posts/', PostListCreateView.as_view(), name='post-list-create'),
    path('posts/<int:pk>/', PostRetrieveUpdateDeleteView.as_view(), name='post-detail'),
    path('posts/<int:post_id>/versions/', PostVersionHistoryView.as_view(), name='post-versions'),

    # Post Queues
    path('post-queues/', PostQueueListCreateView.as_view(), name='post-queue-list'),
    path('post-queues/<int:pk>/', PostQueueDetailView.as_view(), name='post-queue-detail'),
    path('post-queues/<int:queue_id>/add-post/', AddPostToQueueView.as_view(), name='post-queue-add'),

    # ========================================
    # SOCIAL ACCOUNT CONNECTIONS
    # ========================================
    path('social-accounts/', SocialAccountListView.as_view(), name='social-account-list'),
    path('social-accounts/connect/', SocialAccountConnectView.as_view(), name='social-account-connect'),
    path('social-accounts/<int:pk>/disconnect/', SocialAccountDisconnectView.as_view(),
         name='social-account-disconnect'),
    path('social-accounts/oauth/exchange/', exchange_oauth_token, name='social-account-oauth-exchange'),
    path('social-accounts/auth-url/', SocialAuthUrlView.as_view(), name='social-auth-url'),

    # ========================================
    # ENGAGEMENT & COMMENT MANAGEMENT
    # ========================================
    path('inbox/', UnifiedInboxView.as_view(), name='inbox'),
    path('inbox/<int:comment_id>/reply/', ReplyToCommentView.as_view(), name='inbox-reply'),
    path('inbox/<int:comment_id>/flag/', FlagCommentView.as_view(), name='inbox-flag'),
    path('inbox/bulk-reply/', BulkReplyView.as_view(), name='inbox-bulk-reply'),

    # Saved Replies
    path('saved-replies/', SavedReplyListCreateView.as_view(), name='saved-reply-list'),
    path('saved-replies/<int:pk>/', SavedReplyDetailView.as_view(), name='saved-reply-detail'),

    # ========================================
    # AI INSIGHTS & AUTOMATION
    # ========================================
    path('insights/ai-recommendations/', AIInsightsView.as_view(), name='ai-insights'),
    path('insights/check-sentiment/', TextSentimentCheckView.as_view(), name='check-sentiment'),

    # Auto-Reply Rules
    path('automation/auto-replies/', AutoReplyRuleListCreateView.as_view(), name='auto-reply-list'),

    # ========================================
    # COMPETITOR ANALYSIS
    # ========================================
    path('competitors/', CompetitorAccountListCreateView.as_view(), name='competitor-list'),
    path('competitors/<int:pk>/', CompetitorAccountDetailView.as_view(), name='competitor-detail'),
    path('competitors/<int:competitor_id>/snapshots/', CompetitorSnapshotsView.as_view(), name='competitor-snapshots'),
    path('competitors/compare/', CompetitorComparisonView.as_view(), name='competitor-compare'),

    # ========================================
    # GOALS & CUSTOM METRICS
    # ========================================
    path('goals/', GoalListCreateView.as_view(), name='goal-list'),
    path('goals/<int:pk>/', GoalDetailView.as_view(), name='goal-detail'),

    path('custom-metrics/', CustomMetricListCreateView.as_view(), name='custom-metric-list'),
    path('custom-metrics/<int:pk>/', CustomMetricDetailView.as_view(), name='custom-metric-detail'),

    # ========================================
    # NOTIFICATIONS
    # ========================================
    path('notifications/', NotificationListView.as_view(), name='notification-list'),
    path('notifications/mark-read/', MarkNotificationReadView.as_view(), name='notification-mark-read'),
    path('notifications/unread-count/', UnreadNotificationCountView.as_view(), name='notification-unread-count'),

    # ========================================
    # ADMIN PANEL & AUDIT
    # ========================================
    path('admin/dashboard-stats/', AdminDashboardStatsView.as_view(), name='admin-stats'),
    path('admin/export-data/', AdminExportDataView.as_view(), name='admin-export'),
    path('admin/audit-logs/', AuditLogListView.as_view(), name='audit-logs'),
]