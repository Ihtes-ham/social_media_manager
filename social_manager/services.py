import requests
import tweepy
import os
import logging
from django.conf import settings
from requests.exceptions import RequestException, HTTPError, Timeout, ConnectionError

logger = logging.getLogger(__name__)


class SocialMediaGateway:
    """
    Production-ready gateway for Real API interactions.
    Now with:
    - Comprehensive error handling
    - Detailed logging
    - Error type classification
    - Retry recommendations
    """

    # -------------------------------------------------------------------------
    # TWITTER / X
    # -------------------------------------------------------------------------
    @staticmethod
    def post_to_twitter(access_token, access_token_secret, content, media_path=None):
        """
        Posts to Twitter v2 API using Tweepy.

        Args:
            access_token: OAuth 1.0a access token
            access_token_secret: OAuth 1.0a secret
            content: Tweet text (max 280 chars)
            media_path: Optional local path to media file

        Returns:
            dict: {
                "success": bool,
                "post_id": str (if success),
                "error": str (if failed),
                "error_type": str (if failed),
                "retry": bool (if should retry)
            }
        """
        try:
            # Validate content length
            if len(content) > 280:
                return {
                    "success": False,
                    "error": "Tweet exceeds 280 characters",
                    "error_type": "validation_error",
                    "retry": False
                }

            client = tweepy.Client(
                consumer_key=settings.TWITTER_CONSUMER_KEY,
                consumer_secret=settings.TWITTER_CONSUMER_SECRET,
                access_token=access_token,
                access_token_secret=access_token_secret
            )

            media_id = None
            if media_path and os.path.exists(media_path):
                try:
                    auth = tweepy.OAuth1UserHandler(
                        settings.TWITTER_CONSUMER_KEY,
                        settings.TWITTER_CONSUMER_SECRET,
                        access_token,
                        access_token_secret
                    )
                    api = tweepy.API(auth)
                    media = api.media_upload(filename=media_path)
                    media_id = media.media_id
                    logger.info(f"Twitter media uploaded successfully: {media_id}")

                except tweepy.TweepyException as e:
                    logger.error(f"Twitter media upload failed: {e}")
                    return {
                        "success": False,
                        "error": f"Media upload failed: {str(e)}",
                        "error_type": "media_error",
                        "retry": True
                    }

            response = client.create_tweet(
                text=content,
                media_ids=[media_id] if media_id else None
            )

            post_id = str(response.data["id"])
            logger.info(f"Twitter post successful: {post_id}")
            return {"success": True, "post_id": post_id}

        except tweepy.errors.Unauthorized as e:
            logger.error(f"Twitter authentication failed: {e}")
            return {
                "success": False,
                "error": "Authentication failed. Please reconnect your Twitter account.",
                "error_type": "auth_error",
                "retry": False
            }

        except tweepy.errors.TooManyRequests as e:
            logger.warning(f"Twitter rate limit reached: {e}")
            return {
                "success": False,
                "error": "Twitter rate limit reached. Please try again in 15 minutes.",
                "error_type": "rate_limit",
                "retry": True,
                "retry_after": 900  # 15 minutes
            }

        except tweepy.errors.Forbidden as e:
            logger.error(f"Twitter access forbidden: {e}")
            return {
                "success": False,
                "error": "Access forbidden. Check your app permissions or account status.",
                "error_type": "permission_error",
                "retry": False
            }

        except tweepy.errors.BadRequest as e:
            logger.error(f"Twitter bad request: {e}")
            return {
                "success": False,
                "error": f"Invalid request: {str(e)}",
                "error_type": "validation_error",
                "retry": False
            }

        except ConnectionError as e:
            logger.error(f"Twitter connection error: {e}")
            return {
                "success": False,
                "error": "Network connection failed. Please check your internet.",
                "error_type": "network_error",
                "retry": True
            }

        except Exception as e:
            logger.exception(f"Unexpected Twitter error: {e}")
            return {
                "success": False,
                "error": f"An unexpected error occurred: {str(e)}",
                "error_type": "unknown_error",
                "retry": True
            }

    @staticmethod
    def fetch_twitter_metrics(access_token, post_id):
        """
        Fetches public metrics for a Tweet using API v2.

        Returns:
            dict: {"likes": int, "comments": int, "shares": int, "impressions": int}
            or {"error": str} on failure
        """
        try:
            if not settings.TWITTER_BEARER_TOKEN:
                logger.error("TWITTER_BEARER_TOKEN not configured")
                return {"error": "Analytics not configured"}

            client = tweepy.Client(bearer_token=settings.TWITTER_BEARER_TOKEN)

            response = client.get_tweet(
                post_id,
                tweet_fields=['public_metrics']
            )

            if response.data:
                metrics = response.data.public_metrics
                result = {
                    "likes": metrics.get('like_count', 0),
                    "comments": metrics.get('reply_count', 0),
                    "shares": metrics.get('retweet_count', 0),
                    "impressions": metrics.get('impression_count', 0)
                }
                logger.info(f"Fetched Twitter metrics for {post_id}: {result}")
                return result

            return {"error": "No data returned"}

        except tweepy.errors.Unauthorized:
            logger.error("Twitter Bearer token invalid")
            return {"error": "Authentication failed"}

        except tweepy.errors.NotFound:
            logger.warning(f"Tweet {post_id} not found")
            return {"error": "Tweet not found or deleted"}

        except Exception as e:
            logger.exception(f"Twitter metrics fetch error: {e}")
            return {"error": str(e)}

    # -------------------------------------------------------------------------
    # FACEBOOK
    # -------------------------------------------------------------------------
    @staticmethod
    def post_to_facebook(access_token, page_id, content, media_url=None):
        """
        Posts to Facebook Page via Graph API.

        Args:
            access_token: Page access token
            page_id: Facebook Page ID
            content: Post message
            media_url: Optional PUBLIC image URL (not local path)

        Returns:
            dict: {"success": bool, "post_id": str or "error": str}
        """
        try:
            # Validate media URL is public
            if media_url and ('localhost' in media_url or '127.0.0.1' in media_url):
                return {
                    "success": False,
                    "error": "Media URL must be publicly accessible (not localhost)",
                    "error_type": "validation_error"
                }

            if media_url:
                # Post with image
                url = f"https://graph.facebook.com/v18.0/{page_id}/photos"
                payload = {
                    "message": content,
                    "url": media_url,  # Use URL instead of file upload
                    "access_token": access_token
                }
                r = requests.post(url, data=payload, timeout=30)
            else:
                # Text-only post
                url = f"https://graph.facebook.com/v18.0/{page_id}/feed"
                payload = {
                    "message": content,
                    "access_token": access_token
                }
                r = requests.post(url, data=payload, timeout=30)

            data = r.json()

            if "id" in data:
                logger.info(f"Facebook post successful: {data['id']}")
                return {"success": True, "post_id": data["id"]}

            # Handle errors
            error_msg = data.get("error", {})
            error_code = error_msg.get("code")
            error_text = error_msg.get("message", "Unknown error")

            # Classify error
            if error_code == 190:  # Invalid token
                error_type = "auth_error"
                retry = False
            elif error_code in [368, 459]:  # Rate limit
                error_type = "rate_limit"
                retry = True
            else:
                error_type = "api_error"
                retry = True

            logger.error(f"Facebook API error {error_code}: {error_text}")
            return {
                "success": False,
                "error": error_text,
                "error_type": error_type,
                "retry": retry,
                "error_code": error_code
            }

        except Timeout:
            logger.error("Facebook request timeout")
            return {
                "success": False,
                "error": "Request timed out. Please try again.",
                "error_type": "timeout",
                "retry": True
            }

        except ConnectionError as e:
            logger.error(f"Facebook connection error: {e}")
            return {
                "success": False,
                "error": "Network connection failed",
                "error_type": "network_error",
                "retry": True
            }

        except Exception as e:
            logger.exception(f"Facebook post error: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_type": "unknown_error",
                "retry": True
            }

    @staticmethod
    def fetch_facebook_metrics(access_token, post_id):
        """
        Fetch likes, comments, and shares for a specific FB post.
        """
        try:
            url = f"https://graph.facebook.com/v18.0/{post_id}"
            params = {
                "fields": "likes.summary(true),comments.summary(true),shares",
                "access_token": access_token
            }
            r = requests.get(url, params=params, timeout=15)
            data = r.json()

            if "error" in data:
                error_code = data["error"].get("code")
                if error_code == 190:
                    logger.error("Facebook token expired")
                    return {"error": "Token expired"}
                logger.error(f"Facebook metrics error: {data['error']}")
                return {"error": data["error"].get("message")}

            result = {
                "likes": data.get("likes", {}).get("summary", {}).get("total_count", 0),
                "comments": data.get("comments", {}).get("summary", {}).get("total_count", 0),
                "shares": data.get("shares", {}).get("count", 0),
                "impressions": 0  # Requires insights API
            }
            logger.info(f"Fetched Facebook metrics for {post_id}: {result}")
            return result

        except Exception as e:
            logger.exception(f"Facebook metrics fetch error: {e}")
            return {"error": str(e)}

    @staticmethod
    def fetch_facebook_comments(access_token, post_id):
        """
        Fetches latest comments for a post.
        """
        try:
            url = f"https://graph.facebook.com/v18.0/{post_id}/comments"
            params = {
                "access_token": access_token,
                "summary": "true",
                "filter": "stream",
                "fields": "id,message,from"
            }
            r = requests.get(url, params=params, timeout=15)
            data = r.json()

            if "error" in data:
                logger.error(f"Facebook comments fetch error: {data['error']}")
                return []

            comments = data.get("data", [])
            logger.info(f"Fetched {len(comments)} Facebook comments for {post_id}")
            return comments

        except Exception as e:
            logger.exception(f"Facebook comments error: {e}")
            return []

    @staticmethod
    def reply_to_facebook_comment(access_token, comment_id, message):
        """
        Replies to a Facebook comment.
        """
        try:
            url = f"https://graph.facebook.com/v18.0/{comment_id}/comments"
            payload = {
                "message": message,
                "access_token": access_token
            }
            r = requests.post(url, data=payload, timeout=15)
            result = r.json()

            if "id" in result:
                logger.info(f"Replied to Facebook comment {comment_id}")
                return {"success": True, "reply_id": result["id"]}

            return {"success": False, "error": result.get("error", {}).get("message")}

        except Exception as e:
            logger.exception(f"Facebook reply error: {e}")
            return {"success": False, "error": str(e)}

    # -------------------------------------------------------------------------
    # LINKEDIN
    # -------------------------------------------------------------------------
    @staticmethod
    def post_to_linkedin(access_token, user_urn, content, media_url=None):
        """
        Posts to LinkedIn UGC API.

        Args:
            access_token: OAuth 2.0 access token
            user_urn: LinkedIn member URN (e.g., 'urn:li:person:ABC123')
            content: Post text
            media_url: Optional image URL (not implemented yet)

        Returns:
            dict: {"success": bool, "post_id": str or "error": str}
        """
        try:
            # Ensure URN format
            if not user_urn.startswith("urn:li:"):
                user_urn = f"urn:li:person:{user_urn}"

            url = "https://api.linkedin.com/v2/ugcPosts"
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
                "X-Restli-Protocol-Version": "2.0.0"
            }

            payload = {
                "author": user_urn,
                "lifecycleState": "PUBLISHED",
                "specificContent": {
                    "com.linkedin.ugc.ShareContent": {
                        "shareCommentary": {"text": content},
                        "shareMediaCategory": "NONE"
                    }
                },
                "visibility": {
                    "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
                }
            }

            r = requests.post(url, headers=headers, json=payload, timeout=30)

            if r.status_code == 201:
                post_id = r.json()["id"]
                logger.info(f"LinkedIn post successful: {post_id}")
                return {"success": True, "post_id": post_id}

            # Handle errors
            error_data = r.json()
            error_msg = error_data.get("message", r.text)

            if r.status_code == 401:
                error_type = "auth_error"
            elif r.status_code == 429:
                error_type = "rate_limit"
            else:
                error_type = "api_error"

            logger.error(f"LinkedIn post failed: {r.status_code} - {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "error_type": error_type,
                "status_code": r.status_code
            }

        except Exception as e:
            logger.exception(f"LinkedIn post error: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_type": "unknown_error"
            }

    @staticmethod
    def fetch_linkedin_metrics(access_token, post_urn):
        """
        Fetches social actions for a LinkedIn Share URN.
        """
        try:
            # Ensure URN is URL-encoded
            encoded_urn = requests.utils.quote(post_urn, safe='')
            url = f"https://api.linkedin.com/v2/socialActions/{encoded_urn}"

            headers = {"Authorization": f"Bearer {access_token}"}
            r = requests.get(url, headers=headers, timeout=15)

            if r.status_code != 200:
                logger.error(f"LinkedIn metrics failed: {r.status_code}")
                return {"error": f"API returned {r.status_code}"}

            data = r.json()
            result = {
                "likes": data.get('likesSummary', {}).get('totalLikes', 0),
                "comments": data.get('commentsSummary', {}).get('totalFirstLevelComments', 0),
                "shares": 0,  # LinkedIn v2 API limitation
                "impressions": 0
            }
            logger.info(f"Fetched LinkedIn metrics for {post_urn}: {result}")
            return result

        except Exception as e:
            logger.exception(f"LinkedIn metrics error: {e}")
            return {"error": str(e)}

    # -------------------------------------------------------------------------
    # INSTAGRAM
    # -------------------------------------------------------------------------
    @staticmethod
    def post_to_instagram(access_token, ig_user_id, content, media_url):
        """
        Posts to Instagram Business Account.

        Args:
            access_token: Page access token
            ig_user_id: Instagram Business Account ID
            content: Caption text
            media_url: PUBLIC image URL (REQUIRED, no localhost)

        Returns:
            dict: {"success": bool, "post_id": str or "error": str}
        """
        if not media_url:
            return {
                "success": False,
                "error": "Instagram requires an image URL",
                "error_type": "validation_error"
            }

        # Validate URL is public
        if 'localhost' in media_url or '127.0.0.1' in media_url:
            return {
                "success": False,
                "error": "Instagram requires a public URL (not localhost). Use Cloudinary or S3.",
                "error_type": "validation_error"
            }

        try:
            # Step 1: Create media container
            url_container = f"https://graph.facebook.com/v18.0/{ig_user_id}/media"
            payload = {
                "image_url": media_url,
                "caption": content,
                "access_token": access_token
            }
            r = requests.post(url_container, data=payload, timeout=30)
            data = r.json()

            if "id" not in data:
                error_msg = data.get("error", {}).get("message", "Container creation failed")
                logger.error(f"Instagram container error: {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                    "error_type": "api_error"
                }

            container_id = data["id"]
            logger.info(f"Instagram container created: {container_id}")

            # Step 2: Publish the container
            url_publish = f"https://graph.facebook.com/v18.0/{ig_user_id}/media_publish"
            payload_pub = {
                "creation_id": container_id,
                "access_token": access_token
            }
            r_pub = requests.post(url_publish, data=payload_pub, timeout=30)
            pub_data = r_pub.json()

            if "id" in pub_data:
                post_id = pub_data["id"]
                logger.info(f"Instagram post successful: {post_id}")
                return {"success": True, "post_id": post_id}

            error_msg = pub_data.get("error", {}).get("message", "Publish failed")
            logger.error(f"Instagram publish error: {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "error_type": "api_error"
            }

        except Exception as e:
            logger.exception(f"Instagram post error: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_type": "unknown_error"
            }

    @staticmethod
    def fetch_instagram_metrics(access_token, ig_media_id):
        """
        Fetches metrics for an Instagram Media Object.
        """
        try:
            url = f"https://graph.facebook.com/v18.0/{ig_media_id}"
            params = {
                "fields": "like_count,comments_count",
                "access_token": access_token
            }
            r = requests.get(url, params=params, timeout=15)
            data = r.json()

            if "error" in data:
                logger.error(f"Instagram metrics error: {data['error']}")
                return {"error": data["error"].get("message")}

            result = {
                "likes": data.get("like_count", 0),
                "comments": data.get("comments_count", 0),
                "shares": 0,  # Instagram doesn't provide share count
                "impressions": 0  # Requires insights API with different permissions
            }
            logger.info(f"Fetched Instagram metrics for {ig_media_id}: {result}")
            return result

        except Exception as e:
            logger.exception(f"Instagram metrics error: {e}")
            return {"error": str(e)}

    # -------------------------------------------------------------------------
    # TOKEN MANAGEMENT
    # -------------------------------------------------------------------------
    @staticmethod
    def refresh_facebook_token(current_token):
        """
        Exchanges a short-lived token for a long-lived one (60 days).
        """
        try:
            url = "https://graph.facebook.com/v18.0/oauth/access_token"
            params = {
                "grant_type": "fb_exchange_token",
                "client_id": settings.FACEBOOK_APP_ID,
                "client_secret": settings.FACEBOOK_APP_SECRET,
                "fb_exchange_token": current_token
            }
            r = requests.get(url, params=params, timeout=15)
            data = r.json()

            if "access_token" in data:
                logger.info("Facebook token refreshed successfully")
                return data["access_token"]

            logger.error(f"Facebook token refresh failed: {data}")
            return None

        except Exception as e:
            logger.exception(f"Facebook token refresh error: {e}")
            return None

    @staticmethod
    def validate_token(platform, access_token):
        """
        Validates if a token is still valid.

        Returns:
            dict: {"valid": bool, "expires_in": int (seconds) or None}
        """
        try:
            if platform == 'facebook':
                url = "https://graph.facebook.com/v18.0/me"
                params = {"access_token": access_token}
                r = requests.get(url, params=params, timeout=10)
                return {"valid": r.status_code == 200}

            elif platform == 'instagram':
                # Instagram uses same validation as Facebook
                url = "https://graph.facebook.com/v18.0/me"
                params = {"access_token": access_token}
                r = requests.get(url, params=params, timeout=10)
                return {"valid": r.status_code == 200}

            elif platform == 'linkedin':
                headers = {"Authorization": f"Bearer {access_token}"}
                r = requests.get("https://api.linkedin.com/v2/me", headers=headers, timeout=10)
                return {"valid": r.status_code == 200}

            elif platform == 'twitter':
                # Twitter OAuth 1.0a doesn't expire, but can be revoked
                # Would need to make a test API call
                return {"valid": True}  # Assume valid unless API call fails

            return {"valid": False}

        except Exception as e:
            logger.exception(f"Token validation error for {platform}: {e}")
            return {"valid": False}