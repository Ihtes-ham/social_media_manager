# SocialSync — AI-Powered Social Media Management Platform

> Final Year Project | The Islamia University of Bahawalpur | BS Software Engineering 2025–26

**Team Members:**
- Ihtesham-ul-Haq (Leader) — F22BSEEN1E02030

**Supervisors:** Ma'am Alisha Fida & Sir Umair Zafar Khan

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Installation & Setup](#installation--setup)
- [Environment Variables](#environment-variables)
- [Running the Project](#running-the-project)
- [API Documentation](#api-documentation)
- [API Endpoints](#api-endpoints)
- [Database Models](#database-models)
- [Celery Background Tasks](#celery-background-tasks)
- [ML & AI Engine](#ml--ai-engine)
- [OAuth Integration](#oauth-integration)
- [Frontend Pages](#frontend-pages)
- [Screenshots](#screenshots)

---

## Overview

SocialSync is a full-stack, AI-powered social media management platform that allows users to manage multiple social media accounts — Twitter, Instagram, Facebook, and LinkedIn — from a single unified dashboard. It provides real-time analytics, AI-generated content suggestions, smart post scheduling, automated engagement, team collaboration, competitor tracking, and downloadable performance reports.

---

## Features

| Feature | Description |
|---|---|
| Multi-platform posting | Post to Twitter, Instagram, Facebook, LinkedIn simultaneously |
| Smart Scheduling | Visual calendar scheduler with Celery-powered background execution |
| AI Caption Generator | Gemini 2.0 Flash generates 3 viral-ready captions with hashtags |
| Sentiment Analysis | TextBlob-based sentiment scoring for post content |
| Best Posting Time | Pandas time-series analysis on historical engagement data |
| Hashtag Suggestions | Extracted from your most successful past posts |
| Advanced Analytics | Likes, comments, shares, impressions — per platform |
| Growth Tracking | Follower growth snapshots over time with Chart.js graphs |
| Performance Reports | Auto-generated PDF reports via ReportLab, downloadable |
| Unified Inbox | All comments from all platforms in one view |
| Auto-Reply Rules | Keyword-triggered automated replies per platform |
| Team Collaboration | Organizations, role-based access (Owner/Admin/Viewer), email invites |
| Competitor Analysis | Track competitor accounts and compare engagement |
| Content Library | Media asset management and reusable content templates |
| Post Queues | Organize posts into named queues with scheduling |
| Goals & Metrics | Set custom growth goals and track progress |
| Audit Logs | Full activity log for team accountability |
| Swagger Docs | Auto-generated interactive API documentation |

---

## Tech Stack

**Backend**
- Python 3.11
- Django 4.2 + Django REST Framework
- PostgreSQL
- Redis
- Celery + Celery Beat (scheduled tasks)
- JWT Authentication (djangorestframework-simplejwt)
- django-cryptography (Fernet token encryption)
- ReportLab (PDF generation)
- Tweepy v2 (Twitter API)
- Requests + Requests-OAuthlib (Facebook, Instagram, LinkedIn)

**AI / ML**
- Google Gemini 2.0 Flash (AI caption generation)
- TextBlob (sentiment analysis)
- NLTK (tokenization)
- Pandas (engagement time-series analysis)

**Frontend**
- HTML5, CSS3, JavaScript (Vanilla)
- Chart.js 4.4 (analytics graphs)
- Tailwind CSS + Bootstrap (utility classes)
- Google Fonts — Instrument Serif + DM Sans

**DevOps**
- Cloudinary (media storage)
- django-redis (caching)
- drf-yasg (Swagger / ReDoc API docs)

---

## Project Structure

```
ai_social_manager/
│
├── social_media_manager/        # Django project config
│   ├── settings.py
│   ├── urls.py
│   ├── celery.py
│   ├── asgi.py
│   └── wsgi.py
│
├── social_manager/              # Main Django app
│   ├── models.py                # 22+ database models
│   ├── views.py                 # 60+ API views
│   ├── serializers.py           # DRF serializers
│   ├── services.py              # Social media API integrations
│   ├── tasks.py                 # 7 Celery background tasks
│   ├── ml_engine.py             # AI/ML functions
│   ├── utils.py                 # OAuth handler
│   ├── urls.py                  # App URL patterns
│   ├── admin.py                 # Django admin configuration
│   └── apps.py
│
├── frontend/                    # HTML templates
│   ├── home.html                # Landing page
│   ├── login.html               # Login + Register
│   ├── dashboard.html           # Main dashboard
│   ├── analytics.html           # Analytics & charts
│   ├── create-post.html         # Post composer
│   ├── scheduler.html           # Visual calendar
│   ├── inbox.html               # Unified comment inbox
│   ├── growth.html              # Follower growth tracking
│   ├── reports.html             # Performance reports
│   ├── team.html                # Team management
│   ├── competitors.html         # Competitor analysis
│   ├── automation.html          # Auto-reply rules
│   ├── oauth_callback.html      # OAuth redirect handler
│   └── accept_invite.html       # Team invitation flow
│
├── manage.py
├── requirements.txt
├── .env                         # Environment variables (not committed)
└── README.md
```

---

## Installation & Setup



### 1. Create and activate virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Install NLTK data

```bash
python -c "import nltk; nltk.download('punkt'); nltk.download('averaged_perceptron_tagger')"
```

### 4. Set up PostgreSQL database

```bash
sudo -u postgres psql
CREATE DATABASE social_manager_db;
CREATE USER social_user WITH PASSWORD 'yourpassword';
GRANT ALL PRIVILEGES ON DATABASE social_manager_db TO social_user;
\q
```

### 5. Set up Redis

```bash
sudo apt install redis-server
sudo systemctl start redis
sudo systemctl enable redis
```

### 6. Configure environment variables

```bash
cp .env.example .env
# Edit .env with your credentials (see Environment Variables section)
```

### 7. Run migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### 8. Create superuser

```bash
python manage.py createsuperuser
```

---

## Environment Variables

Create a `.env` file in the project root with the following:

```env
# Django
SECRET_KEY=your-secret-key-here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DB_NAME=social_manager_db
DB_USER=social_user
DB_PASSWORD=yourpassword
DB_HOST=localhost
DB_PORT=5432

# Redis & Celery
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1

# Twitter
TWITTER_CONSUMER_KEY=your_twitter_consumer_key
TWITTER_CONSUMER_SECRET=your_twitter_consumer_secret

# Facebook & Instagram
FACEBOOK_APP_ID=your_facebook_app_id
FACEBOOK_APP_SECRET=your_facebook_app_secret

# LinkedIn
LINKEDIN_CLIENT_ID=your_linkedin_client_id
LINKEDIN_CLIENT_SECRET=your_linkedin_client_secret

# Google Gemini AI
GEMINI_API_KEY=your_gemini_api_key

# Cloudinary (media storage)
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_cloudinary_api_key
CLOUDINARY_API_SECRET=your_cloudinary_api_secret

# Encryption
FERNET_KEY=your_fernet_encryption_key
```

Generate a Fernet key:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

---

## Running the Project

Open **3 terminal tabs** and run one command in each:

**Terminal 1 — Django server:**
```bash
source venv/bin/activate
python manage.py runserver
```

**Terminal 2 — Celery worker:**
```bash
source venv/bin/activate
celery -A social_media_manager worker --loglevel=info
```

**Terminal 3 — Celery Beat (scheduled tasks):**
```bash
source venv/bin/activate
celery -A social_media_manager beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

Then open: [http://127.0.0.1:8000](http://127.0.0.1:8000)

---

## API Documentation

Once the server is running, interactive API docs are available at:

| URL | Description |
|---|---|
| `/swagger/` | Swagger UI — interactive API explorer |
| `/redoc/` | ReDoc — clean API reference |
| `/admin/` | Django admin panel |

---

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register/` | Register new user |
| POST | `/api/auth/login/` | Login — returns JWT tokens |
| POST | `/api/auth/token/refresh/` | Refresh access token |
| GET/PUT | `/api/auth/profile/` | View / update profile |

### Posts
| Method | Endpoint | Description |
|---|---|---|
| GET/POST | `/api/posts/` | List / create posts |
| GET/PUT/DELETE | `/api/posts/<id>/` | Get / update / delete post |
| GET | `/api/posts/<id>/versions/` | Post version history |

### Analytics
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/analytics/` | List analytics records |
| GET | `/api/analytics/summary/` | Aggregated summary |
| GET | `/api/analytics/advanced/` | Advanced metrics |
| GET | `/api/analytics/engagement-rate/` | Engagement rate calculation |
| GET | `/api/analytics/platform-comparison/` | Compare platforms |

### Social Accounts
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/social-accounts/` | List connected accounts |
| POST | `/api/social-accounts/connect/` | Connect new account |
| DELETE | `/api/social-accounts/<id>/disconnect/` | Disconnect account |
| GET | `/api/social-accounts/auth-url/` | Get OAuth URL |
| GET | `/api/social-accounts/oauth/exchange/` | Exchange OAuth code |

### AI Insights
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/insights/ai-recommendations/` | AI caption + hashtag suggestions |
| POST | `/api/insights/check-sentiment/` | Analyze text sentiment |

### Dashboard
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/dashboard/totals/` | KPI totals |
| GET | `/api/dashboard/charts/` | Chart data |

### Growth & Reports
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/growth/` | Growth snapshots |
| GET | `/api/growth/chart/` | Growth chart data |
| GET/POST | `/api/reports/` | List / generate reports |
| GET | `/api/reports/<id>/download/` | Download PDF report |

### Team & Organizations
| Method | Endpoint | Description |
|---|---|---|
| GET/POST | `/api/organizations/` | List / create organizations |
| POST | `/api/organizations/<id>/invite/` | Invite team member |
| GET | `/api/invitations/<token>/accept/` | Accept invitation |
| DELETE | `/api/organizations/<id>/members/<id>/` | Remove member |

### Engagement & Inbox
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/inbox/` | Unified comment inbox |
| POST | `/api/inbox/<id>/reply/` | Reply to comment |
| POST | `/api/inbox/<id>/flag/` | Flag comment |
| POST | `/api/inbox/bulk-reply/` | Bulk reply |

### Automation
| Method | Endpoint | Description |
|---|---|---|
| GET/POST | `/api/automation/auto-replies/` | List / create auto-reply rules |

### Competitors
| Method | Endpoint | Description |
|---|---|---|
| GET/POST | `/api/competitors/` | List / add competitors |
| GET | `/api/competitors/<id>/snapshots/` | Competitor snapshots |
| GET | `/api/competitors/compare/` | Side-by-side comparison |

### Admin
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/admin/dashboard-stats/` | Platform-wide stats |
| GET | `/api/admin/export-data/` | Export all data |
| GET | `/api/admin/audit-logs/` | Full audit trail |

---

## Database Models

| Model | Description |
|---|---|
| `User` | Custom user with profile picture |
| `SocialAccount` | Connected platform accounts (encrypted tokens) |
| `Post` | Scheduled/posted content |
| `PostVersion` | Version history for each post |
| `PostQueue` | Named post queues for batch scheduling |
| `PostAnalytics` | Per-post engagement metrics |
| `DailyAnalyticsSnapshot` | Daily aggregated analytics |
| `AccountGrowthSnapshot` | Follower count over time |
| `PerformanceReport` | Generated PDF reports |
| `Notification` | In-app notifications |
| `AutoReplyRule` | Keyword-triggered auto-replies |
| `Organization` | Team workspace |
| `OrganizationMember` | User-organization relationship with roles |
| `OrganizationInvitation` | Pending email invitations |
| `SocialAccountPermission` | Per-account access control |
| `MediaAsset` | Uploaded media files |
| `ContentTemplate` | Reusable post templates |
| `Comment` | Fetched comments from platforms |
| `SavedReply` | Saved reply templates |
| `CompetitorAccount` | Tracked competitor profiles |
| `CompetitorSnapshot` | Competitor metrics over time |
| `Goal` | User-defined growth goals |
| `CustomMetric` | User-defined tracking metrics |
| `AuditLog` | All user actions logged |

---

## Celery Background Tasks

| Task | Schedule | Description |
|---|---|---|
| `schedule_posts` | Every 1 minute | Publishes due scheduled posts |
| `update_analytics` | Every 6 hours | Fetches fresh analytics from APIs |
| `process_auto_replies` | Every 5 minutes | Checks and fires auto-reply rules |
| `take_growth_snapshots` | Daily at midnight | Saves follower count snapshots |
| `track_competitors` | Daily at 2 AM | Updates competitor metrics |
| `update_goal_progress` | Daily at 1 AM | Recalculates goal completion |
| `process_post_queues` | Every 30 minutes | Processes queued post batches |

---

## ML & AI Engine

Located in `social_manager/ml_engine.py`:

**1. Sentiment Analysis** (`analyze_sentiment`)
Uses TextBlob to return polarity score and label (Positive / Negative / Neutral).

**2. Best Posting Time** (`get_best_posting_time`)
Analyzes `PostAnalytics` records using Pandas. Computes weighted engagement score (likes + 2×comments + 3×shares) grouped by hour to find the peak engagement window.

**3. Hashtag Suggestions** (`suggest_hashtags`)
Extracts hashtags from the user's most successful past posts using Counter frequency analysis.

**4. Content Optimization** (`generate_content_suggestions`)
Rule-based checks for content length, sentiment tone, and presence of a call-to-action.

**5. AI Caption Generator** (`generate_ai_caption`)
Calls Google Gemini 2.0 Flash with a structured prompt to generate 3 viral-ready captions with emojis and relevant hashtags.

---

## OAuth Integration

Located in `social_manager/utils.py` — `OAuthHandler` class:

| Platform | Protocol | Library |
|---|---|---|
| Twitter | OAuth 1.0a | requests-oauthlib |
| Facebook | OAuth 2.0 | requests |
| Instagram | OAuth 2.0 (via Facebook) | requests |
| LinkedIn | OAuth 2.0 (OpenID) | requests |

All access tokens are encrypted at rest using **Fernet symmetric encryption** via `django-cryptography`.

---

## Frontend Pages

| Route | Template | Description |
|---|---|---|
| `/` | `home.html` | Public landing page |
| `/login/` | `login.html` | Login + Register (tabbed) |
| `/dashboard/` | `dashboard.html` | Main KPI dashboard |
| `/analytics/` | `analytics.html` | Engagement analytics |
| `/create-post/` | `create-post.html` | Post composer with AI |
| `/scheduler/` | `scheduler.html` | Visual post calendar |
| `/inbox/` | `inbox.html` | Unified comment inbox |
| `/growth/` | `growth.html` | Follower growth charts |
| `/reports/` | `reports.html` | Performance reports |
| `/team/` | `team.html` | Team management |
| `/competitors/` | `competitors.html` | Competitor tracking |
| `/automation/` | `automation.html` | Auto-reply rules |
| `/oauth/callback/` | `oauth_callback.html` | OAuth redirect handler |
| `/accept-invite/<token>/` | `accept_invite.html` | Team invitation flow |

---

## Screenshots

> Add screenshots of your running application here.

---

*Built with Django, love, and a lot of late nights — The Islamia University of Bahawalpur, 2025–26*