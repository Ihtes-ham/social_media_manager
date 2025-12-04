from django.urls import path
from .views import UserRegisterView, UserProfileView,AnalyticsListView, AnalyticsSummaryView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path('register/', UserRegisterView.as_view(), name='register'),
    path('login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('profile/', UserProfileView.as_view(), name='profile'),
    path('analytics/', AnalyticsListView.as_view(), name='analytics-list'),
    path('analytics/summary/', AnalyticsSummaryView.as_view(), name='analytics-summary'),
]
