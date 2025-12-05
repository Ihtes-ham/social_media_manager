from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    UserRegisterView,
    UserProfileView,
    AnalyticsListView,
    AnalyticsSummaryView,
    SocialAccountListView,
    SocialAccountConnectView,
    SocialAccountDisconnectView,
)

urlpatterns = [
    # Authentication
    path('register/', UserRegisterView.as_view(), name='register'),
    path('login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # Profile
    path('profile/', UserProfileView.as_view(), name='profile'),

    # Analytics
    path('analytics/', AnalyticsListView.as_view(), name='analytics-list'),
    path('analytics/summary/', AnalyticsSummaryView.as_view(), name='analytics-summary'),

    # Social Account Connections
    path('social-accounts/', SocialAccountListView.as_view(), name='social-account-list'),
    path('social-accounts/connect/', SocialAccountConnectView.as_view(), name='social-account-connect'),
    path('social-accounts/<int:pk>/disconnect/', SocialAccountDisconnectView.as_view(), name='social-account-disconnect'),
]
