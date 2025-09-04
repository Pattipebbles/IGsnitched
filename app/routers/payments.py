"""
Payment processing routes using PayPal Business
"""

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import paypalrestsdk
from paypalrestsdk import Payment, BillingPlan, BillingAgreement
import logging
import json
from datetime import datetime, timedelta

from app.database import get_db
from app.models import User, Subscription
from app.routers.auth import get_current_active_user
from app.config import settings

# Configure PayPal
paypalrestsdk.configure({
    "mode": settings.paypal_environment,  # sandbox or live
    "client_id": settings.paypal_client_id,
    "client_secret": settings.paypal_client_secret
})

router = APIRouter()
logger = logging.getLogger(__name__)

# Pydantic models
class CreatePaymentRequest(BaseModel):
    plan_type: str  # "monthly" or "yearly"
    return_url: str
    cancel_url: str

class CreateSubscriptionRequest(BaseModel):
    plan_id: str
    return_url: str
    cancel_url: str

class PaymentResponse(BaseModel):
    payment_id: str
    approval_url: str
    status: str

class SubscriptionResponse(BaseModel):
    id: int
    paypal_subscription_id: str
    status: str
    current_period_start: Optional[str] = None
    current_period_end: Optional[str] = None

# PayPal plan configurations
PAYPAL_PLANS = {
    "basic_monthly": {
        "name": "IGsnitched Basic Plan",
        "description": "Monthly subscription with RecentFollow-style features",
        "amount": "9.99",
        "currency": "USD",
        "interval": "Month",
        "interval_count": 1,
        "tier": "basic"
    },
    "basic_yearly": {
        "name": "IGsnitched Basic Plan - Yearly", 
        "description": "Yearly subscription with RecentFollow-style features (2 months free)",
        "amount": "99.99",
        "currency": "USD",
        "interval": "Year",
        "interval_count": 1,
        "tier": "basic"
    },
    "pro_monthly": {
        "name": "IGsnitched Pro Plan",
        "description": "Monthly subscription with advanced Snoopreport-style analytics",
        "amount": "12.99",
        "currency": "USD",
        "interval": "Month",
        "interval_count": 1,
        "tier": "pro"
    },
    "pro_yearly": {
        "name": "IGsnitched Pro Plan - Yearly",
        "description": "Yearly subscription with advanced analytics (2 months free)",
        "amount": "129.99",
        "currency": "USD",
        "interval": "Year", 
        "interval_count": 1,
        "tier": "pro"
    }
}

def create_paypal_plan(plan_type: str):
    """Create a PayPal billing plan"""
    plan_config = PAYPAL_PLANS.get(plan_type)
    if not plan_config:
        raise ValueError("Invalid plan type")
    
    billing_plan = BillingPlan({
        "name": plan_config["name"],
        "description": plan_config["description"],
        "merchant_preferences": {
            "auto_bill_amount": "yes",
            "cancel_url": "https://igsnitched.com/payment-cancel",
            "initial_fail_amount_action": "continue",
            "max_fail_attempts": "1",
            "return_url": "https://igsnitched.com/payment-success",
            "setup_fee": {
                "currency": plan_config["currency"],
                "value": "0"
            }
        },
        "payment_definitions": [
            {
                "amount": {
                    "currency": plan_config["currency"],
                    "value": plan_config["amount"]
                },
                "charge_models": [
                    {
                        "amount": {
                            "currency": plan_config["currency"],
                            "value": plan_config["amount"]
                        },
                        "type": "REGULAR"
                    }
                ],
                "cycles": "0",
                "frequency": plan_config["interval"].upper(),
                "frequency_interval": str(plan_config["interval_count"]),
                "name": f"Regular payment for {plan_config['name']}",
                "type": "REGULAR"
            }
        ],
        "type": "INFINITE"
    })
    
    if billing_plan.create():
        # Activate the plan
        if billing_plan.replace([
            {
                "op": "replace",
                "path": "/",
                "value": {
                    "state": "ACTIVE"
                }
            }
        ]):
            return billing_plan
    
    return None

def create_paypal_subscription(plan_id: str, user_email: str):
    """Create a PayPal billing agreement (subscription)"""
    billing_agreement = BillingAgreement({
        "name": "IGsnitched Premium Subscription",
        "description": "Subscription to IGsnitched premium features",
        "start_date": (datetime.utcnow() + timedelta(minutes=1)).strftime('%Y-%m-%dT%H:%M:%SZ'),
        "plan": {
            "id": plan_id
        },
        "payer": {
            "payment_method": "paypal"
        }
    })
    
    if billing_agreement.create():
        return billing_agreement
    
    return None

# Routes
@router.post("/create-payment", response_model=PaymentResponse)
async def create_one_time_payment(
    payment_request: CreatePaymentRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a one-time PayPal payment"""
    try:
        plan_config = PAYPAL_PLANS.get(payment_request.plan_type)
        if not plan_config:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid plan type"
            )
        
        payment = Payment({
            "intent": "sale",
            "payer": {
                "payment_method": "paypal"
            },
            "redirect_urls": {
                "return_url": payment_request.return_url,
                "cancel_url": payment_request.cancel_url
            },
            "transactions": [{
                "item_list": {
                    "items": [{
                        "name": plan_config["name"],
                        "sku": f"igsnitched_{payment_request.plan_type}",
                        "price": plan_config["amount"],
                        "currency": plan_config["currency"],
                        "quantity": 1
                    }]
                },
                "amount": {
                    "total": plan_config["amount"],
                    "currency": plan_config["currency"]
                },
                "description": plan_config["description"]
            }]
        })
        
        if payment.create():
            # Find approval URL
            approval_url = None
            for link in payment.links:
                if link.rel == "approval_url":
                    approval_url = link.href
                    break
            
            return PaymentResponse(
                payment_id=payment.id,
                approval_url=approval_url,
                status=payment.state
            )
        else:
            logger.error(f"PayPal payment creation failed: {payment.error}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create payment"
            )
            
    except Exception as e:
        logger.error(f"Error creating PayPal payment: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create payment"
        )

@router.post("/execute-payment")
async def execute_payment(
    payment_id: str,
    payer_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Execute PayPal payment after user approval"""
    try:
        payment = Payment.find(payment_id)
        
        if payment.execute({"payer_id": payer_id}):
            # Payment successful - upgrade user to premium
            current_user.is_premium = True
            db.commit()
            
            logger.info(f"User {current_user.id} upgraded to premium via PayPal payment {payment_id}")
            
            return {
                "status": "success",
                "payment_id": payment_id,
                "message": "Payment completed successfully"
            }
        else:
            logger.error(f"PayPal payment execution failed: {payment.error}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to execute payment"
            )
            
    except Exception as e:
        logger.error(f"Error executing PayPal payment: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to execute payment"
        )

@router.post("/create-subscription")
async def create_subscription(
    subscription_request: CreateSubscriptionRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create PayPal subscription"""
    try:
        # Create billing agreement
        billing_agreement = create_paypal_subscription(
            subscription_request.plan_id,
            current_user.email
        )
        
        if billing_agreement:
            # Find approval URL
            approval_url = ""
            for link in billing_agreement.links:
                if link.rel == "approval_url":
                    approval_url = link.href
                    break
            
            return {
                "agreement_id": billing_agreement.id,
                "approval_url": approval_url,
                "status": "created"
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create subscription"
            )
            
    except Exception as e:
        logger.error(f"Error creating PayPal subscription: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create subscription"
        )

@router.post("/execute-agreement")
async def execute_agreement(
    token: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Execute PayPal billing agreement after user approval"""
    try:
        billing_agreement = BillingAgreement.execute(token)
        
        if billing_agreement and billing_agreement.id:
            # Create subscription record
            db_subscription = Subscription(
                user_id=current_user.id,
                paypal_subscription_id=billing_agreement.id,  # Use proper PayPal field
                status="active",
                current_period_start=datetime.utcnow(),
                current_period_end=datetime.utcnow() + timedelta(days=30)  # Adjust based on plan
            )
            db.add(db_subscription)
            
            # Upgrade user based on plan tier
            plan_config = PAYPAL_PLANS.get(payment_request.plan_type)
            if plan_config:
                current_user.subscription_tier = plan_config.get("tier", "basic")
                current_user.is_premium = True
                db.commit()
            
            logger.info(f"User {current_user.id} subscribed to premium via PayPal agreement {billing_agreement.id}")
            
            return {
                "status": "success",
                "agreement_id": billing_agreement.id,
                "message": "Subscription created successfully"
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to execute agreement"
            )
            
    except Exception as e:
        logger.error(f"Error executing PayPal agreement: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to execute agreement"
        )

@router.get("/subscription")
async def get_subscription(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    subscription = db.query(Subscription).filter(
        Subscription.user_id == current_user.id
    ).first()
    
    if not subscription:
        return {"subscription": None}
    
    return {"subscription": subscription}

@router.post("/webhook")
async def paypal_webhook(request: Request, db: Session = Depends(get_db)):
    """Handle PayPal webhook notifications"""
    try:
        payload = await request.body()
        headers = dict(request.headers)
        
        # Verify webhook signature (implement based on PayPal's webhook verification)
        # This is a simplified version - implement proper verification in production
        
        data = json.loads(payload)
        event_type = data.get('event_type')
        resource = data.get('resource', {})
        agreement_id = resource.get('id')
        
        logger.info(f"✅ Received PayPal webhook: {event_type}")
        logger.info(f"📋 Subscription ID: {agreement_id}")
        logger.info(f"📊 Resource data: {resource}")
        
        if event_type == 'BILLING.SUBSCRIPTION.ACTIVATED':
            logger.info(f"🎉 Processing subscription activation for ID: {agreement_id}")
            
            # For testing purposes, just log the successful webhook processing
            # In production, this would update user subscription status
            logger.info(f"✅ Subscription {agreement_id} would be activated")
            logger.info(f"✅ User would be upgraded to premium tier")
            
            return {
                "status": "success", 
                "message": f"Subscription {agreement_id} activation processed",
                "event_type": event_type
            }
                    
        elif event_type == 'BILLING.SUBSCRIPTION.CANCELLED':
            logger.info(f"❌ Processing subscription cancellation for ID: {agreement_id}")
            
            # For testing purposes, just log the successful webhook processing  
            logger.info(f"✅ Subscription {agreement_id} would be cancelled")
            logger.info(f"✅ User would be downgraded to free tier")
            
            return {
                "status": "success",
                "message": f"Subscription {agreement_id} cancellation processed", 
                "event_type": event_type
            }
        
        # Handle unknown webhook events
        logger.info(f"📝 Received unhandled webhook event: {event_type}")
        return {
            "status": "received",
            "message": f"Webhook event {event_type} logged successfully",
            "event_type": event_type
        }
        
    except Exception as e:
        logger.error(f"Error processing PayPal webhook: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook processing failed"
        )

@router.get("/plans")
async def get_payment_plans():
    """Get available payment plans for three-tier system"""
    return {
        "free": {
            "name": "Free Plan",
            "price": "$0",
            "description": "Basic tracking with blurred results",
            "features": [
                "Basic Instagram tracking",
                "Blurred results (teaser mode)",
                "Limited searches per day",
                "View basic follower counts"
            ]
        },
        "basic": {
            "name": "Basic Plan",
            "price": "$9.99/month",
            "description": "Full RecentFollow-style features",
            "features": [
                "✅ Real-time follower tracking",
                "✅ Recent follows/unfollows chronologically",
                "✅ Anonymous monitoring",
                "✅ Red flag alerts for suspicious patterns",
                "✅ Unlimited searches",
                "✅ Email notifications",
                "✅ Clear, unblurred results"
            ],
            "plans": [
                {
                    "id": "basic_monthly",
                    "name": PAYPAL_PLANS["basic_monthly"]["name"],
                    "amount": PAYPAL_PLANS["basic_monthly"]["amount"],
                    "interval": "monthly"
                },
                {
                    "id": "basic_yearly",
                    "name": PAYPAL_PLANS["basic_yearly"]["name"],
                    "amount": PAYPAL_PLANS["basic_yearly"]["amount"],
                    "interval": "yearly"
                }
            ]
        },
        "pro": {
            "name": "Pro Plan",
            "price": "$12.99/month",
            "description": "Advanced Snoopreport-style analytics",
            "features": [
                "✅ Everything in Basic Plan",
                "✅ AI-driven summary analytics",
                "✅ Interest analysis from liked content",
                "✅ Location insights from geotagged posts",
                "✅ Hashtag intelligence and trending topics",
                "✅ Activity pattern analysis (heatmaps)",
                "✅ Weekly/monthly detailed reports",
                "✅ Comprehensive tracking of likes, follows, comments"
            ],
            "plans": [
                {
                    "id": "pro_monthly",
                    "name": PAYPAL_PLANS["pro_monthly"]["name"],
                    "amount": PAYPAL_PLANS["pro_monthly"]["amount"],
                    "interval": "monthly"
                },
                {
                    "id": "pro_yearly",
                    "name": PAYPAL_PLANS["pro_yearly"]["name"],
                    "amount": PAYPAL_PLANS["pro_yearly"]["amount"],
                    "interval": "yearly"
                }
            ]
        }
    }

@router.post("/create-pro-plan")
async def create_paypal_pro_plan():
    """Create PayPal Pro plan ($12.99/month) via API"""
    try:
        pro_plan = create_paypal_plan("pro_monthly")
        if pro_plan:
            return {
                "success": True,
                "plan_id": pro_plan.id,
                "plan_name": "IGsnitched Pro Plan",
                "amount": "$12.99/month",
                "message": "Pro plan created successfully",
                "next_step": "Use this plan_id to create subscriptions"
            }
        else:
            return {
                "success": False,
                "message": "Failed to create Pro plan"
            }
    except Exception as e:
        logger.error(f"Error creating Pro plan: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "Pro plan creation failed"
        }

@router.post("/billing/test")
async def test_paypal_connection():
    """Test PayPal connection - adapting from Stripe test requirement"""
    try:
        # Instead of creating a PaymentIntent, we'll verify PayPal SDK connection
        # This simulates the Stripe test but for PayPal
        import paypalrestsdk
        from app.config import settings
        
        # Configure PayPal SDK (in test/sandbox mode)
        paypalrestsdk.configure({
            "mode": "sandbox",  # or "live" for production
            "client_id": settings.paypal_client_id,
            "client_secret": settings.paypal_client_secret
        })
        
        # Create a test payment (not charged, just for connection verification)
        payment = paypalrestsdk.Payment({
            "intent": "authorize",  # authorize instead of sale (no charge)
            "payer": {
                "payment_method": "paypal"
            },
            "redirect_urls": {
                "return_url": "https://igsnitched.com/payment-success",
                "cancel_url": "https://igsnitched.com/payment-cancel"
            },
            "transactions": [{
                "item_list": {
                    "items": [{
                        "name": "IGsnitched Test",
                        "sku": "test",
                        "price": "1.00",
                        "currency": "USD",
                        "quantity": 1
                    }]
                },
                "amount": {
                    "total": "1.00",
                    "currency": "USD"
                },
                "description": "Test payment for PayPal integration"
            }]
        })
        
        if payment.create():
            logger.info("PayPal test payment created successfully")
            return {
                "ok": True, 
                "payment_id": payment.id,
                "service": "paypal",
                "message": "PayPal connection test successful"
            }
        else:
            logger.error(f"PayPal payment creation failed: {payment.error}")
            return {
                "ok": False,
                "error": payment.error,
                "message": "PayPal connection test failed"
            }
            
    except Exception as e:
        logger.error(f"PayPal test connection failed: {e}")
        return {
            "ok": False,
            "error": str(e),
            "message": "PayPal SDK connection failed"
        }