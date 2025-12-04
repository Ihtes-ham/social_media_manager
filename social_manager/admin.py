from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, PostAnalytics

# -----------------------------
# User Admin
# -----------------------------
@admin.register(User)
class UserAdmin(BaseUserAdmin):
    # Fields to display in the list view
    list_display = ('username', 'email', 'is_staff', 'is_active', 'profile_picture')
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
# PostAnalytics Admin
# -----------------------------
@admin.register(PostAnalytics)
class PostAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('user', 'platform', 'post_id', 'post_type', 'likes', 'comments', 'shares', 'impressions', 'created_at', 'fetched_at')
    list_filter = ('platform', 'post_type', 'created_at')
    search_fields = ('user__username', 'post_id')
    ordering = ('-created_at',)
    readonly_fields = ('fetched_at',)

    # Optional: add field grouping in admin detail view
    fieldsets = (
        (None, {'fields': ('user', 'platform', 'post_id', 'post_type')}),
        ('Metrics', {'fields': ('likes', 'comments', 'shares', 'impressions')}),
        ('Timestamps', {'fields': ('created_at', 'fetched_at')}),
    )
