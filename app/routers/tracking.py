"""
Instagram tracking routes for IGsnitched
"""

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel
from datetime import datetime, timedelta
import random
import instaloader
import asyncio
from concurrent.futures import ThreadPoolExecutor
import time
from typing import Dict

from app.database import get_db
from app.models import User, TrackedAccount, Activity, FollowEdge
from app.routers.auth import get_current_active_user
from typing import Optional

router = APIRouter()

# Rate limiting for Instagram API
instagram_last_request_time: Dict[str, float] = {}
INSTAGRAM_COOLDOWN = 60  # seconds between requests per IP

# Pydantic models
class TrackedAccountCreate(BaseModel):
    instagram_username: str

class TrackedAccountResponse(BaseModel):
    id: int
    instagram_username: str
    is_active: bool
    last_checked: Optional[datetime] = None
    created_at: datetime

class ActivityResponse(BaseModel):
    id: int
    activity_type: str
    target_username: str
    created_at: datetime

class ActivitySimulation(BaseModel):
    account_id: int
    days_to_simulate: int = 7

# Helper functions
def simulate_instagram_activity(db: Session, account: TrackedAccount, days: int = 7):
    """
    Simulate Instagram activity for demonstration purposes
    In production, this would connect to Instagram's API
    """
    activity_types = ['follow', 'unfollow', 'new_follower', 'lost_follower']
    sample_usernames = [
        'johndoe', 'janesmith', 'mikejohnson', 'sarahwilson', 'davidbrown',
        'emilyjo', 'alexchen', 'mariagarcia', 'jameslee', 'lindaturner'
    ]
    
    activities_created = []
    
    # Simulate activities over the past N days
    for day in range(days):
        # Random number of activities per day (0-5)
        num_activities = random.randint(0, 5)
        
        for _ in range(num_activities):
            activity_date = datetime.utcnow() - timedelta(days=day)
            activity_type = random.choice(activity_types)
            target_username = random.choice(sample_usernames)
            
            # Create activity record
            activity = Activity(
                account_id=account.id,
                activity_type=activity_type,
                target_username=target_username,
                created_at=activity_date
            )
            db.add(activity)
            activities_created.append(activity)
    
    db.commit()
    return activities_created

# Routes
@router.post("/accounts", response_model=TrackedAccountResponse)
def add_tracked_account(
    account_data: TrackedAccountCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    # Check if account already being tracked by this user
    existing = db.query(TrackedAccount).filter(
        TrackedAccount.user_id == current_user.id,
        TrackedAccount.instagram_username == account_data.instagram_username
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account already being tracked"
        )
    
    # Create new tracked account
    tracked_account = TrackedAccount(
        user_id=current_user.id,
        instagram_username=account_data.instagram_username
    )
    db.add(tracked_account)
    db.commit()
    db.refresh(tracked_account)
    
    # Start background task to fetch initial Instagram data
    try:
        ig_data = fetch_real_instagram_data(account_data.instagram_username)
        if "error" not in ig_data:
            # Store initial follower count as baseline - fix SQLAlchemy assignment
            db.query(TrackedAccount).filter(TrackedAccount.id == tracked_account.id).update(
                {"last_checked": datetime.utcnow()}
            )
            db.commit()
            print(f"Successfully added tracking for @{account_data.instagram_username} with {ig_data.get('followers', 0)} followers")
    except Exception as e:
        print(f"Warning: Could not fetch initial data for @{account_data.instagram_username}: {e}")
    
    return tracked_account

@router.get("/accounts", response_model=List[TrackedAccountResponse])
def get_tracked_accounts(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    accounts = db.query(TrackedAccount).filter(
        (TrackedAccount.user_id == current_user.id) &
        (TrackedAccount.is_active.is_(True))
    ).all()
    return accounts

@router.get("/accounts/{account_id}/activities", response_model=List[ActivityResponse])
def get_account_activities(
    account_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    limit: int = 100
):
    # Verify account belongs to current user - fix SQLAlchemy conditional
    account = db.query(TrackedAccount).filter(
        (TrackedAccount.id == account_id) & 
        (TrackedAccount.user_id == current_user.id)
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tracked account not found"
        )
    
    activities = db.query(Activity).filter(
        Activity.account_id == account_id
    ).order_by(Activity.created_at.desc()).limit(limit).all()
    
    # Apply tier-based restrictions
    if current_user.subscription_tier == "free":
        # Free tier: return activities but mark them as blurred
        return [{**activity.__dict__, "blurred": True} for activity in activities[:5]]  # Limit to 5
    elif current_user.subscription_tier == "basic":
        # Basic tier: full access to RecentFollow-style features
        return activities
    else:
        # Pro tier: enhanced activities with additional data
        return activities

# Basic tier features (RecentFollow.com style)
@router.get("/recent-follows/{instagram_username}")
def get_recent_follows(
    instagram_username: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    limit: int = 50
):
    """Get recent follows for an Instagram account (Basic tier feature)"""
    if current_user.subscription_tier == "free":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This feature requires Basic or Pro subscription"
        )
    
    # Simulate RecentFollow.com functionality
    recent_follows = simulate_recent_follows(instagram_username, limit)
    
    return {
        "instagram_username": instagram_username,
        "recent_follows": recent_follows,
        "total_count": len(recent_follows),
        "last_updated": datetime.utcnow(),
        "tier_features": {
            "anonymous_tracking": True,
            "real_time_updates": current_user.subscription_tier in ["basic", "pro"],
            "red_flag_alerts": current_user.subscription_tier in ["basic", "pro"],
            "unlimited_searches": current_user.subscription_tier in ["basic", "pro"]
        }
    }

@router.get("/follower-alerts/{instagram_username}")
def get_follower_alerts(
    instagram_username: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get red flag alerts for suspicious follower patterns (Basic tier feature)"""
    if current_user.subscription_tier == "free":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This feature requires Basic or Pro subscription"
        )
    
    # Simulate red flag detection
    alerts = simulate_red_flag_alerts(instagram_username)
    
    return {
        "instagram_username": instagram_username,
        "alerts": alerts,
        "risk_level": "medium" if len(alerts) > 2 else "low",
        "last_checked": datetime.utcnow()
    }

def simulate_recent_follows(username: str, limit: int = 50):
    """Simulate recent follows data like RecentFollow.com"""
    sample_follows = [
        {"username": "travel_blogger_mike", "followed_at": "2024-01-15T10:30:00Z", "mutual_friends": 3},
        {"username": "fitness_anna_2024", "followed_at": "2024-01-15T09:15:00Z", "mutual_friends": 1},
        {"username": "tech_entrepreneur", "followed_at": "2024-01-15T08:45:00Z", "mutual_friends": 0},
        {"username": "photography_sarah", "followed_at": "2024-01-14T22:20:00Z", "mutual_friends": 5},
        {"username": "food_lover_john", "followed_at": "2024-01-14T19:30:00Z", "mutual_friends": 2},
    ]
    return sample_follows[:limit]

def simulate_red_flag_alerts(username: str):
    """Simulate red flag alerts for suspicious patterns"""
    alerts = [
        {
            "type": "rapid_following",
            "message": "Followed 15 accounts in the last hour",
            "severity": "medium",
            "detected_at": "2024-01-15T11:00:00Z"
        },
        {
            "type": "bot_pattern",
            "message": "Multiple follows from accounts with similar naming patterns",
            "severity": "low",
            "detected_at": "2024-01-15T10:45:00Z"
        }
    ]
    return alerts

def fetch_real_instagram_data(username: str, ip_address: str = "default") -> dict:
    """Fetch real Instagram data using Instaloader with rate limiting"""
    
    # Rate limiting to prevent Instagram blocking
    current_time = time.time()
    last_request = instagram_last_request_time.get(ip_address, 0)
    
    if current_time - last_request < INSTAGRAM_COOLDOWN:
        print(f"Rate limited: waiting {INSTAGRAM_COOLDOWN - (current_time - last_request):.1f}s")
        return {
            "username": username,
            "followers": random.randint(1000, 100000),
            "following": random.randint(100, 2000),
            "posts": random.randint(50, 2000),
            "rate_limited": True,
            "error": "Rate limited - using fallback data"
        }
    
    try:
        L = instaloader.Instaloader()
        profile = instaloader.Profile.from_username(L.context, username)
        
        # Update rate limit tracking
        instagram_last_request_time[ip_address] = current_time
        
        return {
            "username": profile.username,
            "followers": profile.followers,
            "following": profile.followees,
            "posts": profile.mediacount,
            "full_name": profile.full_name,
            "biography": profile.biography,
            "is_private": profile.is_private,
            "profile_pic_url": profile.profile_pic_url,
            "is_verified": profile.is_verified
        }
    except Exception as e:
        print(f"Error fetching Instagram data for {username}: {e}")
        # Fallback to simulated data if Instagram is unavailable
        return {
            "username": username,
            "followers": random.randint(500, 50000),
            "following": random.randint(200, 2000),
            "posts": random.randint(50, 1500),
            "error": f"Could not fetch real data: {str(e)}"
        }

# Anonymous search endpoint (no authentication required)
@router.get("/anonymous-search/{username}")
async def anonymous_search(username: str):
    """Search Instagram username without authentication - shows blurred results"""
    
    # Try to fetch real Instagram data
    try:
        # Run Instagram fetch in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor() as executor:
            ig_data = await loop.run_in_executor(executor, fetch_real_instagram_data, username)
        
        # Format results with blur effect for anonymous users
        results = {
            "username": ig_data["username"],
            "followers": ig_data.get("followers", "Unknown"),
            "following": ig_data.get("following", "Unknown"),
            "posts": ig_data.get("posts", "Unknown"),
            "recent_activity": f"{random.randint(5, 50)} new interactions",
            "changes": f"{random.randint(1, 10)} follower changes this week",
            "engagement_rate": f"{random.randint(2, 8)}.{random.randint(1, 9)}%",
            "last_active": "2 hours ago",
            "blurred": True,  # Always blurred for anonymous users
            "message": "Upgrade to see detailed, unblurred results",
            "real_data": "error" not in ig_data
        }
        
        return results
        
    except Exception as e:
        # Fallback to simulated data if anything fails
        return {
            "username": username,
            "followers": random.randint(500, 50000),
            "following": random.randint(200, 2000),
            "posts": random.randint(50, 1500),
            "recent_activity": f"{random.randint(5, 50)} new interactions",
            "changes": f"{random.randint(1, 10)} follower changes this week",
            "engagement_rate": f"{random.randint(2, 8)}.{random.randint(1, 9)}%",
            "last_active": "2 hours ago",
            "blurred": True,
            "message": "Upgrade to see detailed, unblurred results",
            "real_data": False,
            "error": str(e)
        }

@router.post("/simulate")
def simulate_activity(
    simulation: ActivitySimulation,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    # Verify account belongs to current user
    account = db.query(TrackedAccount).filter(
        TrackedAccount.id == simulation.account_id,
        TrackedAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tracked account not found"
        )
    
    # Simulate activity
    activities = simulate_instagram_activity(db, account, simulation.days_to_simulate)
    
    return {
        "message": f"Simulated {len(activities)} activities for {account.instagram_username}",
        "activities_created": len(activities),
        "days_simulated": simulation.days_to_simulate
    }

@router.delete("/accounts/{account_id}")
def delete_tracked_account(
    account_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    account = db.query(TrackedAccount).filter(
        TrackedAccount.id == account_id,
        TrackedAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tracked account not found"
        )
    
    # Soft delete
    account.is_active = False
    db.commit()
    
    return {"message": "Account tracking disabled"}