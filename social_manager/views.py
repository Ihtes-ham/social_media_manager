from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from django.contrib.auth import get_user_model
from django.db.models import Sum
from datetime import datetime

from .serializers import UserRegisterSerializer, UserProfileSerializer, PostAnalyticsSerializer
from .models import PostAnalytics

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
        # Return currently logged-in user
        return self.request.user


# -----------------------------
# Analytics List API
# -----------------------------
class AnalyticsListView(generics.ListAPIView):
    """
    Fetch all post analytics for the logged-in user
    Optional filters:
    - platform (twitter, facebook, instagram, linkedin)
    - start_date (YYYY-MM-DD)
    - end_date (YYYY-MM-DD)
    """
    serializer_class = PostAnalyticsSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        platform = self.request.query_params.get('platform', None)
        start_date = self.request.query_params.get('start_date', None)
        end_date = self.request.query_params.get('end_date', None)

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
    Aggregate metrics for user posts:
    - total likes
    - total comments
    - total shares
    - total impressions
    Optional filters:
    - platform (twitter, facebook, instagram, linkedin)
    - start_date, end_date
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        platform = request.query_params.get('platform', None)
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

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
