from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, PostAnalytics, SocialAccount, Post, Notification, AutoReplyRule


# -----------------------------
# User Admin
# -----------------------------
@admin.register(User)
class UserAdmin(BaseUserAdmin):
    # Fields to display in the list view
    list_display = ('username', 'email', 'is_staff', 'is_active', 'profile_picture', 'date_joined')
    list_filter = ('is_staff', 'is_active', 'is_superuser')
    search_fields = ('username', 'email')
    ordering = ('username',)

    # Fields to show in the detail/edit view
    fieldsets = (
        (None, {'fields': ('username', 'email', 'password', 'profile_picture')}),
        ('Permissions', {'fields': ('is_staff', 'is_active', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2', 'profile_picture', 'is_staff', 'is_active')}
         ),
    )


# -----------------------------
# Social Account Admin
# -----------------------------
@admin.register(SocialAccount)
class SocialAccountAdmin(admin.ModelAdmin):
    list_display = ('platform', 'username', 'user', 'social_id', 'connected_at')
    list_filter = ('platform', 'connected_at')
    search_fields = ('username', 'user__username', 'social_id')
    readonly_fields = ('connected_at',)

    fieldsets = (
        (None, {'fields': ('user', 'platform', 'social_id', 'username')}),
        ('Credentials', {'fields': ('access_token', 'access_token_secret', 'refresh_token', 'token_expiry')}),
        ('Metadata', {'fields': ('meta_data', 'connected_at')}),
    )


# -----------------------------
# Post Admin
# -----------------------------
@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('user', 'short_content', 'status', 'scheduled_time', 'created_at')
    list_filter = ('status', 'created_at', 'scheduled_time')
    search_fields = ('content', 'user__username')
    readonly_fields = ('created_at', 'updated_at', 'posting_results')

    def short_content(self, obj):
        return obj.content[:50] + "..." if len(obj.content) > 50 else obj.content

    short_content.short_description = "Content"

    fieldsets = (
        (None, {'fields': ('user', 'content', 'media')}),
        ('Scheduling', {'fields': ('status', 'scheduled_time', 'target_accounts')}),
        ('Results', {'fields': ('posting_results',)}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )


# -----------------------------
# Post Analytics Admin
# -----------------------------
@admin.register(PostAnalytics)
class PostAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('user', 'platform', 'post_id', 'post_type', 'likes', 'comments', 'shares', 'impressions',
                    'fetched_at')
    list_filter = ('platform', 'post_type', 'created_at')
    search_fields = ('user__username', 'post_id')
    ordering = ('-created_at',)
    readonly_fields = ('fetched_at',)

    fieldsets = (
        (None, {'fields': ('user', 'platform', 'post_id', 'post_type')}),
        ('Metrics', {'fields': ('likes', 'comments', 'shares', 'impressions')}),
        ('Timestamps', {'fields': ('created_at', 'fetched_at')}),
    )


# -----------------------------
# Notification Admin
# -----------------------------
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'message', 'notification_type', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read', 'created_at')
    search_fields = ('message', 'user__username')
    ordering = ('-created_at',)


# -----------------------------
# Auto Reply Rule Admin
# -----------------------------
@admin.register(AutoReplyRule)
class AutoReplyRuleAdmin(admin.ModelAdmin):
    list_display = ('user', 'keyword', 'platform', 'reply_content', 'is_active')
    list_filter = ('platform', 'is_active')
    search_fields = ('keyword', 'user__username', 'reply_content')