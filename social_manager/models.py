from django.contrib.auth.models import AbstractUser
from django.db import models
from django.conf import settings

# Create your models here.
class User(AbstractUser):
    profile_picture = models.ImageField(upload_to='profiles/', null=True, blank=True)

    def __str__(self):
        return self.username


POST_TYPE_CHOICES = (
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

class PostAnalytics(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='analytics')
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    post_id = models.CharField(max_length=100)  # ID from social media
    post_type = models.CharField(max_length=20, choices=POST_TYPE_CHOICES)
    likes = models.IntegerField(default=0)
    comments = models.IntegerField(default=0)
    shares = models.IntegerField(default=0)
    impressions = models.IntegerField(default=0)
    created_at = models.DateTimeField()  # time post was created on social media
    fetched_at = models.DateTimeField(auto_now=True)  # time data was fetched

    class Meta:
        unique_together = ('platform', 'post_id')
        indexes = [
            models.Index(fields=['platform', 'post_id']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.platform} - {self.post_id}"


SOCIAL_CHOICES = (
    ('twitter', 'Twitter'),
    ('instagram', 'Instagram'),
    ('facebook', 'Facebook'),
    ('linkedin', 'LinkedIn'),
)

class SocialAccount(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='social_accounts')
    platform = models.CharField(max_length=20, choices=SOCIAL_CHOICES)
    access_token = models.TextField()
    refresh_token = models.TextField(blank=True, null=True)
    token_expiry = models.DateTimeField(blank=True, null=True)
    connected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'platform')  # prevent duplicate accounts

    def __str__(self):
        return f"{self.user.username} - {self.platform}"
