import requests
import logging
import json
import urllib.parse
from django.conf import settings
from requests_oauthlib import OAuth1Session

logger = logging.getLogger(__name__)


class OAuthHandler:
    """
    Handles OAuth authentication and token exchange for:
    - Facebook
    - Instagram (via Facebook Graph API)
    - LinkedIn
    - Twitter (OAuth 1.0a)
    """

    # ---------------------------------------------------------------------
    # STEP 1: Generate Authorization URL
    # ---------------------------------------------------------------------
    @staticmethod
    def get_auth_url(platform, redirect_uri,user=None):

        # ---------------- FACEBOOK ----------------
        if platform == 'facebook':
            scopes = [
                'pages_show_list',
                'pages_read_engagement',
                'pages_manage_posts',
                'pages_manage_metadata',
                'business_management'
            ]

            return (
                f"https://www.facebook.com/v18.0/dialog/oauth?"
                f"client_id={settings.FACEBOOK_APP_ID}"
                f"&redirect_uri={redirect_uri}"
                f"&scope={','.join(scopes)}"
                f"&response_type=code"
            )

        # ---------------- INSTAGRAM (Facebook OAuth) ----------------
        elif platform == 'instagram':
            scopes = [
                'pages_show_list',
                'pages_read_engagement',
                'business_management'
            ]
            state = urllib.parse.quote(json.dumps({'platform': 'instagram'}))

            return (
                f"https://www.facebook.com/v18.0/dialog/oauth?"
                f"client_id={settings.FACEBOOK_APP_ID}"
                f"&redirect_uri={redirect_uri}"
                f"&scope={','.join(scopes)}"
                f"&response_type=code"
                f"&state={state}"
            )

        # ---------------- LINKEDIN ----------------
        elif platform == 'linkedin':
            scopes = [
                'w_member_social',
                'r_liteprofile',
                'openid',
                'profile',
                'email'
            ]

            return (
                f"https://www.linkedin.com/oauth/v2/authorization?"
                f"response_type=code"
                f"&client_id={settings.LINKEDIN_CLIENT_ID}"
                f"&redirect_uri={redirect_uri}"
                f"&scope={'%20'.join(scopes)}"
            )

        # ---------------- TWITTER ----------------
        elif platform == 'twitter':
            try:
                oauth = OAuth1Session(
                    client_key=settings.TWITTER_CONSUMER_KEY,
                    client_secret=settings.TWITTER_CONSUMER_SECRET,
                    callback_uri=redirect_uri
                )

                tokens = oauth.fetch_request_token(
                    "https://api.twitter.com/oauth/request_token"
                )

                return {
                    "url": f"https://api.twitter.com/oauth/authorize?oauth_token={tokens['oauth_token']}",
                    "oauth_token": tokens['oauth_token']
                }

            except Exception as e:
                logger.exception("Twitter OAuth URL error")
                return {"error": str(e)}

        return None

    # ---------------------------------------------------------------------
    # STEP 2: Exchange Code for Access Token
    # ---------------------------------------------------------------------
    @staticmethod
    def exchange_code_for_token(platform, code, redirect_uri=None, extra_data=None):
        extra_data = extra_data or {}

        try:
            # ---------------- FACEBOOK ----------------
            if platform == 'facebook':
                user_token = OAuthHandler._exchange_fb_code(code, redirect_uri)
                pages = OAuthHandler.fetch_facebook_pages(user_token)

                if not pages:
                    return {"success": False, "error": "No publishable Facebook Pages found."}

                return {
                    "success": True,
                    "pages": pages
                }

            # ---------------- INSTAGRAM ----------------
            elif platform == 'instagram':
                user_token = OAuthHandler._exchange_fb_code(code, redirect_uri)
                pages = OAuthHandler.fetch_facebook_pages(user_token)

                pages_with_ig = []

                for page in pages:
                    ig = OAuthHandler.fetch_instagram_business_account(
                        page['access_token'], page['id']
                    )
                    if ig:
                        page['instagram'] = ig
                        pages_with_ig.append(page)

                if not pages_with_ig:
                    return {
                        "success": False,
                        "error": "No Instagram Business Account connected to your Pages."
                    }

                return {
                    "success": True,
                    "pages": pages_with_ig
                }

            # ---------------- LINKEDIN ----------------
            elif platform == 'linkedin':
                url = "https://www.linkedin.com/oauth/v2/accessToken"
                payload = {
                    'grant_type': 'authorization_code',
                    'code': code,
                    'redirect_uri': redirect_uri,
                    'client_id': settings.LINKEDIN_CLIENT_ID,
                    'client_secret': settings.LINKEDIN_CLIENT_SECRET
                }

                res = requests.post(url, data=payload, timeout=15).json()
                if 'error' in res:
                    return {"success": False, "error": res.get('error_description')}

                profile = OAuthHandler.fetch_linkedin_profile(res['access_token'])
                return {"success": True, **profile, "access_token": res['access_token']}

            # ---------------- TWITTER ----------------
            elif platform == 'twitter':
                oauth = OAuth1Session(
                    settings.TWITTER_CONSUMER_KEY,
                    client_secret=settings.TWITTER_CONSUMER_SECRET,
                    resource_owner_key=extra_data.get('oauth_token'),
                    verifier=code
                )

                tokens = oauth.fetch_access_token(
                    "https://api.twitter.com/oauth/access_token"
                )

                return {
                    "success": True,
                    "access_token": tokens['oauth_token'],
                    "access_token_secret": tokens['oauth_token_secret'],
                    "username": tokens['screen_name'],
                    "social_id": tokens['user_id']
                }

            return {"success": False, "error": "Invalid Platform"}

        except Exception as e:
            logger.exception("OAuth exchange error")
            return {"success": False, "error": str(e)}

    # ---------------------------------------------------------------------
    # INTERNAL: Facebook Token Exchange (with Long-Lived Token)
    # ---------------------------------------------------------------------
    @staticmethod
    def _exchange_fb_code(code, redirect_uri):
        url = "https://graph.facebook.com/v18.0/oauth/access_token"
        params = {
            'client_id': settings.FACEBOOK_APP_ID,
            'client_secret': settings.FACEBOOK_APP_SECRET,
            'redirect_uri': redirect_uri,
            'code': code
        }

        data = requests.get(url, params=params, timeout=15).json()
        if 'error' in data:
            raise Exception(data['error']['message'])

        # Long-lived token
        long_params = {
            'grant_type': 'fb_exchange_token',
            'client_id': settings.FACEBOOK_APP_ID,
            'client_secret': settings.FACEBOOK_APP_SECRET,
            'fb_exchange_token': data['access_token']
        }

        long_data = requests.get(url, params=long_params, timeout=15).json()
        return long_data.get('access_token', data['access_token'])

    # ---------------------------------------------------------------------
    # HELPERS
    # ---------------------------------------------------------------------
    @staticmethod
    def fetch_facebook_pages(access_token):
        url = "https://graph.facebook.com/v18.0/me/accounts"
        params = {
            'fields': 'id,name,access_token,category,tasks',
            'access_token': access_token
        }

        data = requests.get(url, params=params, timeout=15).json()
        pages = data.get('data', [])

        return [
            p for p in pages
            if 'tasks' in p and 'CREATE_CONTENT' in p['tasks']
        ]

    @staticmethod
    def fetch_instagram_business_account(page_token, page_id):
        url = f"https://graph.facebook.com/v18.0/{page_id}"
        params = {
            'fields': 'instagram_business_account',
            'access_token': page_token
        }

        data = requests.get(url, params=params, timeout=15).json()
        ig = data.get('instagram_business_account')
        if not ig:
            return None

        ig_data = requests.get(
            f"https://graph.facebook.com/v18.0/{ig['id']}",
            params={'fields': 'id,username', 'access_token': page_token},
            timeout=15
        ).json()

        return ig_data if 'id' in ig_data else None

    @staticmethod
    def fetch_linkedin_profile(access_token):
        headers = {'Authorization': f'Bearer {access_token}'}
        data = requests.get(
            "https://api.linkedin.com/v2/me",
            headers=headers,
            timeout=15
        ).json()

        return {
            "social_id": data.get('id'),
            "username": f"{data.get('localizedFirstName', '')} {data.get('localizedLastName', '')}".strip()
        }

    @staticmethod
    def revoke_token(platform, access_token):
        if platform in ['facebook', 'instagram']:
            return requests.delete(
                "https://graph.facebook.com/v18.0/me/permissions",
                params={'access_token': access_token},
                timeout=10
            ).status_code == 200
        return False