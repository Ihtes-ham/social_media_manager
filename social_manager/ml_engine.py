import nltk
import pandas as pd
import google.generativeai as genai
from textblob import TextBlob
from collections import Counter
from django.conf import settings
from .models import PostAnalytics, Post

# --- Configuration ---
# Configure API Key for Google Gemini
if hasattr(settings, 'GEMINI_API_KEY') and settings.GEMINI_API_KEY:
    genai.configure(api_key=settings.GEMINI_API_KEY)

# --- NLTK Data Check ---
# We verify this at the module level to ensure data exists before functions run.
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')
    nltk.download('averaged_perceptron_tagger')
    nltk.download('punkt_tab')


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
    Analyzes PostAnalytics to find the hour of the day
    that yields the highest engagement.
    """
    analytics_data = PostAnalytics.objects.filter(user=user).values(
        'created_at', 'likes', 'comments', 'shares'
    )

    if not analytics_data:
        return "Not enough data to determine best time."

    df = pd.DataFrame(list(analytics_data))

    # Ensure created_at is datetime
    if not pd.api.types.is_datetime64_any_dtype(df['created_at']):
        df['created_at'] = pd.to_datetime(df['created_at'])

    df['hour'] = df['created_at'].dt.hour

    # Weighted engagement score
    df['engagement'] = df['likes'] + (df['comments'] * 2) + (df['shares'] * 3)

    hourly_stats = df.groupby('hour')['engagement'].mean()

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
    Recommends hashtags based on the user's previous successful posts.
    """
    posts = Post.objects.filter(user=user, status='posted').values_list('content', flat=True)

    if not posts:
        return ["#tech", "#developer", "#coding", "#growth"]

    all_hashtags = []
    for content in posts:
        tags = [word for word in content.split() if word.startswith("#")]
        all_hashtags.extend(tags)

    if not all_hashtags:
        return ["#fyp", "#trending", "#viral"]

    counts = Counter(all_hashtags)
    # Return top 5 hashtags
    top_tags = [tag for tag, count in counts.most_common(5)]
    return top_tags


# ---------------------------------------------------------
# 4. Content Optimization (Rule-Based Instant Check)
# ---------------------------------------------------------
def generate_content_suggestions(text):
    """
    Analyzes text and suggests improvements based on fixed rules.
    Good for instant feedback without calling external APIs.
    """
    if not text:
        return ["Start writing to get suggestions!"]

    blob = TextBlob(text)
    suggestions = []

    # Length Analysis
    word_count = len(text.split())
    if word_count < 5:
        suggestions.append("⚠️ Content is too short. Try adding more context.")
    elif word_count > 280:
        suggestions.append("⚠️ Content is long. Consider shortening it for Twitter.")

    # Sentiment Optimization
    polarity = blob.sentiment.polarity
    if -0.1 <= polarity <= 0.1:
        suggestions.append("💡 Your post is neutral. Use emotional words to increase engagement.")
    elif polarity < -0.5:
        suggestions.append("⚠️ Your tone is very negative. Ensure this matches your brand voice.")

    # Call to Action (CTA) Check
    cta_keywords = ['link', 'bio', 'click', 'comment', 'share', 'thoughts', '?', 'check']
    if not any(word in text.lower() for word in cta_keywords):
        suggestions.append("🚀 Tip: Add a Call-to-Action (e.g., 'Link in bio' or 'What do you think?').")

    if not suggestions:
        suggestions.append("✅ Great job! This content looks optimized.")

    return suggestions


# ---------------------------------------------------------
# 5. Generative AI Captions (Google Gemini)
# ---------------------------------------------------------
def generate_ai_caption(topic_or_draft):
    """
    Uses Google Gemini AI to rewrite or create captions.
    """
    # Check if API Key is configured
    if not hasattr(settings, 'GEMINI_API_KEY') or not settings.GEMINI_API_KEY:
        return ["Error: AI API Key not configured in settings."]

    try:
        model = genai.GenerativeModel('gemini-pro')

        prompt = (
            f"You are a social media manager. Write 3 engaging, viral-ready social media captions "
            f"for the following topic or draft. Include relevant emojis and 3-5 hashtags.\n\n"
            f"Topic/Draft: {topic_or_draft}"
        )

        response = model.generate_content(prompt)

        # Clean up response: Split by newlines and remove empty strings
        suggestions = [line.strip() for line in response.text.split('\n') if line.strip()]

        # Filter out lines that might be just numbers like "1." or "**Option 1**"
        clean_suggestions = [s for s in suggestions if len(s) > 10]

        return clean_suggestions[:3]  # Return top 3 valid suggestions

    except Exception as e:
        return [f"AI Error: {str(e)}", "Could not generate suggestions. Please try again later."]