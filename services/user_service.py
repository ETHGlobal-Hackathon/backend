"""
Service for user operations.
"""

import logging
from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func

from database.models import User, Agent, RemittancePlan
from services.signature_service import SignatureVerificationService
from services.blockchain_service import BlockchainService

logger = logging.getLogger(__name__)


class UserService:
    """Service for user management"""
    
    def __init__(self):
        self.signature_service = SignatureVerificationService()
        self.blockchain_service = BlockchainService()
    
    async def verify_wallet(
        self,
        wallet_address: str,
        message: str,
        signature: str,
        db: Session
    ) -> Dict[str, Any]:
        """
        Verify wallet ownership.
        
        Args:
            wallet_address: Wallet address to verify
            message: Signed message
            signature: Signature
            db: Database session
        
        Returns:
            Verification result
        """
        # Verify signature
        is_valid = await self.signature_service.verify_signature(
            message,
            signature,
            wallet_address
        )
        
        if not is_valid:
            return {
                "success": False,
                "verified": False,
                "error": "Invalid signature"
            }
        
        # Check if user exists
        user = db.query(User).filter(
            User.wallet_address == wallet_address.lower()
        ).first()
        
        return {
            "success": True,
            "verified": True,
            "is_new_user": user is None,
            "message": "Wallet verified successfully"
        }
    
    async def onboard_user(
        self,
        wallet_address: str,
        message: str,
        signature: str,
        chain_id: int,
        email: Optional[str],
        username: Optional[str],
        db: Session
    ) -> Dict[str, Any]:
        """
        Onboard a new user.
        
        Steps:
        1. Verify signature
        2. Create user record
        3. Deploy agent contract
        4. Save agent to database
        
        Args:
            wallet_address: User's wallet
            message: Signed message
            signature: Signature
            chain_id: Preferred chain
            email: Optional email
            username: Optional username
            db: Database session
        
        Returns:
            Onboarding result
        """
        wallet_address = wallet_address.lower()
        
        # Verify signature
        is_valid = await self.signature_service.verify_signature(
            message,
            signature,
            wallet_address
        )
        
        if not is_valid:
            return {
                "success": False,
                "error": "Invalid signature"
            }
        
        # Check if user already exists
        existing_user = db.query(User).filter(
            User.wallet_address == wallet_address
        ).first()
        
        if existing_user:
            # Return existing user info
            agent = db.query(Agent).filter(
                Agent.owner_address == wallet_address
            ).first()
            
            return {
                "success": True,
                "user_id": existing_user.id,
                "wallet_address": wallet_address,
                "agent_address": agent.agent_address if agent else None,
                "vault_address": agent.vault_address if agent else None,
                "is_new_user": False,
                "message": "User already exists",
                "created_at": existing_user.created_at
            }
        
        # Create new user
        new_user = User(
            wallet_address=wallet_address,
            email=email,
            username=username,
            chain_id=chain_id,
            is_active=True
        )
        
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        
        logger.info(f"✅ Created user record for {wallet_address}")
        
        # Deploy agent contract
        deploy_result = await self.blockchain_service.create_user_agent(
            owner_address=wallet_address,
            chain_id=chain_id
        )
        
        if not deploy_result["success"]:
            logger.error(f"Failed to deploy agent: {deploy_result.get('error')}")
            return {
                "success": False,
                "user_id": new_user.id,
                "wallet_address": wallet_address,
                "is_new_user": True,
                "error": f"Agent deployment failed: {deploy_result.get('error')}",
                "created_at": new_user.created_at
            }
        
        # Save agent to database
        new_agent = Agent(
            agent_address=deploy_result["agent_address"],
            owner_address=wallet_address,
            vault_address=deploy_result["vault_address"],
            source_chain_id=chain_id,
            destination_chain_id=chain_id,
            is_active=True
        )
        
        db.add(new_agent)
        db.commit()
        
        logger.info(f"✅ User onboarded successfully: {wallet_address}")
        
        return {
            "success": True,
            "user_id": new_user.id,
            "wallet_address": wallet_address,
            "agent_address": deploy_result["agent_address"],
            "vault_address": deploy_result["vault_address"],
            "transaction_hash": deploy_result["transaction_hash"],
            "is_new_user": True,
            "message": "User onboarded successfully",
            "created_at": new_user.created_at
        }
    
    async def get_user_profile(
        self,
        wallet_address: str,
        db: Session
    ) -> Optional[Dict[str, Any]]:
        """
        Get user profile with statistics.
        
        Args:
            wallet_address: User's wallet
            db: Database session
        
        Returns:
            User profile or None
        """
        wallet_address = wallet_address.lower()
        
        user = db.query(User).filter(
            User.wallet_address == wallet_address
        ).first()
        
        if not user:
            return None
        
        # Get user's agent
        agent = db.query(Agent).filter(
            Agent.owner_address == wallet_address
        ).first()
        
        # Get plan statistics
        if agent:
            total_plans = db.query(func.count(RemittancePlan.id)).filter(
                RemittancePlan.agent_id == agent.id
            ).scalar() or 0
            
            active_plans = db.query(func.count(RemittancePlan.id)).filter(
                RemittancePlan.agent_id == agent.id,
                RemittancePlan.status == "active"
            ).scalar() or 0
            
            total_executions = agent.execution_count
        else:
            total_plans = 0
            active_plans = 0
            total_executions = 0
        
        return {
            "user_id": user.id,
            "wallet_address": user.wallet_address,
            "email": user.email,
            "username": user.username,
            "agent_address": agent.agent_address if agent else None,
            "vault_address": agent.vault_address if agent else None,
            "chain_id": user.chain_id,
            "total_plans": total_plans,
            "active_plans": active_plans,
            "total_executions": total_executions,
            "is_active": user.is_active,
            "created_at": user.created_at,
            "last_activity": user.updated_at
        }