from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from django.contrib.auth import get_user_model
from django.db.models import Sum

from .serializers import (
    UserRegisterSerializer,
    UserProfileSerializer,
    PostAnalyticsSerializer,
    SocialAccountSerializer
)
from .models import PostAnalytics, SocialAccount

User = get_user_model()


# -----------------------------
# User Registration API
# -----------------------------
class UserRegisterView(generics.CreateAPIView):
    """
    API endpoint for user registration
    """
    queryset = User.objects.all()
    permission_classes = [permissions.AllowAny]
    serializer_class = UserRegisterSerializer


# -----------------------------
# User Profile API
# -----------------------------
class UserProfileView(generics.RetrieveUpdateAPIView):
    """
    API endpoint for retrieving and updating user profile
    """
    queryset = User.objects.all()
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserProfileSerializer

    def get_object(self):
        return self.request.user


# -----------------------------
# Analytics List API
# -----------------------------
class AnalyticsListView(generics.ListAPIView):
    """
    Fetch all post analytics for the logged-in user.
    Optional filters:
    - platform
    - start_date
    - end_date
    """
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
            queryset = queryset.filter(created_at__range=[start_date, end_date])

        return queryset


# -----------------------------
# Analytics Summary API
# -----------------------------
class AnalyticsSummaryView(generics.GenericAPIView):
    """
    Aggregate post metrics:
    - total_likes
    - total_comments
    - total_shares
    - total_impressions
    Optional filters:
    - platform
    - date range
    """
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
            queryset = queryset.filter(created_at__range=[start_date, end_date])

        summary = queryset.aggregate(
            total_likes=Sum('likes') or 0,
            total_comments=Sum('comments') or 0,
            total_shares=Sum('shares') or 0,
            total_impressions=Sum('impressions') or 0
        )

        return Response(summary)


# -----------------------------
# Social Accounts
# -----------------------------
class SocialAccountListView(generics.ListCreateAPIView):
    """
    List and create social accounts for the logged-in user
    """
    serializer_class = SocialAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SocialAccount.objects.filter(user=self.request.user)


class SocialAccountConnectView(generics.CreateAPIView):
    """
    Connect a social media account
    """
    serializer_class = SocialAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class SocialAccountDisconnectView(generics.DestroyAPIView):
    """
    Disconnect a social account
    """
    serializer_class = SocialAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SocialAccount.objects.filter(user=self.request.user)
