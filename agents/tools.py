"""
Specialized tools for blockchain interactions.
Each tool handles a specific aspect of the remittance workflow.
"""

from typing import Optional, Dict, Any, List
from web3 import Web3
from web3.middleware import geth_poa_middleware
import aiohttp
import logging
import json

from config import Settings

logger = logging.getLogger(__name__)


class ENSTool:
    """Tool for ENS name resolution and reverse lookup"""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.w3 = Web3(Web3.HTTPProvider(
            settings.ETHEREUM_RPC + settings.ALCHEMY_API_KEY
        ))
    
    async def resolve_ens(self, ens_name: str) -> Optional[str]:
        """
        Resolve ENS name to Ethereum address.
        
        Args:
            ens_name: ENS name (e.g., "vitalik.eth")
        
        Returns:
            Ethereum address or None if not found
        """
        try:
            # Ensure .eth suffix
            if not ens_name.endswith('.eth'):
                ens_name += '.eth'
            
            # Resolve using web3.py
            address = self.w3.ens.address(ens_name)
            
            if address:
                logger.info(f"✅ Resolved {ens_name} to {address}")
                return address
            else:
                logger.warning(f"❌ Could not resolve {ens_name}")
                return None
                
        except Exception as e:
            logger.error(f"Error resolving ENS {ens_name}: {str(e)}")
            return None
    
    async def reverse_resolve(self, address: str) -> Optional[str]:
        """
        Reverse resolve address to ENS name.
        
        Args:
            address: Ethereum address
        
        Returns:
            ENS name or None if not found
        """
        try:
            checksum_address = Web3.to_checksum_address(address)
            ens_name = self.w3.ens.name(checksum_address)
            
            if ens_name:
                logger.info(f"✅ Reverse resolved {address} to {ens_name}")
                return ens_name
            else:
                return None
                
        except Exception as e:
            logger.error(f"Error reverse resolving {address}: {str(e)}")
            return None
    
    async def get_ens_node(self, ens_name: str) -> str:
        """Get the namehash (node) for an ENS name"""
        from eth_utils import keccak
        
        if not ens_name.endswith('.eth'):
            ens_name += '.eth'
        
        node = b'\x00' * 32
        if ens_name:
            labels = ens_name.split('.')
            for label in reversed(labels):
                labelhash = keccak(text=label)
                node = keccak(node + labelhash)
        
        return '0x' + node.hex()


class LiFiBridgeTool:
    """Tool for cross-chain bridging via LI.FI"""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.api_url = settings.LIFI_API_URL
    
    async def get_quote(
        self,
        from_chain: str,
        to_chain: str,
        from_token: str,
        to_token: str,
        amount: float
    ) -> Dict[str, Any]:
        """
        Get bridge quote from LI.FI.
        
        Args:
            from_chain: Source chain name
            to_chain: Destination chain name
            from_token: Source token address
            to_token: Destination token address
            amount: Amount in USD
        
        Returns:
            Quote with route and cost estimates
        """
        try:
            # Convert amount to token decimals (USDC has 6 decimals)
            amount_wei = int(amount * 1_000_000)
            
            params = {
                "fromChain": self.settings.CHAIN_IDS[from_chain],
                "toChain": self.settings.CHAIN_IDS[to_chain],
                "fromToken": from_token,
                "toToken": to_token,
                "fromAmount": str(amount_wei),
                "fromAddress": "0x0000000000000000000000000000000000000000",  # Placeholder
                "slippage": 0.03  # 3% slippage
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.api_url}/quote",
                    params=params
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        logger.info(f"✅ Got LI.FI quote: {from_chain} → {to_chain}")
                        return data
                    else:
                        error = await response.text()
                        logger.error(f"LI.FI API error: {error}")
                        return {}
                        
        except Exception as e:
            logger.error(f"Error getting LI.FI quote: {str(e)}")
            return {}
    
    async def get_routes(
        self,
        from_chain: str,
        to_chain: str,
        from_token: str,
        to_token: str,
        amount: float
    ) -> List[Dict[str, Any]]:
        """Get all possible routes for a bridge"""
        try:
            amount_wei = int(amount * 1_000_000)
            
            params = {
                "fromChainId": self.settings.CHAIN_IDS[from_chain],
                "toChainId": self.settings.CHAIN_IDS[to_chain],
                "fromTokenAddress": from_token,
                "toTokenAddress": to_token,
                "fromAmount": str(amount_wei),
                "fromAddress": "0x0000000000000000000000000000000000000000",
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.api_url}/routes",
                    params=params
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        routes = data.get("routes", [])
                        logger.info(f"✅ Found {len(routes)} routes")
                        return routes
                    else:
                        return []
                        
        except Exception as e:
            logger.error(f"Error getting routes: {str(e)}")
            return []


class CircleCCTPTool:
    """Tool for Circle's Cross-Chain Transfer Protocol"""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.api_url = settings.CIRCLE_API_URL
        self.api_key = settings.CIRCLE_API_KEY
    
    async def initiate_transfer(
        self,
        source_chain: str,
        destination_chain: str,
        amount: float,
        recipient: str
    ) -> Dict[str, Any]:
        """
        Initiate USDC transfer via Circle CCTP.
        
        Args:
            source_chain: Source blockchain
            destination_chain: Destination blockchain
            amount: Amount in USDC
            recipient: Recipient address
        
        Returns:
            Transfer details including attestation
        """
        try:
            # Convert amount to USDC format (6 decimals)
            amount_usdc = int(amount * 1_000_000)
            
            payload = {
                "source": {
                    "chain": source_chain,
                    "amount": amount_usdc
                },
                "destination": {
                    "chain": destination_chain,
                    "address": recipient
                }
            }
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.api_url}/cctp/transfer",
                    json=payload,
                    headers=headers
                ) as response:
                    if response.status in [200, 201]:
                        data = await response.json()
                        logger.info("✅ CCTP transfer initiated")
                        return data
                    else:
                        error = await response.text()
                        logger.error(f"Circle API error: {error}")
                        return {}
                        
        except Exception as e:
            logger.error(f"Error initiating CCTP transfer: {str(e)}")
            return {}
    
    async def get_transfer_status(self, transfer_id: str) -> Dict[str, Any]:
        """Get status of a CCTP transfer"""
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.api_url}/cctp/transfer/{transfer_id}",
                    headers=headers
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return {}
                        
        except Exception as e:
            logger.error(f"Error getting transfer status: {str(e)}")
            return {}


class Web3Tool:
    """Tool for general Web3 interactions"""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.providers = {}
        
        # Initialize providers for all supported chains
        for chain in settings.SUPPORTED_CHAINS:
            rpc_url = self._get_rpc_url(chain)
            w3 = Web3(Web3.HTTPProvider(rpc_url))
            
            # Add PoA middleware for some chains
            if chain in ["polygon", "base"]:
                w3.middleware_onion.inject(geth_poa_middleware, layer=0)
            
            self.providers[chain] = w3
    
    def _get_rpc_url(self, chain: str) -> str:
        """Get RPC URL for a chain"""
        rpc_map = {
            "ethereum": self.settings.ETHEREUM_RPC,
            "base": self.settings.BASE_RPC,
            "polygon": self.settings.POLYGON_RPC,
            "arbitrum": self.settings.ARBITRUM_RPC,
            "optimism": self.settings.OPTIMISM_RPC,
        }
        return rpc_map[chain] + self.settings.ALCHEMY_API_KEY
    
    def get_provider(self, chain: str) -> Web3:
        """Get Web3 provider for a specific chain"""
        return self.providers.get(chain)
    
    async def get_balance(self, address: str, chain: str, token: Optional[str] = None) -> float:
        """
        Get token balance for an address.
        
        Args:
            address: Wallet address
            chain: Blockchain name
            token: Token address (None for native token)
        
        Returns:
            Balance in human-readable format
        """
        try:
            w3 = self.get_provider(chain)
            checksum_address = Web3.to_checksum_address(address)
            
            if token is None:
                # Get native token balance
                balance_wei = w3.eth.get_balance(checksum_address)
                balance = float(w3.from_wei(balance_wei, 'ether'))
            else:
                # Get ERC20 token balance
                token_contract = w3.eth.contract(
                    address=Web3.to_checksum_address(token),
                    abi=self._get_erc20_abi()
                )
                balance_raw = token_contract.functions.balanceOf(checksum_address).call()
                decimals = token_contract.functions.decimals().call()
                balance = balance_raw / (10 ** decimals)
            
            logger.info(f"Balance for {address} on {chain}: {balance}")
            return balance
            
        except Exception as e:
            logger.error(f"Error getting balance: {str(e)}")
            return 0.0
    
    async def estimate_gas(
        self,
        chain: str,
        from_address: str,
        to_address: str,
        data: str = "0x"
    ) -> int:
        """Estimate gas for a transaction"""
        try:
            w3 = self.get_provider(chain)
            
            gas_estimate = w3.eth.estimate_gas({
                'from': Web3.to_checksum_address(from_address),
                'to': Web3.to_checksum_address(to_address),
                'data': data
            })
            
            return gas_estimate
            
        except Exception as e:
            logger.error(f"Error estimating gas: {str(e)}")
            return 0
    
    def _get_erc20_abi(self) -> List[Dict]:
        """Get minimal ERC20 ABI"""
        return [
            {
                "constant": True,
                "inputs": [{"name": "_owner", "type": "address"}],
                "name": "balanceOf",
                "outputs": [{"name": "balance", "type": "uint256"}],
                "type": "function"
            },
            {
                "constant": True,
                "inputs": [],
                "name": "decimals",
                "outputs": [{"name": "", "type": "uint8"}],
                "type": "function"
            }
        ]
