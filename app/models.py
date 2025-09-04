"""
SQLAlchemy models for IGsnitched
"""

from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, ForeignKey, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    subscription_tier = Column(String, default="free")  # free, basic, pro
    is_premium = Column(Boolean, default=False)  # Keep for backward compatibility
    stripe_customer_id = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    tracked_accounts = relationship("TrackedAccount", back_populates="user")
    reports = relationship("Report", back_populates="user")

class TrackedAccount(Base):
    __tablename__ = "tracked_accounts"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    instagram_username = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    last_checked = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    user = relationship("User", back_populates="tracked_accounts")
    follow_edges = relationship("FollowEdge", back_populates="account")
    activities = relationship("Activity", back_populates="account")

class FollowEdge(Base):
    __tablename__ = "follow_edges"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("tracked_accounts.id"), nullable=False)
    target_username = Column(String, nullable=False)
    edge_type = Column(String, nullable=False)  # 'following' or 'follower'
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    __table_args__ = (
        CheckConstraint("edge_type IN ('following', 'follower')", name='edge_type_check'),
    )
    
    # Relationships
    account = relationship("TrackedAccount", back_populates="follow_edges")

class Activity(Base):
    __tablename__ = "activities"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("tracked_accounts.id"), nullable=False)
    activity_type = Column(String, nullable=False)  # 'follow', 'unfollow', 'new_follower', 'lost_follower'
    target_username = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    account = relationship("TrackedAccount", back_populates="activities")

class Report(Base):
    __tablename__ = "reports"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    report_type = Column(String, nullable=False)  # 'activity_summary', 'brad_mode', etc.
    content = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    user = relationship("User", back_populates="reports")

class Subscription(Base):
    __tablename__ = "subscriptions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    stripe_subscription_id = Column(String, unique=True, nullable=True)
    paypal_subscription_id = Column(String, unique=True, nullable=True)
    subscription_tier = Column(String, default="free")  # free, basic, pro
    status = Column(String, nullable=False)  # active, canceled, past_due, expired
    current_period_start = Column(DateTime(timezone=True), nullable=True)
    current_period_end = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User")

# New models for Pro tier analytics
class UserInterest(Base):
    __tablename__ = "user_interests"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("tracked_accounts.id"), nullable=False)
    interest_category = Column(String, nullable=False)  # fashion, sports, tech, etc.
    confidence_score = Column(Integer, default=0)  # 0-100
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    account = relationship("TrackedAccount")

class HashtagAnalysis(Base):
    __tablename__ = "hashtag_analysis"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("tracked_accounts.id"), nullable=False)
    hashtag = Column(String, nullable=False)
    frequency = Column(Integer, default=1)
    last_seen = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    account = relationship("TrackedAccount")

class ActivityPattern(Base):
    __tablename__ = "activity_patterns"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("tracked_accounts.id"), nullable=False)
    hour_of_day = Column(Integer, nullable=False)  # 0-23
    day_of_week = Column(Integer, nullable=False)  # 0-6 (Monday=0)
    activity_count = Column(Integer, default=1)
    last_updated = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    account = relationship("TrackedAccount")