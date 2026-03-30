from django.core.management.base import BaseCommand
from social_manager.models import SocialAccount
from social_manager.services import SocialMediaGateway

class Command(BaseCommand):
    help = 'Refresh Facebook/Instagram access tokens'

    def handle(self, *args, **options):
        fb_accounts = SocialAccount.objects.filter(platform__in=['facebook', 'instagram'])
        for account in fb_accounts:
            try:
                new_token = SocialMediaGateway.refresh_facebook_token(account.access_token)
                if new_token:
                    account.access_token = new_token
                    account.save()
                    self.stdout.write(f'Refreshed: {account.platform} - {account.username}')
                else:
                    self.stdout.write(f'Could not refresh: {account.platform} - {account.username}')
            except Exception as e:
                self.stdout.write(f'Error: {e}')
