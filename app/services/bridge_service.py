"""
Bridge service for cross-chain transactions via LI.FI
"""

import logging
import aiohttp
from typing import Dict, Any
from decimal import Decimal

from app.core.config import settings
from app.models.schemas import ChainName

logger = logging.getLogger(__name__)


class BridgeService:
    """
    Service for interacting with LI.FI bridge aggregator
    
    LI.FI provides optimal routes for cross-chain token transfers
    """
    
    def __init__(self):
        """Initialize bridge service"""
        self.api_url = settings.LIFI_API_URL
        self.session = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        """Close aiohttp session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def _get_chain_id(self, chain: ChainName) -> int:
        """Map chain name to chain ID"""
        chain_map = {
            ChainName.ETHEREUM: 1,
            ChainName.ARBITRUM: 42161,
            ChainName.BASE: 8453,
            ChainName.POLYGON: 137,
            ChainName.OPTIMISM: 10
        }
        return chain_map.get(chain, 1)
    
    def _get_usdc_address(self, chain: ChainName) -> str:
        """Get USDC contract address for chain"""
        usdc_map = {
            ChainName.ETHEREUM: settings.USDC_ADDRESS_ETHEREUM,
            ChainName.ARBITRUM: settings.USDC_ADDRESS_ARBITRUM,
            ChainName.BASE: settings.USDC_ADDRESS_BASE,
            ChainName.POLYGON: settings.USDC_ADDRESS_POLYGON,
            ChainName.OPTIMISM: "0x0b2C639c533813f4Aa9D7837CAf62653d097Ff85"
        }
        return usdc_map.get(chain, settings.USDC_ADDRESS_ETHEREUM)
    
    async def get_quote(
        self,
        from_chain: ChainName,
        to_chain: ChainName,
        amount: int,
        from_address: str,
        to_address: str,
        slippage: float = 0.03
    ) -> Dict[str, Any]:
        """
        Get bridge quote from LI.FI
        
        Args:
            from_chain: Source chain
            to_chain: Destination chain
            amount: Amount in token decimals (USDC = 6 decimals)
            from_address: Sender address
            to_address: Recipient address
            slippage: Slippage tolerance (default 3%)
            
        Returns:
            Quote with route and transaction data
        """
        
        try:
            session = await self._get_session()
            
            # Prepare request
            from_chain_id = self._get_chain_id(from_chain)
            to_chain_id = self._get_chain_id(to_chain)
            from_token = self._get_usdc_address(from_chain)
            to_token = self._get_usdc_address(to_chain)
            
            request_data = {
                "fromChain": from_chain_id,
                "toChain": to_chain_id,
                "fromToken": from_token,
                "toToken": to_token,
                "fromAmount": str(amount),
                "fromAddress": from_address,
                "toAddress": to_address,
                "options": {
                    "slippage": slippage,
                    "order": "RECOMMENDED"  # Get best route
                }
            }
            
            logger.info(f"Requesting LI.FI quote: {from_chain} → {to_chain}, amount: {amount}")
            
            # Call LI.FI API
            async with session.post(
                f"{self.api_url}/quote",
                json=request_data,
                headers={"Content-Type": "application/json"}
            ) as response:
                
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"LI.FI API error: {response.status} - {error_text}")
                    raise Exception(f"LI.FI API error: {response.status}")
                
                quote_data = await response.json()
                
                # Extract relevant information
                transaction_request = quote_data.get("transactionRequest", {})
                estimate = quote_data.get("estimate", {})
                
                # Calculate amounts
                from_amount = Decimal(estimate.get("fromAmount", amount)) / 1_000_000
                to_amount = Decimal(estimate.get("toAmount", amount)) / 1_000_000
                bridge_fee = from_amount - to_amount
                
                # Get execution time estimate
                execution_duration = estimate.get("executionDuration", 180)  # Default 3 min
                
                # Get provider info
                tool_details = quote_data.get("toolDetails", {})
                provider = tool_details.get("name", "LI.FI")
                
                result = {
                    "from_amount": float(from_amount),
                    "to_amount": float(to_amount),
                    "bridge_fee": float(bridge_fee),
                    "estimated_time_seconds": execution_duration,
                    "transaction_data": transaction_request.get("data", "0x"),
                    "provider": provider,
                    "to_address": transaction_request.get("to", ""),
                    "value": transaction_request.get("value", "0"),
                    "gas_limit": transaction_request.get("gasLimit", "500000")
                }
                
                logger.info(f"LI.FI quote received: {from_amount} USDC → {to_amount} USDC (fee: {bridge_fee})")
                
                return result
                
        except Exception as e:
            logger.error(f"Error getting bridge quote: {e}", exc_info=True)
            raise
    
    async def get_supported_chains(self) -> Dict[str, Any]:
        """
        Get list of chains supported by LI.FI
        
        Returns:
            List of supported chains with metadata
        """
        
        try:
            session = await self._get_session()
            
            async with session.get(f"{self.api_url}/chains") as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"Failed to get supported chains: {response.status}")
                    return {"chains": []}
                    
        except Exception as e:
            logger.error(f"Error getting supported chains: {e}")
            return {"chains": []}
    
    async def get_bridge_status(self, transaction_hash: str, from_chain: ChainName) -> Dict[str, Any]:
        """
        Check status of a bridge transaction
        
        Args:
            transaction_hash: Transaction hash on source chain
            from_chain: Source chain
            
        Returns:
            Bridge status information
        """
        
        try:
            session = await self._get_session()
            
            from_chain_id = self._get_chain_id(from_chain)
            
            async with session.get(
                f"{self.api_url}/status",
                params={
                    "txHash": transaction_hash,
                    "bridge": "lifi",
                    "fromChain": from_chain_id
                }
            ) as response:
                
                if response.status == 200:
                    status_data = await response.json()
                    
                    return {
                        "status": status_data.get("status", "PENDING"),
                        "substatus": status_data.get("substatus", ""),
                        "sending_tx": status_data.get("sending", {}).get("txHash"),
                        "receiving_tx": status_data.get("receiving", {}).get("txHash"),
                        "completed": status_data.get("status") == "DONE"
                    }
                else:
                    logger.error(f"Failed to get bridge status: {response.status}")
                    return {
                        "status": "UNKNOWN",
                        "completed": False
                    }
                    
        except Exception as e:
            logger.error(f"Error getting bridge status: {e}")
            return {
                "status": "ERROR",
                "error": str(e),
                "completed": False
            }
    
    async def get_connections(self, from_chain: ChainName, to_chain: ChainName) -> Dict[str, Any]:
        """
        Get available bridge connections between two chains
        
        Args:
            from_chain: Source chain
            to_chain: Destination chain
            
        Returns:
            Available connections and bridges
        """
        
        try:
            session = await self._get_session()
            
            from_chain_id = self._get_chain_id(from_chain)
            to_chain_id = self._get_chain_id(to_chain)
            
            async with session.get(
                f"{self.api_url}/connections",
                params={
                    "fromChain": from_chain_id,
                    "toChain": to_chain_id
                }
            ) as response:
                
                if response.status == 200:
                    return await response.json()
                else:
                    return {"connections": []}
                    
        except Exception as e:
            logger.error(f"Error getting connections: {e}")
            return {"connections": []}