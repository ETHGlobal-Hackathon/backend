"""
Configuration management using Pydantic settings
"""

from pydantic_settings import BaseSettings
from typing import List
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings"""
    
    # App settings
    APP_NAME: str = "AI Remittance Platform"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"
    
    # API settings
    API_V1_PREFIX: str = "/api/v1"
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173", "*"]
    
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./remittance.db"
    # For production: "postgresql+asyncpg://user:pass@host/db"
    
    # AI/LLM settings
    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    LLM_PROVIDER: str = "anthropic"  # anthropic, openai, groq
    LLM_MODEL: str = "claude-3-5-sonnet-20241022"
    LLM_TEMPERATURE: float = 0.0
    
    # Blockchain settings
    ETHEREUM_RPC_URL: str = "https://eth.llamarpc.com"
    ARBITRUM_RPC_URL: str = "https://arb1.arbitrum.io/rpc"
    BASE_RPC_URL: str = "https://mainnet.base.org"
    POLYGON_RPC_URL: str = "https://polygon-rpc.com"
    OPTIMISM_RPC_URL: str = "https://mainnet.optimism.io"
    
    # Contract addresses (update per network)
    FACTORY_ADDRESS_ETHEREUM: str = ""
    FACTORY_ADDRESS_ARBITRUM: str = ""
    FACTORY_ADDRESS_BASE: str = ""
    FACTORY_ADDRESS_POLYGON: str = ""
    
    USDC_ADDRESS_ETHEREUM: str = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
    USDC_ADDRESS_ARBITRUM: str = "0xaf88d065e77c8cC2239327C5EDb3A432268e5831"
    USDC_ADDRESS_BASE: str = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
    USDC_ADDRESS_POLYGON: str = "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359"
    
    # LI.FI settings
    LIFI_API_URL: str = "https://li.fi/v1"
    LIFI_DIAMOND_ADDRESS: str = "0x1231DEB6f5749EF6cE6943a275A1D3E7486F4EaE"
    
    # ENS settings
    ENS_REGISTRY_ADDRESS: str = "0x00000000000C2E074eC69A0dFb2997BA6C7d2e1e"
    
    # Executor wallet (for triggering payments)
    EXECUTOR_PRIVATE_KEY: str = ""
    
    # Scheduler settings
    SCHEDULER_CHECK_INTERVAL: int = 3600  # Check every hour
    SCHEDULER_EXECUTION_WINDOW: int = 300  # Execute if within 5 minutes of scheduled time
    
    # Circle settings (if using Circle APIs)
    CIRCLE_API_KEY: str = ""
    
    # Notification settings
    ENABLE_EMAIL_NOTIFICATIONS: bool = False
    ENABLE_PUSH_NOTIFICATIONS: bool = False
    SENDGRID_API_KEY: str = ""
    
    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    
    # Logging
    LOG_LEVEL: str = "INFO"
    
    class Config:
        env_file = ".env",
        case_sensitive = True,
        extra="ignore"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


settings = get_settings()