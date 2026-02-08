"""
Pydantic schemas for onboarding and user management.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ============ Onboarding Schemas ============

class VerifyWalletRequest(BaseModel):
    """Request to verify wallet ownership"""
    wallet_address: str = Field(..., pattern=r"^0x[a-fA-F0-9]{40}$")
    message: str = Field(..., description="Message that was signed")
    signature: str = Field(..., description="Wallet signature")
    
    class Config:
        json_schema_extra = {
            "example": {
                "wallet_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
                "message": "Sign this message to verify your wallet ownership. Nonce: 123456",
                "signature": "0x1234567890abcdef..."
            }
        }


class VerifyWalletResponse(BaseModel):
    """Response from wallet verification"""
    success: bool
    verified: bool
    is_new_user: Optional[bool] = None
    message: Optional[str] = None
    error: Optional[str] = None


class OnboardUserRequest(BaseModel):
    """Request to onboard a new user"""
    wallet_address: str = Field(..., pattern=r"^0x[a-fA-F0-9]{40}$")
    message: str = Field(..., description="Signed message")
    signature: str = Field(..., description="Wallet signature")
    chain_id: int = Field(default=1, description="Preferred chain ID")
    email: Optional[str] = Field(default=None, description="Optional email")
    username: Optional[str] = Field(default=None, description="Optional username")
    
    class Config:
        json_schema_extra = {
            "example": {
                "wallet_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
                "message": "Sign this message to create your account. Nonce: 123456",
                "signature": "0x1234567890abcdef...",
                "chain_id": 8453,
                "email": "user@example.com",
                "username": "alice"
            }
        }


class OnboardUserResponse(BaseModel):
    """Response from user onboarding"""
    success: bool
    user_id: Optional[int] = None
    wallet_address: str
    agent_address: Optional[str] = None
    vault_address: Optional[str] = None
    transaction_hash: Optional[str] = None
    is_new_user: bool
    message: str
    created_at: Optional[datetime] = None
    error: Optional[str] = None


class UserProfileResponse(BaseModel):
    """User profile information"""
    user_id: int
    wallet_address: str
    email: Optional[str]
    username: Optional[str]
    agent_address: Optional[str]
    vault_address: Optional[str]
    chain_id: int
    total_plans: int
    active_plans: int
    total_executions: int
    is_active: bool
    created_at: datetime
    last_activity: datetime


class GenerateNonceRequest(BaseModel):
    """Request to generate a nonce for signing"""
    wallet_address: str = Field(..., pattern=r"^0x[a-fA-F0-9]{40}$")


class GenerateNonceResponse(BaseModel):
    """Response with nonce and message to sign"""
    wallet_address: str
    nonce: str
    message: str
    expires_at: datetime