import nltk
import pandas as pd
from textblob import TextBlob
from collections import Counter
from django.conf import settings
from google import genai
from .models import PostAnalytics, Post


# ---------------------------------------------------------
# Gemini AI Client Initialization
# ---------------------------------------------------------
# Initialize the Gemini client once for performance
GEMINI_CLIENT = None

if hasattr(settings, "GEMINI_API_KEY") and settings.GEMINI_API_KEY:
    try:
        GEMINI_CLIENT = genai.Client(api_key=settings.GEMINI_API_KEY)
    except Exception:
        GEMINI_CLIENT = None


# ---------------------------------------------------------
# NLTK Data Check
# ---------------------------------------------------------
def ensure_nltk_data():
    """Ensure required NLTK datasets are installed."""
    try:
        nltk.data.find("tokenizers/punkt")
    except LookupError:
        nltk.download("punkt")
        nltk.download("averaged_perceptron_tagger")


ensure_nltk_data()


# ---------------------------------------------------------
# 1. Sentiment Analysis
# ---------------------------------------------------------
def analyze_sentiment(text):
    """
    Returns sentiment polarity:
    > 0: Positive
    < 0: Negative
    = 0: Neutral
    """

    if not text:
        return 0, "Neutral"

    analysis = TextBlob(text)
    polarity = analysis.sentiment.polarity

    if polarity > 0.1:
        return polarity, "Positive"
    elif polarity < -0.1:
        return polarity, "Negative"
    else:
        return polarity, "Neutral"


# ---------------------------------------------------------
# 2. Best Posting Time
# ---------------------------------------------------------
def get_best_posting_time(user):
    """
    Analyzes PostAnalytics to determine the best posting hour
    based on engagement.
    """

    analytics_data = PostAnalytics.objects.filter(user=user).values(
        "created_at", "likes", "comments", "shares"
    )

    if not analytics_data:
        return "Not enough data to determine best time."

    df = pd.DataFrame(list(analytics_data))

    if df.empty:
        return "Not enough data."

    # Ensure datetime format
    if not pd.api.types.is_datetime64_any_dtype(df["created_at"]):
        df["created_at"] = pd.to_datetime(df["created_at"])

    df["hour"] = df["created_at"].dt.hour

    # Weighted engagement score
    df["engagement"] = df["likes"] + (df["comments"] * 2) + (df["shares"] * 3)

    hourly_stats = df.groupby("hour")["engagement"].mean()

    if hourly_stats.empty:
        return "12:00 PM"

    best_hour = hourly_stats.idxmax()

    if best_hour == 0:
        return "12:00 AM"
    elif best_hour < 12:
        return f"{best_hour}:00 AM"
    elif best_hour == 12:
        return "12:00 PM"
    else:
        return f"{best_hour - 12}:00 PM"


# ---------------------------------------------------------
# 3. Hashtag Suggestions (Historical)
# ---------------------------------------------------------
def suggest_hashtags(user):
    """
    Suggest hashtags based on previous successful posts.
    """

    posts = Post.objects.filter(user=user, status="posted").values_list(
        "content", flat=True
    )

    if not posts:
        return ["#tech", "#developer", "#coding", "#growth"]

    all_hashtags = []

    for content in posts:
        tags = [word for word in content.split() if word.startswith("#")]
        all_hashtags.extend(tags)

    if not all_hashtags:
        return ["#fyp", "#trending", "#viral"]

    counts = Counter(all_hashtags)

    top_tags = [tag for tag, count in counts.most_common(5)]

    return top_tags


# ---------------------------------------------------------
# 4. Content Optimization Suggestions
# ---------------------------------------------------------
def generate_content_suggestions(text):
    """
    Analyze text and suggest improvements using rule-based checks.
    """

    if not text:
        return ["Start writing to get suggestions!"]

    blob = TextBlob(text)

    suggestions = []

    word_count = len(text.split())

    # Length check
    if word_count < 5:
        suggestions.append("⚠️ Content is too short. Try adding more context.")
    elif word_count > 280:
        suggestions.append(
            "⚠️ Content is long. Consider shortening it for Twitter."
        )

    # Sentiment check
    polarity = blob.sentiment.polarity

    if -0.1 <= polarity <= 0.1:
        suggestions.append(
            "💡 Your post is neutral. Use emotional words to increase engagement."
        )
    elif polarity < -0.5:
        suggestions.append(
            "⚠️ Your tone is very negative. Ensure this matches your brand voice."
        )

    # CTA Check
    cta_keywords = [
        "link",
        "bio",
        "click",
        "comment",
        "share",
        "thoughts",
        "?",
        "check",
    ]

    if not any(word in text.lower() for word in cta_keywords):
        suggestions.append(
            "🚀 Tip: Add a Call-to-Action (e.g., 'Link in bio' or 'What do you think?')."
        )

    if not suggestions:
        suggestions.append("✅ Great job! This content looks optimized.")

    return suggestions


# ---------------------------------------------------------
# 5. AI Caption Generator (Gemini)
# ---------------------------------------------------------
def generate_ai_caption(topic_or_draft):
    """
    Generate social media captions using Gemini AI.
    """

    if GEMINI_CLIENT is None:
        return ["AI Error: Gemini API key not configured properly."]

    try:

        prompt = f"""
You are a professional social media manager.

Write 3 engaging and viral-ready captions for the following topic or draft.

Rules:
- Include emojis
- Include 3–5 relevant hashtags
- Make the captions engaging and shareable

Topic/Draft:
{topic_or_draft}
"""

        response = GEMINI_CLIENT.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt,
        )

        if not response.text:
            return ["AI could not generate captions."]

        lines = response.text.split("\n")

        captions = [
            line.strip()
            for line in lines
            if line.strip() and len(line.strip()) > 10
        ]

        return captions[:3]

    except Exception as e:
        return [
            f"AI Error: {str(e)}",
            "Could not generate captions. Please try again later.",
        ]