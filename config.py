"""
Configuration module for AI remittance backend.
Manages environment variables, API keys, and chain configurations.
"""

from pydantic_settings import BaseSettings
from typing import List, Dict
import os
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Environment
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    
    # API Keys
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    CIRCLE_API_KEY: str = os.getenv("CIRCLE_API_KEY", "")
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "")
    ALCHEMY_API_KEY: str = os.getenv("ALCHEMY_API_KEY", "")
    
    # LI.FI Integration
    LIFI_API_URL: str = "https://li.quest/v1"
    LIFI_WIDGET_URL: str = "https://transferto.xyz/swap"
    
    # Circle CCTP
    CIRCLE_API_URL: str = "https://api.circle.com/v1"
    CIRCLE_TESTNET_URL: str = "https://api-sandbox.circle.com/v1"
    
    # Blockchain RPCs
    ETHEREUM_RPC: str = os.getenv("ETHEREUM_RPC", "https://1rpc.io/sepolia")
    BASE_RPC: str = os.getenv("BASE_RPC", "https://base-mainnet.g.alchemy.com/v2/")
    POLYGON_RPC: str = os.getenv("POLYGON_RPC", "https://polygon-mainnet.g.alchemy.com/v2/")
    ARBITRUM_RPC: str = os.getenv("ARBITRUM_RPC", "https://arb-mainnet.g.alchemy.com/v2/")
    OPTIMISM_RPC: str = os.getenv("OPTIMISM_RPC", "https://opt-mainnet.g.alchemy.com/v2/")
    
    # Smart Contract Addresses
    REMITTANCE_VAULT_ADDRESS: str = os.getenv("REMITTANCE_VAULT_ADDRESS", "")
    AGENT_FACTORY_ADDRESS: str = os.getenv("AGENT_FACTORY_ADDRESS", "")
    AGENT_REGISTRY_ADDRESS: str = os.getenv("AGENT_REGISTRY_ADDRESS", "")
    
    # Chain IDs
    CHAIN_IDS: Dict[str, int] = {
        "ethereum": 11155111,
        "base": 8453,
        "polygon": 137,
        "arbitrum": 42161,
        "optimism": 10,
    }
    
    # Supported chains
    SUPPORTED_CHAINS: List[str] = ["ethereum", "base", "polygon", "arbitrum", "optimism"]
    
    # USDC Addresses per chain
    USDC_ADDRESSES: Dict[str, str] = {
        "ethereum": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
        "base": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
        "polygon": "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359",
        "arbitrum": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
        "optimism": "0x0b2C639c533813f4Aa9D7837CAf62653d097Ff85",
    }
    
    # ENS
    ENS_REGISTRY_ADDRESS: str = "0x00000000000C2E074eC69A0dFb2997BA6C7d2e1e"
    ENS_RESOLVER_ADDRESS: str = "0x231b0Ee14048e9dCcD1d247744d114a4EB5E8E63"
    
    # Agent Configuration
    MAX_RETRIES: int = 3
    TIMEOUT_SECONDS: int = 30
    MIN_AMOUNT_USD: float = 1.0
    MAX_AMOUNT_USD: float = 10000.0
    MIN_INTERVAL_SECONDS: int = 86400  # 1 day
    
    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "*"
    ]
    
    # Database (optional for future expansion)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./remittance.db")
    EXECUTOR_PRIVATE_KEY: str = os.getenv("EXECUTOR_PRIVATE_KEY", "")
    
    # LLM Configuration
    DEFAULT_LLM_MODEL: str = "gemini-2.5-flash-lite"  # Groq
    TEMPERATURE: float = 0.1
    MAX_TOKENS: int = 2000
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()


# Chain configuration helper
def get_chain_config(chain_name: str) -> Dict:
    """Get configuration for a specific chain"""
    chain_name = chain_name.lower()
    
    if chain_name not in settings.SUPPORTED_CHAINS:
        raise ValueError(f"Unsupported chain: {chain_name}")
    
    rpc_urls = {
        "ethereum": settings.ETHEREUM_RPC,
        "base": settings.BASE_RPC,
        "polygon": settings.POLYGON_RPC + settings.ALCHEMY_API_KEY,
        "arbitrum": settings.ARBITRUM_RPC + settings.ALCHEMY_API_KEY,
        "optimism": settings.OPTIMISM_RPC + settings.ALCHEMY_API_KEY,
    }
    
    return {
        "name": chain_name,
        "chain_id": settings.CHAIN_IDS[chain_name],
        "rpc_url": rpc_urls[chain_name],
        "usdc_address": settings.USDC_ADDRESSES[chain_name],
    }


# Validate critical settings
def validate_settings():
    """Validate that critical settings are configured"""
    errors = []
    
    if not settings.GROQ_API_KEY and not settings.OPENAI_API_KEY:
        errors.append("Either GROQ_API_KEY or OPENAI_API_KEY must be set")
    
    if not settings.REMITTANCE_VAULT_ADDRESS:
        errors.append("REMITTANCE_VAULT_ADDRESS must be set")
    
    if not settings.AGENT_FACTORY_ADDRESS:
        errors.append("AGENT_FACTORY_ADDRESS must be set")
    
    if not settings.ALCHEMY_API_KEY:
        errors.append("ALCHEMY_API_KEY must be set for blockchain RPC access")
    
    if errors:
        raise ValueError(f"Configuration errors: {', '.join(errors)}")
    
    return True


if __name__ == "__main__":
    validate_settings()
    print("✅ Configuration validated successfully")
    print(f"Environment: {settings.ENVIRONMENT}")
    print(f"Supported chains: {settings.SUPPORTED_CHAINS}")
