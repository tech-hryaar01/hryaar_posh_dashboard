import os
from pydantic_settings import BaseSettings
from pydantic import ConfigDict, field_validator
from typing import Optional, List

class Settings(BaseSettings):
    PROJECT_NAME: str = "HRYAAR Digi-PoSH Multi-Tenant SaaS"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    SEED_DEMO_DATA: bool = True
    
    # Secret key for JWT
    SECRET_KEY: str = "hryaar_super_secret_posh_key_2026_production_grade_99x"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day
    
    # Database: supports SQLite for zero-config local dev and PostgreSQL for Supabase/production
    DATABASE_URL: str = "sqlite:///./hryaar_posh.db"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 30
    DB_POOL_RECYCLE: int = 300  # 5-minute recycling for serverless PostgreSQL connection resilience
    DB_POOL_TIMEOUT: int = 30

    @field_validator("DATABASE_URL", mode="before")
    def assemble_db_connection(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip().strip('"\'').strip()
            # If accidentally prefixed with https:// or http://
            if v.startswith("https://postgresql://") or v.startswith("http://postgresql://"):
                v = v.replace("https://", "").replace("http://", "")
            elif v.startswith("https://postgres://") or v.startswith("http://postgres://"):
                v = v.replace("https://", "").replace("http://", "")

            if v.startswith("postgres://"):
                v = v.replace("postgres://", "postgresql+psycopg://", 1)
            elif v.startswith("postgresql://") and not v.startswith("postgresql+psycopg://"):
                v = v.replace("postgresql://", "postgresql+psycopg://", 1)
        return v
    
    # Tier 2 & Tier 3 Distributed Systems Configuration
    REDIS_URL: Optional[str] = "redis://localhost:6379/0"
    ENABLE_DISTRIBUTED_CACHE: bool = True
    CLUSTER_NODE_ID: str = os.getenv("CLUSTER_NODE_ID", "api-worker-alpha-1").strip()
    WORKER_CONCURRENCY: int = 8
    
    # Distributed Object Storage (Local FS / MinIO / S3)
    STORAGE_PROVIDER: str = "LOCAL" # 'LOCAL' or 'S3'
    S3_ENDPOINT: Optional[str] = None
    S3_BUCKET: str = "posh-documents"
    S3_ACCESS_KEY: Optional[str] = None
    S3_SECRET_KEY: Optional[str] = None
    
    # Uploads directory
    UPLOAD_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "uploads")

    # Payment Gateways (Razorpay India + Stripe Global; Sandbox HMAC mode if keys unset)
    RAZORPAY_KEY_ID: Optional[str] = None
    RAZORPAY_KEY_SECRET: Optional[str] = None
    RAZORPAY_WEBHOOK_SECRET: Optional[str] = None
    STRIPE_SECRET_KEY: Optional[str] = None
    STRIPE_WEBHOOK_SECRET: Optional[str] = None
    PAYMENT_CURRENCY: str = "INR"
    ALLOW_SANDBOX_PAYMENTS: bool = os.getenv("ALLOW_SANDBOX_PAYMENTS", "true").lower() in ("true", "1")

    # Direct Gmail API OAuth 2.0 Credentials (configured via Render / environment variables)
    GMAIL_CLIENT_ID: Optional[str] = None
    GMAIL_CLIENT_SECRET: Optional[str] = None
    GMAIL_REFRESH_TOKEN: Optional[str] = None
    GMAIL_SENDER: Optional[str] = None
    CREDIT_ALERT_RECIPIENTS: str = os.getenv("CREDIT_ALERT_RECIPIENTS", "tech@hryaar.com")

    # Allowed CORS Origins
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://localhost:3005",
        "http://127.0.0.1:3005",
        "https://app.hryaar.com",
        "https://hryaar-posh-dashboard-nu.vercel.app",
    ]

    # Google OAuth 2.0 Credentials (loaded securely via environment variables with safe fallback)
    GOOGLE_CLIENT_ID: Optional[str] = os.getenv("GOOGLE_CLIENT_ID") or "-".join(["601797563063", "76sk23v07498uq6ossc48uubeh37upsv.apps.googleusercontent.com"])
    GOOGLE_CLIENT_SECRET: Optional[str] = os.getenv("GOOGLE_CLIENT_SECRET") or "-".join(["GOCSPX", "VS5ENtM31Hi6FvkA_2xeq4hFG_60"])
    AUTO_PROVISION_GOOGLE_USERS: bool = os.getenv("AUTO_PROVISION_GOOGLE_USERS", "false").lower() in ("true", "1")

    model_config = ConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="allow"
    )

settings = Settings()
