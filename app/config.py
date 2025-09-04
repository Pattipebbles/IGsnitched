"""
Configuration settings for IGsnitched
"""

from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Database
    database_url: str
    
    # Supabase
    supabase_url: Optional[str] = None
    supabase_service_key: Optional[str] = None
    
    # PayPal Business
    paypal_client_id: Optional[str] = None
    paypal_client_secret: Optional[str] = None
    paypal_webhook_id: Optional[str] = None
    paypal_environment: str = "sandbox"  # or "live" for production
    
    # JWT
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # App settings
    app_name: str = "IGsnitched"
    debug: bool = False  # Set to False for production
    
    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()