"""
Configuration management for Email & Domain Health Monitoring Platform
"""
from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Supabase Configuration
    SUPABASE_URL: str
    SUPABASE_KEY: str
    SUPABASE_SERVICE_ROLE_KEY: str
    
    # SMTP Configuration (for alerts and daily reports)
    SMTP_HOST: str
    SMTP_PORT: int = 587
    SMTP_USERNAME: str
    SMTP_PASSWORD: str
    SMTP_FROM_EMAIL: str
    SMTP_FROM_NAME: str = "Email Health Monitor"
    
    # Scan Configuration
    SCAN_INTERVAL_MINUTES: int = 30
    SCAN_TIMEOUT_SECONDS: int = 300
    MAX_CONCURRENT_IMAP_CONNECTIONS: int = 10
    
    # Circuit Breaker Configuration
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = 5
    CIRCUIT_BREAKER_TIMEOUT_SECONDS: int = 60
    CIRCUIT_BREAKER_HALF_OPEN_ATTEMPTS: int = 3
    
    # Retry Configuration
    MAX_RETRIES: int = 3
    INITIAL_BACKOFF_SECONDS: int = 2
    MAX_BACKOFF_SECONDS: int = 60
    BACKOFF_MULTIPLIER: int = 2
    
    # Health Score Configuration
    HEALTH_SCORE_WINDOW_HOURS: int = 24
    
    # Alert Configuration
    ALERT_RECIPIENTS: str  # Comma-separated email addresses
    DAILY_REPORT_TIME_UTC: str = "21:00"  # 9:00 PM UTC
    
    # Logging
    LOG_LEVEL: str = "INFO"
    
    # Environment
    ENVIRONMENT: str = "production"
    
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    @property
    def alert_recipients_list(self) -> list[str]:
        """Parse comma-separated alert recipients"""
        return [email.strip() for email in self.ALERT_RECIPIENTS.split(',')]


# Global settings instance
settings = Settings()
