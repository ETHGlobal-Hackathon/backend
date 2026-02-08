"""
API routes for user onboarding and authentication.
"""

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
import logging
from datetime import datetime, timedelta

from database.connection import get_db
from schemas.onboarding import (
    GenerateNonceRequest, GenerateNonceResponse,
    VerifyWalletRequest, VerifyWalletResponse,
    OnboardUserRequest, OnboardUserResponse,
    UserProfileResponse
)
from services.user_service import UserService
from services.signature_service import SignatureVerificationService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/auth/nonce", response_model=GenerateNonceResponse)
async def generate_nonce(request: GenerateNonceRequest):
    """
    Generate a nonce for wallet signature.
    
    This is step 1 of the authentication flow.
    The frontend calls this, then asks user to sign the message.
    """
    try:
        sig_service = SignatureVerificationService()
        
        nonce = sig_service.generate_nonce()
        message = sig_service.create_signin_message(
            request.wallet_address,
            nonce
        )
        
        return GenerateNonceResponse(
            wallet_address=request.wallet_address.lower(),
            nonce=nonce,
            message=message,
            expires_at=datetime.utcnow() + timedelta(minutes=5)
        )
        
    except Exception as e:
        logger.error(f"Error generating nonce: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/auth/verify", response_model=VerifyWalletResponse)
async def verify_wallet(
    request: VerifyWalletRequest,
    db: Session = Depends(get_db)
):
    """
    Verify wallet ownership via signature.
    
    This checks if the signature is valid and if the user exists.
    """
    try:
        user_service = UserService()
        
        result = await user_service.verify_wallet(
            wallet_address=request.wallet_address.lower(),
            message=request.message,
            signature=request.signature,
            db=db
        )
        
        return VerifyWalletResponse(**result)
        
    except Exception as e:
        logger.error(f"Error verifying wallet: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/onboard", response_model=OnboardUserResponse)
async def onboard_user(
    request: OnboardUserRequest,
    db: Session = Depends(get_db)
):
    """
    Onboard a new user.
    
    This creates a user account and deploys their agent contract.
    If the user already exists, returns their existing info.
    """
    try:
        user_service = UserService()
        
        result = await user_service.onboard_user(
            wallet_address=request.wallet_address.lower(),
            message=request.message,
            signature=request.signature,
            chain_id=request.chain_id,
            email=request.email,
            username=request.username,
            db=db
        )
        
        return OnboardUserResponse(**result)
        
    except Exception as e:
        logger.error(f"Error onboarding user: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{wallet_address}", response_model=UserProfileResponse)
async def get_user_profile(
    wallet_address: str,
    db: Session = Depends(get_db)
):
    """
    Get user profile with statistics.
    
    Returns user info, agent address, and plan statistics.
    """
    try:
        user_service = UserService()
        
        profile = await user_service.get_user_profile(
            wallet_address=wallet_address.lower(),
            db=db
        )
        
        if not profile:
            raise HTTPException(status_code=404, detail="User not found")
        
        return UserProfileResponse(**profile)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user profile: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))