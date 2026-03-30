"""
URL configuration for social_media_manager project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
"""

from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView
from django.conf import settings
from django.conf.urls.static import static
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

# ─── Swagger / ReDoc API Documentation ───────────────────────────────────────

schema_view = get_schema_view(
    openapi.Info(
        title="Social Media Manager API",
        default_version='v1',
        description='''
        AI-Powered Social Media Management Platform API

        ## Features
        - Multi-platform social media posting (Twitter, Facebook, Instagram, LinkedIn)
        - Advanced analytics and reporting
        - AI-powered content recommendations
        - Team collaboration and role management
        - Automated engagement and comment management
        - Growth tracking and competitor analysis
        - Post scheduling and queue management

        ## Authentication
        This API uses JWT (JSON Web Token) authentication.

        1. Register: POST /api/auth/register/
        2. Login:    POST /api/auth/login/  (returns access and refresh tokens)
        3. Use access token in Authorization header: `Bearer <token>`
        4. Refresh:  POST /api/auth/token/refresh/

        ## Rate Limits
        - Anonymous:     100 requests/day
        - Authenticated: 1000 requests/day
        - Burst:         60 requests/minute
        ''',
        terms_of_service="https://www.yourapp.com/terms/",
        contact=openapi.Contact(email="support@yourapp.com"),
        license=openapi.License(name="Proprietary"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

# ─── URL Patterns ─────────────────────────────────────────────────────────────

urlpatterns = [

    # ── Django Admin ──────────────────────────────────────────────────────────
    path('admin/', admin.site.urls),

    # ── REST API (all endpoints live under /api/) ─────────────────────────────
    path('api/', include('social_manager.urls')),

    # ── API Documentation ─────────────────────────────────────────────────────
    path('swagger<format>/', schema_view.without_ui(cache_timeout=0), name='schema-json'),
    path('swagger/',         schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/',           schema_view.with_ui('redoc',   cache_timeout=0), name='schema-redoc'),

    # ── Frontend Pages ────────────────────────────────────────────────────────
    path('',              TemplateView.as_view(template_name='login.html'),       name='home'),
    path('login/',        TemplateView.as_view(template_name='login.html'),       name='login'),
    path('register/',     TemplateView.as_view(template_name='register.html'),    name='register'),
    path('dashboard/',    TemplateView.as_view(template_name='dashboard.html'),   name='dashboard'),
    path('analytics/',    TemplateView.as_view(template_name='analytics.html'),   name='analytics'),
    path('inbox/',        TemplateView.as_view(template_name='inbox.html'),       name='inbox'),
    path('create-post/',  TemplateView.as_view(template_name='create-post.html'), name='create-post'),
    path('growth/',       TemplateView.as_view(template_name='growth.html'),      name='growth'),
    path('reports/',      TemplateView.as_view(template_name='reports.html'),     name='reports'),
    path('team/',         TemplateView.as_view(template_name='team.html'),        name='team'),
    path('competitors/',  TemplateView.as_view(template_name='competitors.html'), name='competitors'),
    path('automation/',   TemplateView.as_view(template_name='automation.html'),  name='automation'),
    path('scheduler/',    TemplateView.as_view(template_name='scheduler.html'),   name='scheduler'),
    path('oauth/callback/', TemplateView.as_view(template_name='oauth_callback.html'), name='oauth-callback'),
    path('accept-invite/<str:token>/', TemplateView.as_view(template_name='accept_invite.html'), name='accept-invite'),

]

# ── Serve media files in development ──────────────────────────────────────────
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)