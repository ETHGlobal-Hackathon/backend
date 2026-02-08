"""
Blockchain interaction service
Handles all Web3 interactions with smart contracts
"""

import logging
from typing import Dict, Any, Optional
from web3 import Web3
from web3.contract import Contract
from eth_account import Account
from decimal import Decimal

from app.core.config import settings
from app.models.schemas import AgentConfig, FrequencyType

logger = logging.getLogger(__name__)


class BlockchainService:
    """Service for blockchain interactions"""
    
    def __init__(self):
        """Initialize Web3 connections"""
        
        # Initialize Web3 instances for different chains
        self.w3_instances = {
            "ethereum": Web3(Web3.HTTPProvider(settings.ETHEREUM_RPC_URL)),
            "arbitrum": Web3(Web3.HTTPProvider(settings.ARBITRUM_RPC_URL)),
            "base": Web3(Web3.HTTPProvider(settings.BASE_RPC_URL)),
            "polygon": Web3(Web3.HTTPProvider(settings.POLYGON_RPC_URL))
        }
        
        # Load executor account
        if settings.EXECUTOR_PRIVATE_KEY:
            self.executor_account = Account.from_key(settings.EXECUTOR_PRIVATE_KEY)
        else:
            self.executor_account = None
            logger.warning("No executor private key configured")
        
        # Contract ABIs (simplified - in production load from files)
        self.factory_abi = self._get_factory_abi()
        self.agent_abi = self._get_agent_abi()
        self.usdc_abi = self._get_usdc_abi()
    
    def _get_w3(self, chain_id: int) -> Web3:
        """Get Web3 instance for chain ID"""
        chain_map = {
            1: "ethereum",
            42161: "arbitrum",
            8453: "base",
            137: "polygon"
        }
        chain_name = chain_map.get(chain_id, "ethereum")
        return self.w3_instances[chain_name]
    
    def _get_factory_address(self, chain_id: int) -> str:
        """Get factory contract address for chain"""
        factory_map = {
            1: settings.FACTORY_ADDRESS_ETHEREUM,
            42161: settings.FACTORY_ADDRESS_ARBITRUM,
            8453: settings.FACTORY_ADDRESS_BASE,
            137: settings.FACTORY_ADDRESS_POLYGON
        }
        return factory_map.get(chain_id, "")
    
    async def deploy_agent(
        self,
        config: AgentConfig,
        initial_funding: int
    ) -> Dict[str, Any]:
        """
        Deploy a new payment agent contract
        
        Args:
            config: Agent configuration
            initial_funding: Initial USDC funding amount
            
        Returns:
            Result dictionary with agent_address and transaction_hash
        """
        
        try:
            w3 = self._get_w3(config.source_chain_id)
            factory_address = self._get_factory_address(config.source_chain_id)
            
            if not factory_address:
                raise ValueError(f"Factory not deployed on chain {config.source_chain_id}")
            
            # Create factory contract instance
            factory = w3.eth.contract(
                address=Web3.to_checksum_address(factory_address),
                abi=self.factory_abi
            )
            
            # Map frequency enum to contract enum (0-3)
            frequency_map = {
                FrequencyType.DAILY: 0,
                FrequencyType.WEEKLY: 1,
                FrequencyType.BIWEEKLY: 2,
                FrequencyType.MONTHLY: 3
            }
            frequency_value = frequency_map.get(config.frequency, 1)
            
            # Prepare agent configuration tuple
            agent_config_tuple = (
                config.recipient_ens,
                Web3.to_checksum_address(config.recipient_address),
                config.payment_amount,
                config.source_chain_id,
                config.destination_chain_id,
                frequency_value,
                config.day_of_execution,
                int(config.start_date.timestamp())
            )
            
            # Build transaction
            deployment_fee = w3.to_wei(0.001, 'ether')
            
            tx = factory.functions.createAgent(
                agent_config_tuple,
                initial_funding
            ).build_transaction({
                'from': self.executor_account.address,
                'value': deployment_fee,
                'gas': 500_000,
                'gasPrice': w3.eth.gas_price,
                'nonce': w3.eth.get_transaction_count(self.executor_account.address)
            })
            
            # Sign and send
            signed_tx = w3.eth.account.sign_transaction(tx, self.executor_account.key)
            tx_hash = w3.eth.send_raw_transaction(signed_tx.rawTransaction)
            
            # Wait for receipt
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
            
            if receipt.status == 1:
                # Parse agent address from logs
                agent_created_event = factory.events.AgentCreated().process_receipt(receipt)
                agent_address = agent_created_event[0]['args']['agentAddress']
                
                logger.info(f"Agent deployed at {agent_address}")
                
                return {
                    "success": True,
                    "agent_address": agent_address,
                    "transaction_hash": tx_hash.hex()
                }
            else:
                return {
                    "success": False,
                    "error": "Transaction reverted"
                }
                
        except Exception as e:
            logger.error(f"Error deploying agent: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e)
            }
    
    async def get_agent_status(self, agent_address: str) -> Dict[str, Any]:
        """
        Get current status of an agent from blockchain
        
        Args:
            agent_address: Agent contract address
            
        Returns:
            Status dictionary
        """
        
        try:
            # Assume Ethereum mainnet for now (should be from DB)
            w3 = self.w3_instances["ethereum"]
            
            agent = w3.eth.contract(
                address=Web3.to_checksum_address(agent_address),
                abi=self.agent_abi
            )
            
            # Call view functions
            status = agent.functions.getAgentStatus().call()
            
            return {
                "balance": status[0],
                "next_execution": status[1],
                "is_active": status[2],
                "is_paused": status[3],
                "execution_count": status[4],
                "payments_remaining": status[5]
            }
            
        except Exception as e:
            logger.error(f"Error getting agent status: {e}")
            return {
                "balance": 0,
                "is_active": False,
                "is_paused": True,
                "execution_count": 0,
                "payments_remaining": 0
            }
    
    async def fund_agent(self, agent_address: str, amount: int) -> Dict[str, Any]:
        """Fund an agent with USDC"""
        
        try:
            # Implementation similar to deploy_agent
            # 1. Get USDC contract
            # 2. Approve tokens to agent
            # 3. Call agent.fundAgent()
            
            logger.info(f"Funding agent {agent_address} with {amount}")
            
            # Placeholder
            return {
                "success": True,
                "transaction_hash": "0x...",
                "new_balance": amount
            }
            
        except Exception as e:
            logger.error(f"Error funding agent: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def execute_payment(
        self,
        agent_address: str,
        bridge_data: bytes
    ) -> Dict[str, Any]:
        """
        Execute a scheduled payment
        
        Args:
            agent_address: Agent contract address
            bridge_data: Encoded bridge transaction data from LI.FI
            
        Returns:
            Execution result
        """
        
        try:
            w3 = self.w3_instances["ethereum"]  # Should get from agent's chain
            
            agent = w3.eth.contract(
                address=Web3.to_checksum_address(agent_address),
                abi=self.agent_abi
            )
            
            # Build transaction
            tx = agent.functions.executePayment(bridge_data).build_transaction({
                'from': self.executor_account.address,
                'gas': 300_000,
                'gasPrice': w3.eth.gas_price,
                'nonce': w3.eth.get_transaction_count(self.executor_account.address)
            })
            
            # Sign and send
            signed_tx = w3.eth.account.sign_transaction(tx, self.executor_account.key)
            tx_hash = w3.eth.send_raw_transaction(signed_tx.rawTransaction)
            
            # Wait for receipt
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
            
            return {
                "success": receipt.status == 1,
                "transaction_hash": tx_hash.hex(),
                "gas_used": receipt.gasUsed
            }
            
        except Exception as e:
            logger.error(f"Error executing payment: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    # Additional methods for update, pause, unpause, deactivate...
    async def update_recipient(self, agent_address: str, new_ens: str, new_address: str):
        """Update agent recipient"""
        # Similar pattern to execute_payment
        pass
    
    async def update_payment_amount(self, agent_address: str, new_amount: int):
        """Update payment amount"""
        pass
    
    async def update_schedule(self, agent_address: str, frequency, day_of_execution):
        """Update payment schedule"""
        pass
    
    async def pause_agent(self, agent_address: str):
        """Pause agent"""
        pass
    
    async def unpause_agent(self, agent_address: str):
        """Unpause agent"""
        pass
    
    async def deactivate_agent(self, agent_address: str):
        """Deactivate agent"""
        pass
    
    # ABI definitions (simplified)
    def _get_factory_abi(self):
        """Get factory contract ABI"""
        return [
            {
                "inputs": [
                    {"name": "config", "type": "tuple"},
                    {"name": "initialFunding", "type": "uint256"}
                ],
                "name": "createAgent",
                "outputs": [{"name": "agentAddress", "type": "address"}],
                "stateMutability": "payable",
                "type": "function"
            },
            {
                "anonymous": False,
                "inputs": [
                    {"indexed": True, "name": "user", "type": "address"},
                    {"indexed": True, "name": "agentAddress", "type": "address"}
                ],
                "name": "AgentCreated",
                "type": "event"
            }
        ]
    
    def _get_agent_abi(self):
        """Get agent contract ABI"""
        return [
            {
                "inputs": [{"name": "bridgeData", "type": "bytes"}],
                "name": "executePayment",
                "outputs": [{"name": "success", "type": "bool"}],
                "stateMutability": "nonpayable",
                "type": "function"
            },
            {
                "inputs": [],
                "name": "getAgentStatus",
                "outputs": [
                    {"name": "balance", "type": "uint256"},
                    {"name": "nextExecution", "type": "uint256"},
                    {"name": "active", "type": "bool"},
                    {"name": "paused", "type": "bool"},
                    {"name": "executions", "type": "uint256"},
                    {"name": "paymentsRemaining", "type": "uint256"}
                ],
                "stateMutability": "view",
                "type": "function"
            }
        ]
    
    def _get_usdc_abi(self):
        """Get USDC contract ABI"""
        return [
            {
                "constant": True,
                "inputs": [{"name": "_owner", "type": "address"}],
                "name": "balanceOf",
                "outputs": [{"name": "balance", "type": "uint256"}],
                "type": "function"
            },
            {
                "constant": False,
                "inputs": [
                    {"name": "_spender", "type": "address"},
                    {"name": "_value", "type": "uint256"}
                ],
                "name": "approve",
                "outputs": [{"name": "", "type": "bool"}],
                "type": "function"
            }
        ]