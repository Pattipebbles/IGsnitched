# Overview

IGsnitched is a SaaS platform for tracking Instagram account activities, specifically monitoring follower changes, unfollows, and growth analytics. The platform provides users with insights into their Instagram engagement patterns through a web-based dashboard with both free and premium tiers.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Backend Architecture
- **Framework**: FastAPI with async/await support for high-performance API endpoints
- **Database**: PostgreSQL via Supabase with SQLAlchemy ORM for data persistence
- **Authentication**: JWT-based authentication with OAuth2 password flow
- **Background Processing**: APScheduler for periodic Instagram data collection tasks

## Data Model
- **Users**: Core user accounts with premium subscription tracking
- **TrackedAccounts**: Instagram accounts being monitored per user
- **FollowEdge**: Relationship tracking (following/followers) with temporal data
- **Activities**: Event logging for follow/unfollow actions
- **Reports**: Generated analytics and insights storage

## Instagram Integration
- **Instaloader**: Python library for accessing public Instagram data
- **Data Collection**: Scheduled tracking of follower changes and account activities
- **Simulation Mode**: Demo functionality for testing without actual Instagram API calls

## Frontend Architecture  
- **Static Files**: Vanilla JavaScript SPA with FastAPI static file serving
- **Authentication Flow**: Modal-based login/register with JWT token management
- **Dashboard**: Real-time activity tracking and analytics visualization
- **Responsive Design**: Mobile-first CSS with gradient themes

## Payment Processing
- **PayPal Business SDK**: Subscription management for premium features
- **Billing Plans**: Monthly/yearly subscription tiers
- **Webhook Handling**: Automated subscription status updates

## Database Migration
- **Alembic**: Database schema versioning and migration management
- **Auto-generation**: Model-driven migration creation from SQLAlchemy definitions

# External Dependencies

## Core Services
- **Supabase PostgreSQL**: Primary database hosting with connection pooling
- **PayPal Business API**: Payment processing and subscription management

## Python Libraries
- **FastAPI**: Web framework and API routing
- **SQLAlchemy**: Database ORM and query building
- **Instaloader**: Instagram data extraction
- **APScheduler**: Background task scheduling
- **python-jose**: JWT token handling
- **passlib**: Password hashing with bcrypt

## Frontend Assets
- **Font Awesome**: Icon library for UI components
- **Modern CSS**: Gradient backgrounds and glassmorphism effects

## Development Tools
- **Alembic**: Database migration management
- **Uvicorn**: ASGI server for FastAPI deployment
- **python-dotenv**: Environment variable management