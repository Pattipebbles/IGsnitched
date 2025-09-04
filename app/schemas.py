"""
Pydantic schemas for API request/response validation
"""

from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import List, Optional

# User schemas
class UserBase(BaseModel):
    username: str
    email: EmailStr

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: int
    is_active: bool
    is_premium: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

# Authentication schemas
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

# Tracking schemas
class TrackedAccountCreate(BaseModel):
    instagram_username: str

class TrackedAccountResponse(BaseModel):
    id: int
    instagram_username: str
    is_active: bool
    last_checked: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

class ActivityResponse(BaseModel):
    id: int
    activity_type: str
    target_username: str
    created_at: datetime
    
    class Config:
        from_attributes = True

# Payment schemas
class PaymentPlan(BaseModel):
    id: str
    name: str
    description: str
    amount: str
    currency: str
    interval: str

class CreateSubscriptionRequest(BaseModel):
    plan_id: str
    return_url: str
    cancel_url: str

# Report schemas
class ActivitySummary(BaseModel):
    total_activities: int
    follows: int
    unfollows: int
    new_followers: int
    lost_followers: int
    date_range: str