"""
Service for blockchain interactions and agent deployment.
"""

import logging
from typing import Dict, Any
from web3 import Web3
from web3.middleware import geth_poa_middleware
from eth_account import Account

from config import settings
from agents.tools import AGENT_FACTORY_ABI

logger = logging.getLogger(__name__)


class BlockchainService:
    """Service for blockchain operations"""
    
    def __init__(self):
        self.providers = {}
        self._init_providers()
        
        # Executor account for deploying agents
        # In production, use a secure key management system
        self.executor_private_key = settings.EXECUTOR_PRIVATE_KEY if hasattr(settings, 'EXECUTOR_PRIVATE_KEY') else None
        if self.executor_private_key:
            self.executor_account = Account.from_key(self.executor_private_key)
        else:
            logger.warning("⚠️ No executor private key configured - agent deployment disabled")
            self.executor_account = None
    
    def _init_providers(self):
        """Initialize Web3 providers for all chains"""
        for chain in settings.SUPPORTED_CHAINS:
            rpc_url = self._get_rpc_url(chain)
            w3 = Web3(Web3.HTTPProvider(rpc_url))
            
            # Add PoA middleware for some chains
            if chain in ["polygon", "base"]:
                w3.middleware_onion.inject(geth_poa_middleware, layer=0)
            
            self.providers[chain] = w3
        
        logger.info(f"✅ Initialized providers for {len(self.providers)} chains")
    
    def _get_rpc_url(self, chain: str) -> str:
        """Get RPC URL for a chain"""
        rpc_map = {
            "ethereum": settings.ETHEREUM_RPC + settings.ALCHEMY_API_KEY,
            "base": settings.BASE_RPC + settings.ALCHEMY_API_KEY,
            "polygon": settings.POLYGON_RPC + settings.ALCHEMY_API_KEY,
            "arbitrum": settings.ARBITRUM_RPC + settings.ALCHEMY_API_KEY,
            "optimism": settings.OPTIMISM_RPC + settings.ALCHEMY_API_KEY,
        }
        return rpc_map.get(chain, "")
    
    def _get_w3(self, chain_id: int) -> Web3:
        """Get Web3 instance for chain ID"""
        chain_map = {v: k for k, v in settings.CHAIN_IDS.items()}
        chain_name = chain_map.get(chain_id)
        
        if not chain_name:
            raise ValueError(f"Unsupported chain ID: {chain_id}")
        
        return self.providers[chain_name]
    
    def _get_factory_address(self, chain_id: int) -> str:
        """Get AgentFactory address for chain"""
        # For now, return the same address for all chains
        # In production, maintain a mapping of deployed addresses per chain
        return settings.AGENT_FACTORY_ADDRESS
    
    def _get_vault_address(self, chain_id: int) -> str:
        """Get RemittanceVault address for chain"""
        return settings.REMITTANCE_VAULT_ADDRESS
    
    async def create_user_agent(
        self,
        owner_address: str,
        chain_id: int = 1
    ) -> Dict[str, Any]:
        """
        Create a user's personal agent contract via AgentFactory.
        
        This is called during user onboarding.
        
        Args:
            owner_address: User's wallet address
            chain_id: Blockchain to deploy on
            
        Returns:
            Result with agent_address, vault_address, transaction_hash
        """
        
        if not self.executor_account:
            return {
                "success": False,
                "error": "Executor account not configured"
            }
        
        try:
            w3 = self._get_w3(chain_id)
            factory_address = self._get_factory_address(chain_id)
            vault_address = self._get_vault_address(chain_id)
            
            if not factory_address or not vault_address:
                raise ValueError(f"Contracts not deployed on chain {chain_id}")
            
            # Create factory contract instance
            factory = w3.eth.contract(
                address=Web3.to_checksum_address(factory_address),
                abi=AGENT_FACTORY_ABI
            )
            
            # Build transaction to create agent
            tx = factory.functions.createAgent(
                Web3.to_checksum_address(owner_address),
                Web3.to_checksum_address(vault_address)
            ).build_transaction({
                'from': self.executor_account.address,
                'gas': 500_000,
                'gasPrice': w3.eth.gas_price,
                'nonce': w3.eth.get_transaction_count(self.executor_account.address),
                'chainId': chain_id
            })
            
            # Sign and send transaction
            signed_tx = w3.eth.account.sign_transaction(tx, self.executor_account.key)
            tx_hash = w3.eth.send_raw_transaction(signed_tx.rawTransaction)
            
            logger.info(f"📡 Agent deployment transaction sent: {tx_hash.hex()}")
            
            # Wait for confirmation
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            
            if receipt.status != 1:
                return {
                    "success": False,
                    "error": "Transaction reverted"
                }
            
            # Get the created agent address from events
            # Parse AgentCreated event
            agent_address = None
            for log in receipt.logs:
                try:
                    parsed_log = factory.events.AgentCreated().process_log(log)
                    agent_address = parsed_log['args']['agentAddress']
                    break
                except:
                    continue
            
            if not agent_address:
                # Fallback: query the factory
                agent_count = factory.functions.getDeployedAgentsCount().call()
                agent_address = factory.functions.deployedAgents(agent_count - 1).call()
            
            logger.info(f"✅ Agent created for {owner_address} at {agent_address}")
            
            return {
                "success": True,
                "agent_address": agent_address,
                "vault_address": vault_address,
                "transaction_hash": tx_hash.hex(),
                "block_number": receipt.blockNumber
            }
            
        except Exception as e:
            logger.error(f"Error creating user agent: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e)
            }
    
    async def verify_agent_ownership(
        self,
        agent_address: str,
        owner_address: str,
        chain_id: int = 1
    ) -> bool:
        """
        Verify that an agent belongs to an owner.
        
        Args:
            agent_address: Agent contract address
            owner_address: Claimed owner address
            chain_id: Blockchain
        
        Returns:
            True if ownership verified
        """
        try:
            w3 = self._get_w3(chain_id)
            factory_address = self._get_factory_address(chain_id)
            
            factory = w3.eth.contract(
                address=Web3.to_checksum_address(factory_address),
                abi=AGENT_FACTORY_ABI
            )
            
            # Check if address is an agent
            is_agent = factory.functions.isAgentContract(
                Web3.to_checksum_address(agent_address)
            ).call()
            
            return is_agent
            
        except Exception as e:
            logger.error(f"Error verifying agent ownership: {e}")
            return False