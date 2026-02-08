"""
Main RemittanceAgent orchestrates the entire remittance workflow.
Uses LLM for natural language understanding and coordinates with specialized tools.
"""

from typing import Dict, Any, List, Optional
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
import logging
import json
import re
from datetime import datetime, timedelta

from agents.tools import (
    ENSTool,
    LiFiBridgeTool,
    CircleCCTPTool,
    Web3Tool
)
from config import Settings

logger = logging.getLogger(__name__)


class ParsedRemittanceIntent(BaseModel):
    """Structured output from intent parsing"""
    recipient: str = Field(description="Recipient address or ENS name")
    recipient_type: str = Field(description="'ens' or 'address'")
    amount: float = Field(description="Amount in USD")
    frequency: str = Field(description="'once', 'daily', 'weekly', 'monthly'")
    source_chain: str = Field(description="Source blockchain")
    destination_chain: str = Field(description="Destination blockchain")
    bridge_required: bool = Field(description="Whether cross-chain bridge is needed")
    interval_seconds: Optional[int] = Field(description="Interval in seconds for recurring payments")
    confidence: float = Field(description="Confidence score 0-1")


class RemittanceAgent:
    """
    Main agent for processing remittance requests.
    Handles NLP parsing, plan creation, and execution orchestration.
    """
    
    def __init__(self, settings: Settings):
        self.settings = settings
        
        # Initialize LLM
        if settings.GROQ_API_KEY:
            self.llm = ChatGroq(
                api_key=settings.GROQ_API_KEY,
                model=settings.DEFAULT_LLM_MODEL,
                temperature=settings.TEMPERATURE,
                max_tokens=settings.MAX_TOKENS
            )
        elif settings.OPENAI_API_KEY:
            self.llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                model="gpt-4",
                temperature=settings.TEMPERATURE,
                max_tokens=settings.MAX_TOKENS
            )
        elif settings.GEMINI_API_KEY:
            self.llm = ChatOpenAI(
                api_key=settings.GEMINI_API_KEY,
                model="gemini-2.0-flash-exp",
                temperature=settings.TEMPERATURE,
                max_tokens=settings.MAX_TOKENS
            )
        else:
            raise ValueError("No LLM API key configured")
        
        # Initialize tools
        self.ens_tool = ENSTool(settings)
        self.lifi_tool = LiFiBridgeTool(settings)
        self.cctp_tool = CircleCCTPTool(settings)
        self.web3_tool = Web3Tool(settings)
        
        logger.info("✅ RemittanceAgent initialized")
    
    async def parse_intent(
        self,
        user_input: str,
        user_address: str,
        source_chain: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Parse natural language input into structured remittance intent.
        
        Args:
            user_input: Natural language description
            user_address: Sender's wallet address
            source_chain: Optional source chain (will be detected if not provided)
        
        Returns:
            Parsed intent dictionary
        """
        logger.info(f"Parsing intent from input: {user_input}")
        
        # Create parser
        parser = PydanticOutputParser(pydantic_object=ParsedRemittanceIntent)
        
        # Create prompt
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert AI agent for processing cross-chain remittance requests.
Your job is to parse natural language inputs into structured remittance intents.

Supported chains: ethereum, base, polygon, arbitrum, optimism
Valid frequencies: once, daily, weekly, monthly

Extract these details:
1. Recipient (ENS name or Ethereum address)
2. Amount in USD
3. Frequency (once, daily, weekly, monthly)
4. Source chain (if not mentioned, use 'ethereum' as default)
5. Destination chain (if not mentioned, infer from recipient or use same as source)
6. Whether cross-chain bridging is needed

Be smart about inferring details:
- If user says "every Friday", that's weekly
- If user says "monthly", calculate interval as ~30 days
- If recipient is on Base network, destination is 'base'
- If bridging is mentioned or chains differ, bridge_required = true

{format_instructions}

Respond ONLY with the JSON object, no additional text."""),
            ("user", """Parse this remittance request:

User input: {user_input}
Sender address: {user_address}
Source chain hint: {source_chain}

Extract the structured intent.""")
        ])
        
        # Format prompt
        formatted_prompt = prompt.format_messages(
            format_instructions=parser.get_format_instructions(),
            user_input=user_input,
            user_address=user_address,
            source_chain=source_chain or "not specified"
        )
        
        # Get LLM response
        response = await self.llm.ainvoke(formatted_prompt)
        
        # Parse response
        try:
            parsed = parser.parse(response.content)
            result = parsed.dict()
            
            # Calculate interval_seconds based on frequency
            if result["frequency"] == "daily":
                result["interval_seconds"] = 86400
            elif result["frequency"] == "weekly":
                result["interval_seconds"] = 604800
            elif result["frequency"] == "monthly":
                result["interval_seconds"] = 2592000  # ~30 days
            else:
                result["interval_seconds"] = None
            
            # Resolve ENS if needed
            if result["recipient_type"] == "ens":
                logger.info(f"Resolving ENS name: {result['recipient']}")
                resolved = await self.ens_tool.resolve_ens(result["recipient"])
                if resolved:
                    result["recipient_address"] = resolved
                else:
                    raise ValueError(f"Could not resolve ENS name: {result['recipient']}")
            else:
                result["recipient_address"] = result["recipient"]
            
            logger.info(f"✅ Intent parsed successfully: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Error parsing LLM response: {str(e)}")
            logger.error(f"Response content: {response.content}")
            raise
    
    async def create_execution_plan(
        self,
        intent: Dict[str, Any],
        user_address: str
    ) -> Dict[str, Any]:
        """
        Create detailed execution plan from parsed intent.
        
        Args:
            intent: Parsed remittance intent
            user_address: Sender's wallet address
        
        Returns:
            Execution plan with steps and cost estimates
        """
        logger.info(f"Creating execution plan for {intent['recipient']}")
        
        steps = []
        estimated_fees = {
            "gas": 0.0,
            "bridge": 0.0,
            "protocol": 0.0,
            "total": 0.0
        }
        
        # Step 1: Token approval (if needed)
        steps.append({
            "step": 1,
            "action": "approve_usdc",
            "description": f"Approve USDC spending on {intent['source_chain']}",
            "contract": self.settings.USDC_ADDRESSES[intent['source_chain']],
            "estimated_gas": 0.001  # ~50k gas
        })
        estimated_fees["gas"] += 0.001
        
        # Step 2: Create agent contract (if recurring)
        if intent["frequency"] != "once":
            steps.append({
                "step": 2,
                "action": "create_agent",
                "description": "Deploy autonomous agent contract",
                "contract": self.settings.AGENT_FACTORY_ADDRESS,
                "estimated_gas": 0.005  # ~250k gas
            })
            estimated_fees["gas"] += 0.005
        
        # Step 3: Bridge (if cross-chain)
        if intent["bridge_required"]:
            # Get bridge quote from LI.FI
            bridge_quote = await self.lifi_tool.get_quote(
                from_chain=intent["source_chain"],
                to_chain=intent["destination_chain"],
                from_token=self.settings.USDC_ADDRESSES[intent["source_chain"]],
                to_token=self.settings.USDC_ADDRESSES[intent["destination_chain"]],
                amount=intent["amount"]
            )
            
            steps.append({
                "step": len(steps) + 1,
                "action": "bridge_tokens",
                "description": f"Bridge USDC from {intent['source_chain']} to {intent['destination_chain']}",
                "provider": "LI.FI",
                "route": bridge_quote.get("route", "unknown"),
                "estimated_time": bridge_quote.get("estimate", {}).get("executionDuration", 300)
            })
            
            bridge_fee = bridge_quote.get("estimate", {}).get("gasCosts", [{}])[0].get("amountUSD", 0)
            estimated_fees["bridge"] = float(bridge_fee)
        
        # Step 4: Create remittance plan
        steps.append({
            "step": len(steps) + 1,
            "action": "create_plan",
            "description": f"Create {'recurring' if intent['frequency'] != 'once' else 'one-time'} remittance plan",
            "contract": self.settings.REMITTANCE_VAULT_ADDRESS,
            "recipient": intent["recipient_address"],
            "amount": intent["amount"],
            "frequency": intent["frequency"],
            "estimated_gas": 0.003
        })
        estimated_fees["gas"] += 0.003
        
        # Step 5: Initial execution (if one-time) or schedule (if recurring)
        if intent["frequency"] == "once":
            steps.append({
                "step": len(steps) + 1,
                "action": "execute_transfer",
                "description": "Execute one-time transfer",
                "estimated_gas": 0.002
            })
            estimated_fees["gas"] += 0.002
        else:
            steps.append({
                "step": len(steps) + 1,
                "action": "schedule_execution",
                "description": f"Schedule {intent['frequency']} execution",
                "interval": intent["interval_seconds"],
                "next_execution": datetime.utcnow() + timedelta(seconds=intent["interval_seconds"])
            })
        
        # Calculate total
        estimated_fees["total"] = sum(estimated_fees.values())
        
        # Estimate total time
        total_time_seconds = sum(
            step.get("estimated_time", 15) for step in steps
        )
        estimated_time = f"{total_time_seconds // 60} minutes" if total_time_seconds > 60 else f"{total_time_seconds} seconds"
        
        return {
            "steps": steps,
            "estimated_fees": estimated_fees,
            "estimated_time": estimated_time,
            "requires_approval": True,
            "total_steps": len(steps)
        }
    
    async def execute_plan(
        self,
        plan_id: str,
        user_address: str,
        signature: str
    ) -> Dict[str, Any]:
        """Execute a remittance plan (placeholder - implement with actual contract calls)"""
        logger.info(f"Executing plan {plan_id}")
        # TODO: Implement actual contract interaction
        return {
            "transaction_hash": "0x" + "0" * 64,
            "agent_address": "0x" + "0" * 40,
            "status": "pending"
        }
    
    async def get_plan_status(self, plan_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a remittance plan (placeholder)"""
        # TODO: Implement actual contract query
        return None
    
    async def get_user_plans(self, user_address: str) -> List[Dict[str, Any]]:
        """Get all plans for a user (placeholder)"""
        # TODO: Implement actual contract query
        return []
    
    async def cancel_plan(
        self,
        plan_id: str,
        user_address: str,
        signature: str
    ) -> Dict[str, Any]:
        """Cancel a recurring plan (placeholder)"""
        logger.info(f"Cancelling plan {plan_id}")
        # TODO: Implement actual contract interaction
        return {
            "transaction_hash": "0x" + "0" * 64
        }
    
    async def estimate_transfer_fees(
        self,
        source_chain: str,
        destination_chain: str,
        amount: float
    ) -> Dict[str, Any]:
        """Estimate fees for a transfer"""
        if source_chain == destination_chain:
            return {
                "fees": {"gas": 0.002, "bridge": 0, "total": 0.002},
                "time": "30 seconds",
                "route": "direct"
            }
        
        # Get bridge quote
        quote = await self.lifi_tool.get_quote(
            from_chain=source_chain,
            to_chain=destination_chain,
            from_token=self.settings.USDC_ADDRESSES[source_chain],
            to_token=self.settings.USDC_ADDRESSES[destination_chain],
            amount=amount
        )
        
        return {
            "fees": {
                "gas": 0.002,
                "bridge": float(quote.get("estimate", {}).get("gasCosts", [{}])[0].get("amountUSD", 0)),
                "total": 0.002 + float(quote.get("estimate", {}).get("gasCosts", [{}])[0].get("amountUSD", 0))
            },
            "time": f"{quote.get('estimate', {}).get('executionDuration', 300) // 60} minutes",
            "route": quote.get("route", "unknown")
        }
