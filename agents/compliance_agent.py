"""
Compliance Agent for validating transactions against KYC/AML requirements.
Checks transaction limits, user verification status, and regulatory compliance.
"""

from typing import Dict, Any
import logging
from datetime import datetime, timedelta

from config import Settings

logger = logging.getLogger(__name__)


class ComplianceAgent:
    """
    Agent responsible for compliance checks.
    Validates transactions against regulatory requirements and limits.
    """
    
    def __init__(self, settings: Settings):
        self.settings = settings
        
        # In production, these would come from a database
        self.verified_users = set()  # KYC verified users
        self.user_limits = {}  # Daily/monthly limits per user
        
        logger.info("✅ ComplianceAgent initialized")
    
    async def validate_transaction(
        self,
        user_address: str,
        intent: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate transaction against compliance requirements.
        
        Args:
            user_address: Sender's wallet address
            intent: Parsed remittance intent
        
        Returns:
            Validation result with approval status and reason
        """
        logger.info(f"Validating transaction for {user_address}")
        
        checks = {
            "amount_limits": await self._check_amount_limits(intent["amount"]),
            "user_verification": await self._check_user_verification(user_address),
            "daily_limits": await self._check_daily_limits(user_address, intent["amount"]),
            "sanctioned_addresses": await self._check_sanctions(intent["recipient_address"]),
            "supported_chains": await self._check_supported_chains(
                intent["source_chain"],
                intent["destination_chain"]
            )
        }
        
        # Check if all validations passed
        all_passed = all(check["passed"] for check in checks.values())
        
        # Collect reasons for failures
        failures = [
            check["reason"]
            for check in checks.values()
            if not check["passed"]
        ]
        
        result = {
            "approved": all_passed,
            "checks": checks,
            "reason": "; ".join(failures) if failures else "All checks passed",
            "validated_at": datetime.utcnow().isoformat()
        }
        
        if all_passed:
            logger.info(f"✅ Transaction validated for {user_address}")
        else:
            logger.warning(f"❌ Transaction failed validation: {result['reason']}")
        
        return result
    
    async def _check_amount_limits(self, amount: float) -> Dict[str, Any]:
        """Check if amount is within allowed limits"""
        min_amount = self.settings.MIN_AMOUNT_USD
        max_amount = self.settings.MAX_AMOUNT_USD
        
        if amount < min_amount:
            return {
                "passed": False,
                "reason": f"Amount ${amount} is below minimum ${min_amount}"
            }
        
        if amount > max_amount:
            return {
                "passed": False,
                "reason": f"Amount ${amount} exceeds maximum ${max_amount}"
            }
        
        return {
            "passed": True,
            "reason": "Amount within limits"
        }
    
    async def _check_user_verification(self, user_address: str) -> Dict[str, Any]:
        """Check if user has completed KYC verification"""
        # In production, check against identity registry contract
        # For now, simplified check
        
        # Temporarily allow all users for development
        if self.settings.ENVIRONMENT == "development":
            return {
                "passed": True,
                "reason": "Development mode - KYC bypassed"
            }
        
        is_verified = user_address.lower() in self.verified_users
        
        return {
            "passed": is_verified,
            "reason": "User verified" if is_verified else "User not KYC verified"
        }
    
    async def _check_daily_limits(
        self,
        user_address: str,
        amount: float
    ) -> Dict[str, Any]:
        """Check if transaction exceeds daily limits"""
        # In production, query transaction history from database/blockchain
        
        daily_limit = 5000.0  # $5000 per day
        
        # Get user's transactions today (placeholder)
        today_total = self.user_limits.get(user_address, {}).get("today", 0.0)
        
        if today_total + amount > daily_limit:
            return {
                "passed": False,
                "reason": f"Transaction would exceed daily limit of ${daily_limit}"
            }
        
        return {
            "passed": True,
            "reason": "Within daily limits"
        }
    
    async def _check_sanctions(self, address: str) -> Dict[str, Any]:
        """Check if address is on sanctions list"""
        # In production, check against OFAC/sanctions databases
        # This is a placeholder implementation
        
        # Known sanctioned addresses (example - not real)
        sanctioned = set([
            "0x0000000000000000000000000000000000000000"
        ])
        
        is_sanctioned = address.lower() in sanctioned
        
        return {
            "passed": not is_sanctioned,
            "reason": "Address sanctioned" if is_sanctioned else "Address clear"
        }
    
    async def _check_supported_chains(
        self,
        source_chain: str,
        destination_chain: str
    ) -> Dict[str, Any]:
        """Check if chains are supported"""
        supported = self.settings.SUPPORTED_CHAINS
        
        if source_chain not in supported:
            return {
                "passed": False,
                "reason": f"Source chain '{source_chain}' not supported"
            }
        
        if destination_chain not in supported:
            return {
                "passed": False,
                "reason": f"Destination chain '{destination_chain}' not supported"
            }
        
        return {
            "passed": True,
            "reason": "Chains supported"
        }
    
    async def record_transaction(
        self,
        user_address: str,
        amount: float,
        transaction_hash: str
    ):
        """Record transaction for limit tracking"""
        # In production, store in database
        today = datetime.utcnow().date().isoformat()
        
        if user_address not in self.user_limits:
            self.user_limits[user_address] = {}
        
        if "today" not in self.user_limits[user_address]:
            self.user_limits[user_address]["today"] = 0.0
        
        self.user_limits[user_address]["today"] += amount
        
        logger.info(f"Recorded transaction: {user_address} ${amount}")
    
    async def get_user_limits(self, user_address: str) -> Dict[str, Any]:
        """Get current limits and usage for a user"""
        daily_limit = 5000.0
        monthly_limit = 50000.0
        
        today_used = self.user_limits.get(user_address, {}).get("today", 0.0)
        month_used = self.user_limits.get(user_address, {}).get("month", 0.0)
        
        return {
            "daily": {
                "limit": daily_limit,
                "used": today_used,
                "remaining": daily_limit - today_used
            },
            "monthly": {
                "limit": monthly_limit,
                "used": month_used,
                "remaining": monthly_limit - month_used
            },
            "verified": user_address.lower() in self.verified_users
        }
