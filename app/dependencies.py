"""FastAPI dependencies for dependency injection"""

from functools import lru_cache
from config import settings, validate_settings
from agents.remittance_agent import RemittanceAgent


@lru_cache()
def get_settings():
    """Get cached settings instance"""
    validate_settings()
    return settings


def get_remittance_agent() -> RemittanceAgent:
    """Get RemittanceAgent instance for dependency injection"""
    return RemittanceAgent(settings=get_settings())
