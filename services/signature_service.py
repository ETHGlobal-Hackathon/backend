"""
Service for verifying wallet signatures.
"""

import logging
import secrets
from eth_account.messages import encode_defunct
from web3 import Web3

logger = logging.getLogger(__name__)


class SignatureVerificationService:
    """Service for verifying Ethereum wallet signatures"""
    
    def __init__(self):
        self.w3 = Web3()
    
    async def verify_signature(
        self,
        message: str,
        signature: str,
        signer_address: str
    ) -> bool:
        """
        Verify that a message was signed by the claimed address.
        
        Args:
            message: Original message that was signed
            signature: Signature hex string
            signer_address: Address that supposedly signed the message
        
        Returns:
            True if signature is valid, False otherwise
        """
        try:
            # Encode message for Ethereum signing
            message_hash = encode_defunct(text=message)
            
            # Recover the address from signature
            recovered_address = self.w3.eth.account.recover_message(
                message_hash,
                signature=signature
            )
            
            # Compare addresses (case-insensitive)
            is_valid = recovered_address.lower() == signer_address.lower()
            
            if is_valid:
                logger.info(f"✅ Signature verified for {signer_address}")
            else:
                logger.warning(
                    f"❌ Signature verification failed. "
                    f"Expected: {signer_address}, Got: {recovered_address}"
                )
            
            return is_valid
            
        except Exception as e:
            logger.error(f"Error verifying signature: {e}", exc_info=True)
            return False
    
    def generate_nonce(self) -> str:
        """Generate a random nonce for message signing"""
        return str(secrets.randbelow(1000000))
    
    def create_signin_message(self, wallet_address: str, nonce: str) -> str:
        """
        Create a standard sign-in message.
        
        Args:
            wallet_address: User's wallet address
            nonce: Random nonce
        
        Returns:
            Message to sign
        """
        return f"""Welcome to AI Remittance Platform!

Sign this message to prove you own this wallet.

Wallet: {wallet_address}
Nonce: {nonce}

This request will not trigger a blockchain transaction or cost any gas fees."""
    
    def create_onboarding_message(self, wallet_address: str, nonce: str) -> str:
        """
        Create onboarding message for new users.
        
        Args:
            wallet_address: User's wallet address
            nonce: Random nonce
        
        Returns:
            Message to sign
        """
        return f"""Welcome to AI Remittance Platform!

By signing this message, you agree to:
- Create your account
- Deploy your personal agent contract
- Accept our Terms of Service

Wallet: {wallet_address}
Nonce: {nonce}

This is a free action and will not cost gas fees."""