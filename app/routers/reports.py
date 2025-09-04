"""
Report generation routes for IGsnitched
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Dict, Any
from pydantic import BaseModel
from datetime import datetime, timedelta
import json

from app.database import get_db
from app.models import User, TrackedAccount, Activity, Report
from app.routers.auth import get_current_active_user

router = APIRouter()

# Pydantic models
class ReportRequest(BaseModel):
    account_id: int
    report_type: str
    days_back: int = 7

class ReportResponse(BaseModel):
    id: int
    report_type: str
    content: Dict[str, Any]
    created_at: datetime

class BradModeRequest(BaseModel):
    target_username: str
    account_id: int

# Helper functions
def generate_activity_summary(db: Session, account: TrackedAccount, days_back: int = 7):
    """Generate activity summary report"""
    start_date = datetime.utcnow() - timedelta(days=days_back)
    
    # Get activities
    activities = db.query(Activity).filter(
        Activity.account_id == account.id,
        Activity.created_at >= start_date
    ).all()
    
    # Group by activity type
    activity_counts = {}
    recent_activities = []
    
    for activity in activities:
        activity_type = activity.activity_type
        if activity_type not in activity_counts:
            activity_counts[activity_type] = 0
        activity_counts[activity_type] += 1
        
        recent_activities.append({
            'type': activity.activity_type,
            'target': activity.target_username,
            'date': activity.created_at.isoformat()
        })
    
    # Sort recent activities by date
    recent_activities.sort(key=lambda x: x['date'], reverse=True)
    
    return {
        'account_username': account.instagram_username,
        'period_days': days_back,
        'total_activities': len(activities),
        'activity_breakdown': activity_counts,
        'recent_activities': recent_activities[:20]  # Last 20 activities
    }

def generate_brad_mode_report(db: Session, account: TrackedAccount, target_username: str):
    """Generate 'Brad Mode' comprehensive analysis report"""
    
    # Get all activities involving the target user
    target_activities = db.query(Activity).filter(
        Activity.account_id == account.id,
        Activity.target_username == target_username
    ).order_by(desc(Activity.created_at)).all()
    
    # Analyze relationship timeline
    relationship_timeline = []
    current_status = "unknown"
    
    for activity in reversed(target_activities):  # Chronological order
        relationship_timeline.append({
            'date': activity.created_at.isoformat(),
            'action': activity.activity_type,
            'description': f"{account.instagram_username} {activity.activity_type.replace('_', ' ')} {target_username}"
        })
        
        # Determine current relationship status
        if activity.activity_type in ['follow', 'new_follower']:
            current_status = "connected"
        elif activity.activity_type in ['unfollow', 'lost_follower']:
            current_status = "disconnected"
    
    # Calculate relationship metrics
    follow_count = len([a for a in target_activities if a.activity_type == 'follow'])
    unfollow_count = len([a for a in target_activities if a.activity_type == 'unfollow'])
    
    # Generate insights
    insights = []
    
    if follow_count > unfollow_count:
        insights.append(f"{account.instagram_username} has followed {target_username} more times than unfollowed")
    
    if len(target_activities) > 5:
        insights.append(f"High interaction frequency - {len(target_activities)} total interactions")
    
    if unfollow_count > 0:
        insights.append(f"Relationship has had {unfollow_count} disconnection(s)")
    
    return {
        'target_username': target_username,
        'tracker_username': account.instagram_username,
        'current_status': current_status,
        'total_interactions': len(target_activities),
        'follows': follow_count,
        'unfollows': unfollow_count,
        'relationship_timeline': relationship_timeline,
        'insights': insights,
        'brad_mode_score': min(len(target_activities) * 10, 100)  # Max 100
    }

# Routes
@router.post("/generate", response_model=ReportResponse)
def generate_report(
    report_request: ReportRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    # Verify account belongs to current user
    account = db.query(TrackedAccount).filter(
        TrackedAccount.id == report_request.account_id,
        TrackedAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tracked account not found"
        )
    
    # Generate report based on type
    if report_request.report_type == "activity_summary":
        content = generate_activity_summary(db, account, report_request.days_back)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid report type"
        )
    
    # Save report
    report = Report(
        user_id=current_user.id,
        report_type=report_request.report_type,
        content=json.dumps(content)
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    
    # Return report with parsed content
    return ReportResponse(
        id=report.id,
        report_type=report.report_type,
        content=content,
        created_at=report.created_at
    )

@router.post("/brad-mode", response_model=ReportResponse)
def brad_mode_analysis(
    brad_request: BradModeRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    # Verify account belongs to current user
    account = db.query(TrackedAccount).filter(
        TrackedAccount.id == brad_request.account_id,
        TrackedAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tracked account not found"
        )
    
    # Generate Brad Mode report
    content = generate_brad_mode_report(db, account, brad_request.target_username)
    
    # Save report
    report = Report(
        user_id=current_user.id,
        report_type="brad_mode",
        content=json.dumps(content)
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    
    return ReportResponse(
        id=report.id,
        report_type=report.report_type,
        content=content,
        created_at=report.created_at
    )

@router.get("/", response_model=List[ReportResponse])
def get_user_reports(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    limit: int = 20
):
    reports = db.query(Report).filter(
        Report.user_id == current_user.id
    ).order_by(desc(Report.created_at)).limit(limit).all()
    
    # Parse content for each report
    report_responses = []
    for report in reports:
        content = json.loads(report.content) if report.content else {}
        report_responses.append(ReportResponse(
            id=report.id,
            report_type=report.report_type,
            content=content,
            created_at=report.created_at
        ))
    
    return report_responses