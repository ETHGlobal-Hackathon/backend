"""
Custom tools for the AI agent to use
"""

import json
import logging
from typing import Dict, Any, Optional
from web3 import Web3
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


async def parse_payment_intent(llm, natural_language: str) -> Dict[str, Any]:
    """
    Use LLM to parse natural language into structured payment intent
    
    Args:
        llm: Language model instance
        natural_language: User's input text
        
    Returns:
        Parsed intent as dictionary
    """
    
    system_prompt = """You are a payment intent parser. Extract structured data from natural language payment requests.

Extract the following information:
- recipient_ens: ENS name of recipient (e.g., "alice.eth")
- amount: Payment amount in USDC (numeric)
- frequency: DAILY, WEEKLY, BIWEEKLY, or MONTHLY
- day_of_week: For weekly/biweekly - MONDAY, TUESDAY, etc.
- day_of_month: For monthly - 1-28
- source_chain: ethereum, arbitrum, base, polygon, or optimism
- destination_chain: ethereum, arbitrum, base, polygon, or optimism

Return ONLY valid JSON with these fields. No markdown, no explanation."""

    user_prompt = f"""Parse this payment request:

"{natural_language}"

Return JSON format:
{{
  "recipient_ens": "...",
  "amount": 50,
  "frequency": "WEEKLY",
  "day_of_week": "FRIDAY",
  "source_chain": "ethereum",
  "destination_chain": "base"
}}"""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt)
    ]
    
    try:
        # Invoke LLM
        response = await llm.ainvoke(messages)
        
        # Extract content
        content = response.content.strip()
        
        # Remove markdown code blocks if present
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
            content = content.strip()
        
        # Parse JSON
        parsed = json.loads(content)
        
        logger.info(f"LLM parsed intent: {parsed}")
        return parsed
        
    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error: {e}, Content: {content}")
        raise ValueError(f"Failed to parse LLM response as JSON: {e}")
    except Exception as e:
        logger.error(f"LLM invocation error: {e}")
        raise


async def resolve_ens(ens_name: str) -> Optional[str]:
    """
    Resolve ENS name to Ethereum address
    
    Args:
        ens_name: ENS name (e.g., "vitalik.eth")
        
    Returns:
        Resolved Ethereum address or None
    """
    
    try:
        # Connect to Ethereum mainnet
        w3 = Web3(Web3.HTTPProvider(settings.ETHEREUM_RPC_URL))
        
        # ENS resolution
        try:
            address = w3.ens.address(ens_name)
            logger.info(f"Resolved {ens_name} → {address}")
            return address
        except Exception as e:
            logger.warning(f"ENS resolution failed for {ens_name}: {e}")
            return None
            
    except Exception as e:
        logger.error(f"ENS resolution error: {e}")
        return None


async def check_usdc_balance(address: str, chain: str) -> float:
    """
    Check USDC balance for an address on a specific chain
    
    Args:
        address: Wallet address
        chain: Chain name (ethereum, arbitrum, base, polygon)
        
    Returns:
        USDC balance as float
    """
    
    try:
        # Get RPC URL for chain
        rpc_urls = {
            "ethereum": settings.ETHEREUM_RPC_URL,
            "arbitrum": settings.ARBITRUM_RPC_URL,
            "base": settings.BASE_RPC_URL,
            "polygon": settings.POLYGON_RPC_URL,
            "optimism": settings.OPTIMISM_RPC_URL
        }
        
        rpc_url = rpc_urls.get(chain.lower())
        if not rpc_url:
            raise ValueError(f"Unsupported chain: {chain}")
        
        # Get USDC address for chain
        usdc_addresses = {
            "ethereum": settings.USDC_ADDRESS_ETHEREUM,
            "arbitrum": settings.USDC_ADDRESS_ARBITRUM,
            "base": settings.USDC_ADDRESS_BASE,
            "polygon": settings.USDC_ADDRESS_POLYGON,
            "optimism": "0x0b2C639c533813f4Aa9D7837CAf62653d097Ff85"
        }
        
        usdc_address = usdc_addresses.get(chain.lower())
        if not usdc_address:
            raise ValueError(f"USDC address not configured for {chain}")
        
        # Connect to chain
        w3 = Web3(Web3.HTTPProvider(rpc_url))
        
        # USDC contract ABI (balanceOf function)
        usdc_abi = [
            {
                "constant": True,
                "inputs": [{"name": "_owner", "type": "address"}],
                "name": "balanceOf",
                "outputs": [{"name": "balance", "type": "uint256"}],
                "type": "function"
            }
        ]
        
        # Create contract instance
        usdc_contract = w3.eth.contract(
            address=Web3.to_checksum_address(usdc_address),
            abi=usdc_abi
        )
        
        # Get balance
        balance_wei = usdc_contract.functions.balanceOf(
            Web3.to_checksum_address(address)
        ).call()
        
        # Convert from 6 decimals to float
        balance = balance_wei / 1_000_000
        
        logger.info(f"USDC balance on {chain}: {balance}")
        return balance
        
    except Exception as e:
        logger.error(f"Error checking USDC balance: {e}")
        return 0.0


async def check_eth_balance(address: str, chain: str) -> float:
    """
    Check ETH/native token balance for gas
    
    Args:
        address: Wallet address
        chain: Chain name
        
    Returns:
        ETH balance as float
    """
    
    try:
        rpc_urls = {
            "ethereum": settings.ETHEREUM_RPC_URL,
            "arbitrum": settings.ARBITRUM_RPC_URL,
            "base": settings.BASE_RPC_URL,
            "polygon": settings.POLYGON_RPC_URL,
            "optimism": settings.OPTIMISM_RPC_URL
        }
        
        rpc_url = rpc_urls.get(chain.lower())
        if not rpc_url:
            raise ValueError(f"Unsupported chain: {chain}")
        
        w3 = Web3(Web3.HTTPProvider(rpc_url))
        
        balance_wei = w3.eth.get_balance(Web3.to_checksum_address(address))
        balance_eth = w3.from_wei(balance_wei, 'ether')
        
        logger.info(f"ETH balance on {chain}: {balance_eth}")
        return float(balance_eth)
        
    except Exception as e:
        logger.error(f"Error checking ETH balance: {e}")
        return 0.0


async def estimate_costs(
    amount: float,
    frequency: str,
    source_chain: str,
    destination_chain: str
) -> Dict[str, str]:
    """
    Estimate costs for deployment and recurring payments
    
    Args:
        amount: Payment amount in USDC
        frequency: Payment frequency
        source_chain: Source blockchain
        destination_chain: Destination blockchain
        
    Returns:
        Cost estimates dictionary
    """
    
    # Base gas costs (estimates)
    deployment_gas = 250_000
    same_chain_payment_gas = 80_000
    cross_chain_payment_gas = 150_000
    
    # Gas prices by chain (in gwei) - approximations
    gas_prices = {
        "ethereum": 30,
        "arbitrum": 0.1,
        "base": 0.05,
        "polygon": 50,
        "optimism": 0.05
    }
    
    gas_price_gwei = gas_prices.get(source_chain.lower(), 10)
    
    # Calculate deployment cost
    deployment_cost_eth = (deployment_gas * gas_price_gwei) / 1_000_000_000
    
    # Calculate per-payment cost
    is_cross_chain = source_chain.lower() != destination_chain.lower()
    payment_gas = cross_chain_payment_gas if is_cross_chain else same_chain_payment_gas
    payment_cost_eth = (payment_gas * gas_price_gwei) / 1_000_000_000
    
    # Bridge fee (approximately 0.1% for LI.FI)
    bridge_fee_usdc = (amount * 0.001) if is_cross_chain else 0
    
    # Calculate payments per month
    payments_per_month = {
        "DAILY": 30,
        "WEEKLY": 4,
        "BIWEEKLY": 2,
        "MONTHLY": 1
    }.get(frequency.upper(), 4)
    
    # Total monthly cost
    monthly_payment_cost_eth = payment_cost_eth * payments_per_month
    total_monthly_cost_eth = deployment_cost_eth + monthly_payment_cost_eth
    
    # Recommended funding (6 months)
    recommended_funding = amount * payments_per_month * 6
    
    return {
        "deployment_cost_eth": f"{deployment_cost_eth:.6f}",
        "gas_per_payment_eth": f"{payment_cost_eth:.6f}",
        "bridge_fee_usdc": f"{bridge_fee_usdc:.2f}" if is_cross_chain else "0.00",
        "monthly_cost_eth": f"{monthly_payment_cost_eth:.6f}",
        "total_estimated_cost_eth": f"{total_monthly_cost_eth:.6f}",
        "recommended_funding_usdc": f"{recommended_funding:.2f}"
    }