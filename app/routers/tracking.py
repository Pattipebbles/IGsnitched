"""
Instagram tracking routes for IGsnitched
"""

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel
from datetime import datetime, timedelta
import random

from app.database import get_db
from app.models import User, TrackedAccount, Activity, FollowEdge
from app.routers.auth import get_current_active_user

router = APIRouter()

# Pydantic models
class TrackedAccountCreate(BaseModel):
    instagram_username: str

class TrackedAccountResponse(BaseModel):
    id: int
    instagram_username: str
    is_active: bool
    last_checked: datetime = None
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
    
    return tracked_account

@router.get("/accounts", response_model=List[TrackedAccountResponse])
def get_tracked_accounts(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    accounts = db.query(TrackedAccount).filter(
        TrackedAccount.user_id == current_user.id,
        TrackedAccount.is_active == True
    ).all()
    return accounts

@router.get("/accounts/{account_id}/activities", response_model=List[ActivityResponse])
def get_account_activities(
    account_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    limit: int = 100
):
    # Verify account belongs to current user
    account = db.query(TrackedAccount).filter(
        TrackedAccount.id == account_id,
        TrackedAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tracked account not found"
        )
    
    activities = db.query(Activity).filter(
        Activity.account_id == account_id
    ).order_by(Activity.created_at.desc()).limit(limit).all()
    
    return activities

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