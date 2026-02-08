# """
# Main RemittanceAgent orchestrates the entire remittance workflow.
# Uses LLM for natural language understanding and coordinates with specialized tools.
# """

# # from typing import Dict, Any, List, Optional
# # from langchain_groq import ChatGroq
# # from langchain_openai import ChatOpenAI
# # from langchain_google_genai import ChatGoogleGenerativeAI
# # from langchain.prompts import ChatPromptTemplate
# # from langchain.output_parsers import PydanticOutputParser
# # from pydantic import BaseModel, Field
# # import logging
# # import json
# # import re
# # from datetime import datetime, timedelta

# # from agents.tools import (
# #     ENSTool,
# #     LiFiBridgeTool,
# #     CircleCCTPTool,
# #     Web3Tool
# # )
# from typing import Dict, Any, List, Optional
# from langchain_groq import ChatGroq
# from langchain_openai import ChatOpenAI
# from langchain_google_genai import ChatGoogleGenerativeAI
# from langchain_core.prompts import ChatPromptTemplate
# from langchain_core.output_parsers import PydanticOutputParser
# from pydantic import BaseModel, Field
# import logging
# import json
# import re
# from datetime import datetime, timedelta

# from agents.tools import (
#     ENSTool,
#     LiFiBridgeTool,
#     CircleCCTPTool,
#     Web3Tool
# )
# from config import Settings

# logger = logging.getLogger(__name__)


# class ParsedRemittanceIntent(BaseModel):
#     """Structured output from intent parsing"""
#     recipient: str = Field(description="Recipient address or ENS name")
#     recipient_type: str = Field(description="'ens' or 'address'")
#     amount: float = Field(description="Amount in USD")
#     frequency: str = Field(description="'once', 'daily', 'weekly', 'monthly'")
#     source_chain: str = Field(description="Source blockchain")
#     destination_chain: str = Field(description="Destination blockchain")
#     bridge_required: bool = Field(description="Whether cross-chain bridge is needed")
#     interval_seconds: Optional[int] = Field(description="Interval in seconds for recurring payments")
#     confidence: float = Field(description="Confidence score 0-1")


# class RemittanceAgent:
#     """
#     Main agent for processing remittance requests.
#     Handles NLP parsing, plan creation, and execution orchestration.
#     """
    
#     def __init__(self, settings: Settings):
#         self.settings = settings
        
#         # Initialize LLM
#         if settings.GROQ_API_KEY:
#             self.llm = ChatGroq(
#                 api_key=settings.GROQ_API_KEY,
#                 model=settings.DEFAULT_LLM_MODEL,
#                 temperature=settings.TEMPERATURE,
#                 max_tokens=settings.MAX_TOKENS
#             )
#         elif settings.OPENAI_API_KEY:
#             self.llm = ChatOpenAI(
#                 api_key=settings.OPENAI_API_KEY,
#                 model="gpt-4",
#                 temperature=settings.TEMPERATURE,
#                 max_tokens=settings.MAX_TOKENS
#             )
#         elif settings.GOOGLE_API_KEY:
#             self.llm = ChatGoogleGenerativeAI(
#                 api_key=settings.GOOGLE_API_KEY,
#                 model="gemini-2.5-flash-lite",
#                 temperature=settings.TEMPERATURE,
#                 max_tokens=settings.MAX_TOKENS
#             )
#         else:
#             raise ValueError("No LLM API key configured")
        
#         # Initialize tools
#         self.ens_tool = ENSTool(settings)
#         self.lifi_tool = LiFiBridgeTool(settings)
#         self.cctp_tool = CircleCCTPTool(settings)
#         self.web3_tool = Web3Tool(settings)
        
#         logger.info("✅ RemittanceAgent initialized")
    
#     async def parse_intent(
#         self,
#         user_input: str,
#         user_address: str,
#         source_chain: Optional[str] = None
#     ) -> Dict[str, Any]:
#         """
#         Parse natural language input into structured remittance intent.
        
#         Args:
#             user_input: Natural language description
#             user_address: Sender's wallet address
#             source_chain: Optional source chain (will be detected if not provided)
        
#         Returns:
#             Parsed intent dictionary
#         """
#         logger.info(f"Parsing intent from input: {user_input}")
        
#         # Create parser
#         parser = PydanticOutputParser(pydantic_object=ParsedRemittanceIntent)
        
#         # Create prompt
#         prompt = ChatPromptTemplate.from_messages([
#             ("system", """You are an expert AI agent for processing cross-chain remittance requests.
# Your job is to parse natural language inputs into structured remittance intents.

# Supported chains: ethereum, base, polygon, arbitrum, optimism
# Valid frequencies: once, daily, weekly, monthly

# Extract these details:
# 1. Recipient (ENS name or Ethereum address)
# 2. Amount in USD
# 3. Frequency (once, daily, weekly, monthly)
# 4. Source chain (if not mentioned, use 'ethereum' as default)
# 5. Destination chain (if not mentioned, infer from recipient or use same as source)
# 6. Whether cross-chain bridging is needed

# Be smart about inferring details:
# - If user says "every Friday", that's weekly
# - If user says "monthly", calculate interval as ~30 days
# - If recipient is on Base network, destination is 'base'
# - If bridging is mentioned or chains differ, bridge_required = true

# {format_instructions}

# Respond ONLY with the JSON object, no additional text."""),
#             ("user", """Parse this remittance request:

# User input: {user_input}
# Sender address: {user_address}
# Source chain hint: {source_chain}

# Extract the structured intent.""")
#         ])
        
#         # Format prompt
#         formatted_prompt = prompt.format_messages(
#             format_instructions=parser.get_format_instructions(),
#             user_input=user_input,
#             user_address=user_address,
#             source_chain=source_chain or "not specified"
#         )
        
#         # Get LLM response
#         response = await self.llm.ainvoke(formatted_prompt)
        
#         # Parse response
#         try:
#             parsed = parser.parse(response.content)
#             result = parsed.model_dump()
            
#             # Calculate interval_seconds based on frequency
#             if result["frequency"] == "daily":
#                 result["interval_seconds"] = 86400
#             elif result["frequency"] == "weekly":
#                 result["interval_seconds"] = 604800
#             elif result["frequency"] == "monthly":
#                 result["interval_seconds"] = 2592000  # ~30 days
#             else:
#                 result["interval_seconds"] = None
            
#             # Resolve ENS if needed
#             if result["recipient_type"] == "ens":
#                 logger.info(f"Resolving ENS name: {result['recipient']}")
#                 resolved = await self.ens_tool.resolve_ens(result["recipient"])
#                 if resolved:
#                     result["recipient_address"] = resolved
#                 else:
#                     raise ValueError(f"Could not resolve ENS name: {result['recipient']}")
#             else:
#                 result["recipient_address"] = result["recipient"]
            
#             logger.info(f"✅ Intent parsed successfully: {result}")
#             return result
            
#         except Exception as e:
#             logger.error(f"Error parsing LLM response: {str(e)}")
#             logger.error(f"Response content: {response.content}")
#             raise
    
#     async def create_execution_plan(
#         self,
#         intent: Dict[str, Any],
#         user_address: str
#     ) -> Dict[str, Any]:
#         """
#         Create detailed execution plan from parsed intent.
        
#         Args:
#             intent: Parsed remittance intent
#             user_address: Sender's wallet address
        
#         Returns:
#             Execution plan with steps and cost estimates
#         """
#         logger.info(f"Creating execution plan for {intent['recipient']}")
        
#         steps = []
#         estimated_fees = {
#             "gas": 0.0,
#             "bridge": 0.0,
#             "protocol": 0.0,
#             "total": 0.0
#         }
        
#         # Step 1: Token approval (if needed)
#         steps.append({
#             "step": 1,
#             "action": "approve_usdc",
#             "description": f"Approve USDC spending on {intent['source_chain']}",
#             "contract": self.settings.USDC_ADDRESSES[intent['source_chain']],
#             "estimated_gas": 0.001  # ~50k gas
#         })
#         estimated_fees["gas"] += 0.001
        
#         # Step 2: Create agent contract (if recurring)
#         if intent["frequency"] != "once":
#             steps.append({
#                 "step": 2,
#                 "action": "create_agent",
#                 "description": "Deploy autonomous agent contract",
#                 "contract": self.settings.AGENT_FACTORY_ADDRESS,
#                 "estimated_gas": 0.005  # ~250k gas
#             })
#             estimated_fees["gas"] += 0.005
        
#         # Step 3: Bridge (if cross-chain)
#         if intent["bridge_required"]:
#             # Get bridge quote from LI.FI
#             bridge_quote = await self.lifi_tool.get_quote(
#                 from_chain=intent["source_chain"],
#                 to_chain=intent["destination_chain"],
#                 from_token=self.settings.USDC_ADDRESSES[intent["source_chain"]],
#                 to_token=self.settings.USDC_ADDRESSES[intent["destination_chain"]],
#                 amount=intent["amount"]
#             )
            
#             steps.append({
#                 "step": len(steps) + 1,
#                 "action": "bridge_tokens",
#                 "description": f"Bridge USDC from {intent['source_chain']} to {intent['destination_chain']}",
#                 "provider": "LI.FI",
#                 "route": bridge_quote.get("route", "unknown"),
#                 "estimated_time": bridge_quote.get("estimate", {}).get("executionDuration", 300)
#             })
            
#             bridge_fee = bridge_quote.get("estimate", {}).get("gasCosts", [{}])[0].get("amountUSD", 0)
#             estimated_fees["bridge"] = float(bridge_fee)
        
#         # Step 4: Create remittance plan
#         steps.append({
#             "step": len(steps) + 1,
#             "action": "create_plan",
#             "description": f"Create {'recurring' if intent['frequency'] != 'once' else 'one-time'} remittance plan",
#             "contract": self.settings.REMITTANCE_VAULT_ADDRESS,
#             "recipient": intent["recipient_address"],
#             "amount": intent["amount"],
#             "frequency": intent["frequency"],
#             "estimated_gas": 0.003
#         })
#         estimated_fees["gas"] += 0.003
        
#         # Step 5: Initial execution (if one-time) or schedule (if recurring)
#         if intent["frequency"] == "once":
#             steps.append({
#                 "step": len(steps) + 1,
#                 "action": "execute_transfer",
#                 "description": "Execute one-time transfer",
#                 "estimated_gas": 0.002
#             })
#             estimated_fees["gas"] += 0.002
#         else:
#             steps.append({
#                 "step": len(steps) + 1,
#                 "action": "schedule_execution",
#                 "description": f"Schedule {intent['frequency']} execution",
#                 "interval": intent["interval_seconds"],
#                 "next_execution": datetime.utcnow() + timedelta(seconds=intent["interval_seconds"])
#             })
        
#         # Calculate total
#         estimated_fees["total"] = sum(estimated_fees.values())
        
#         # Estimate total time
#         total_time_seconds = sum(
#             step.get("estimated_time", 15) for step in steps
#         )
#         estimated_time = f"{total_time_seconds // 60} minutes" if total_time_seconds > 60 else f"{total_time_seconds} seconds"
        
#         return {
#             "steps": steps,
#             "estimated_fees": estimated_fees,
#             "estimated_time": estimated_time,
#             "requires_approval": True,
#             "total_steps": len(steps)
#         }
    
#     async def execute_plan(
#         self,
#         plan_id: str,
#         user_address: str,
#         signature: str
#     ) -> Dict[str, Any]:
#         """Execute a remittance plan (placeholder - implement with actual contract calls)"""
#         logger.info(f"Executing plan {plan_id}")
#         # TODO: Implement actual contract interaction
#         return {
#             "transaction_hash": "0x" + "0" * 64,
#             "agent_address": "0x" + "0" * 40,
#             "status": "pending"
#         }
    
#     async def get_plan_status(self, plan_id: str) -> Optional[Dict[str, Any]]:
#         """Get status of a remittance plan (placeholder)"""
#         # TODO: Implement actual contract query
#         return None
    
#     async def get_user_plans(self, user_address: str) -> List[Dict[str, Any]]:
#         """Get all plans for a user (placeholder)"""
#         # TODO: Implement actual contract query
#         return []
    
#     async def cancel_plan(
#         self,
#         plan_id: str,
#         user_address: str,
#         signature: str
#     ) -> Dict[str, Any]:
#         """Cancel a recurring plan (placeholder)"""
#         logger.info(f"Cancelling plan {plan_id}")
#         # TODO: Implement actual contract interaction
#         return {
#             "transaction_hash": "0x" + "0" * 64
#         }
    
#     async def estimate_transfer_fees(
#         self,
#         source_chain: str,
#         destination_chain: str,
#         amount: float
#     ) -> Dict[str, Any]:
#         """Estimate fees for a transfer"""
#         if source_chain == destination_chain:
#             return {
#                 "fees": {"gas": 0.002, "bridge": 0, "total": 0.002},
#                 "time": "30 seconds",
#                 "route": "direct"
#             }
        
#         # Get bridge quote
#         quote = await self.lifi_tool.get_quote(
#             from_chain=source_chain,
#             to_chain=destination_chain,
#             from_token=self.settings.USDC_ADDRESSES[source_chain],
#             to_token=self.settings.USDC_ADDRESSES[destination_chain],
#             amount=amount
#         )
        
#         return {
#             "fees": {
#                 "gas": 0.002,
#                 "bridge": float(quote.get("estimate", {}).get("gasCosts", [{}])[0].get("amountUSD", 0)),
#                 "total": 0.002 + float(quote.get("estimate", {}).get("gasCosts", [{}])[0].get("amountUSD", 0))
#             },
#             "time": f"{quote.get('estimate', {}).get('executionDuration', 300) // 60} minutes",
#             "route": quote.get("route", "unknown")
#         }

"""
Main RemittanceAgent orchestrates the entire remittance workflow.
Uses LLM for natural language understanding and coordinates with specialized tools.
Minimal version without LangChain dependencies.
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
import logging
import json
import re
from datetime import datetime, timedelta
import aiohttp

from app.agents.tools import (
    parse_payment_intent,
    resolve_ens,
    check_usdc_balance,
    check_eth_balance,
    estimate_costs
)
from app.core.config import settings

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
    interval_seconds: Optional[int] = Field(default=None, description="Interval in seconds for recurring payments")
    confidence: float = Field(default=0.95, description="Confidence score 0-1")


class RemittanceAgent:
    """
    Main agent for processing remittance requests.
    Handles NLP parsing, plan creation, and execution orchestration.
    """
    
    def __init__(self):
        """Initialize RemittanceAgent with settings"""
        self.settings = settings
        logger.info("✅ RemittanceAgent initialized")
    
    async def _call_llm(self, prompt: str) -> str:
        """
        Call LLM API directly using HTTP
        Supports: Gemini (Google), Groq, OpenAI
        """
        
        if self.settings.GOOGLE_API_KEY:
            # Use Google Gemini 2.0 Flash
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp:generateContent?key={self.settings.GOOGLE_API_KEY}"
            headers = {"Content-Type": "application/json"}
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.1,
                    "topK": 40,
                    "topP": 0.95,
                    "maxOutputTokens": 2048,
                }
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=headers) as response:
                    if response.status != 200:
                        error = await response.text()
                        raise Exception(f"Gemini API error: {error}")
                    
                    data = await response.json()
                    return data["candidates"][0]["content"]["parts"][0]["text"]
        
        elif self.settings.GROQ_API_KEY:
            # Use Groq
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.settings.GROQ_API_KEY}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": "llama-3.1-70b-versatile",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
                "max_tokens": 2048
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=headers) as response:
                    if response.status != 200:
                        error = await response.text()
                        raise Exception(f"Groq API error: {error}")
                    
                    data = await response.json()
                    return data["choices"][0]["message"]["content"]
        
        elif self.settings.OPENAI_API_KEY:
            # Use OpenAI
            url = "https://api.openai.com/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.settings.OPENAI_API_KEY}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": "gpt-4",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
                "max_tokens": 2048
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=headers) as response:
                    if response.status != 200:
                        error = await response.text()
                        raise Exception(f"OpenAI API error: {error}")
                    
                    data = await response.json()
                    return data["choices"][0]["message"]["content"]
        
        else:
            raise ValueError("No LLM API key configured. Set GOOGLE_API_KEY, GROQ_API_KEY, or OPENAI_API_KEY")
    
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
            Parsed intent dictionary with validation and cost estimates
        """
        logger.info(f"Parsing intent from input: {user_input}")
        
        # Create prompt for LLM
        prompt = f"""You are an expert AI agent for processing cross-chain remittance requests.
Parse this natural language input into a structured JSON object.

Supported chains: ethereum, base, polygon, arbitrum, optimism
Valid frequencies: once, daily, weekly, monthly

Extract these details:
1. Recipient (ENS name or Ethereum address)
2. Amount in USD
3. Frequency (once, daily, weekly, monthly)
4. Source chain (if not mentioned, use 'ethereum')
5. Destination chain (if not mentioned, use same as source)
6. Whether cross-chain bridging is needed

Be smart about inferring details:
- If user says "every Friday", that's weekly
- If user says "monthly", that's monthly
- If recipient is on Base network, destination is 'base'
- If chains differ, bridge_required = true
- If recipient looks like ENS (ends with .eth), recipient_type = "ens"
- If recipient is 0x address, recipient_type = "address"

User input: "{user_input}"
Sender address: {user_address}
Source chain hint: {source_chain or "not specified"}

Respond with ONLY a JSON object in this exact format (no markdown, no extra text):
{{
  "recipient": "address or ENS name",
  "recipient_type": "ens" or "address",
  "amount": 50.0,
  "frequency": "once/daily/weekly/monthly",
  "source_chain": "ethereum",
  "destination_chain": "base",
  "bridge_required": true,
  "confidence": 0.95
}}"""

        try:
            # Get LLM response
            response = await self._call_llm(prompt)
            
            # Clean response (remove markdown if present)
            response = response.strip()
            if response.startswith("```json"):
                response = response[7:]
            if response.startswith("```"):
                response = response[3:]
            if response.endswith("```"):
                response = response[:-3]
            response = response.strip()
            
            # Parse JSON
            parsed_data = json.loads(response)
            
            # Validate with Pydantic
            parsed = ParsedRemittanceIntent(**parsed_data)
            result = parsed.model_dump()
            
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
                resolved = await resolve_ens(result["recipient"])
                if resolved:
                    result["recipient_address"] = resolved
                    logger.info(f"✅ ENS resolved to: {resolved}")
                else:
                    raise ValueError(f"Could not resolve ENS name: {result['recipient']}")
            else:
                result["recipient_address"] = result["recipient"]
            
            # Check user balances
            source_chain_name = result["source_chain"]
            
            usdc_balance = await check_usdc_balance(user_address, source_chain_name)
            eth_balance = await check_eth_balance(user_address, source_chain_name)
            
            # Estimate costs
            cost_estimate = await estimate_costs(
                amount=result["amount"],
                frequency=result["frequency"],
                source_chain=source_chain_name,
                destination_chain=result["destination_chain"]
            )
            
            # Build response
            response_data = {
                "success": True,
                "parsed": {
                    "recipient_ens": result["recipient"] if result["recipient_type"] == "ens" else "",
                    "recipient_address": result["recipient_address"],
                    "amount_usdc": result["amount"],
                    "frequency": result["frequency"].upper(),
                    "day_of_execution": self._calculate_day_of_execution(result["frequency"]),
                    "source_chain": source_chain_name,
                    "destination_chain": result["destination_chain"],
                    "requires_bridge": result["bridge_required"],
                    "interval_seconds": result["interval_seconds"],
                    "ens_node": "0x" + "0" * 64,  # TODO: Calculate actual ENS node
                    "source_chain_id": self._get_chain_id(source_chain_name),
                    "destination_chain_id": self._get_chain_id(result["destination_chain"]),
                    "start_date": datetime.utcnow().isoformat()
                },
                "estimates": {
                    "deployment_cost_eth": cost_estimate["deployment_cost_eth"],
                    "gas_per_payment_eth": cost_estimate["gas_per_payment_eth"],
                    "bridge_fee_usdc": cost_estimate["bridge_fee_usdc"],
                    "total_estimated_cost_eth": cost_estimate.get("monthly_cost_eth", "0.000"),
                    "recommended_funding_usdc": cost_estimate["recommended_funding_usdc"],
                    "note": "Circle CCTP has no bridge fees - only gas costs!" if result["bridge_required"] else None
                },
                "validation": {
                    "ens_valid": result["recipient_type"] == "ens" and result.get("recipient_address") is not None,
                    "ens_resolved_address": result.get("recipient_address") if result["recipient_type"] == "ens" else None,
                    "user_has_usdc": usdc_balance > 0,
                    "user_usdc_balance": str(usdc_balance),
                    "user_has_eth": eth_balance > 0,
                    "user_eth_balance": str(eth_balance),
                    "sufficient_balance": usdc_balance >= result["amount"],
                    "warnings": self._generate_warnings(usdc_balance, eth_balance, result["amount"], cost_estimate)
                },
                "error": None
            }
            
            logger.info(f"✅ Intent parsed successfully: {result}")
            return response_data
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM JSON response: {str(e)}")
            logger.error(f"Raw response: {response}")
            return {
                "success": False,
                "parsed": None,
                "estimates": None,
                "validation": None,
                "error": f"Failed to parse LLM response: {str(e)}"
            }
        except Exception as e:
            logger.error(f"Error parsing intent: {str(e)}", exc_info=True)
            return {
                "success": False,
                "parsed": None,
                "estimates": None,
                "validation": None,
                "error": str(e)
            }
    
    def _calculate_day_of_execution(self, frequency: str) -> int:
        """
        Calculate day of execution based on frequency
        
        Returns:
            For WEEKLY: day of week (0=Sunday, 6=Saturday)
            For MONTHLY: day of month (1-28)
            For others: 0
        """
        if frequency == "weekly":
            # Default to Friday (5)
            return 5
        elif frequency == "monthly":
            # Default to 1st of month
            return 1
        else:
            return 0
    
    def _get_chain_id(self, chain_name: str) -> int:
        """Get chain ID from chain name"""
        chain_ids = {
            "ethereum": 1,
            "base": 8453,
            "polygon": 137,
            "arbitrum": 42161,
            "optimism": 10,
            "avalanche": 43114
        }
        return chain_ids.get(chain_name.lower(), 1)
    
    def _generate_warnings(
        self,
        usdc_balance: float,
        eth_balance: float,
        amount: float,
        cost_estimate: Dict[str, str]
    ) -> List[str]:
        """Generate warnings about balances and costs"""
        warnings = []
        
        if usdc_balance < amount:
            warnings.append(f"Insufficient USDC balance. You have {usdc_balance} USDC but need {amount} USDC")
        
        recommended_funding = float(cost_estimate.get("recommended_funding_usdc", "0"))
        if usdc_balance < recommended_funding:
            warnings.append(f"Recommended to have at least {recommended_funding} USDC for recurring payments")
        
        deployment_cost = float(cost_estimate.get("deployment_cost_eth", "0"))
        if eth_balance < deployment_cost:
            warnings.append(f"Insufficient ETH for gas. You need at least {deployment_cost} ETH for deployment")
        
        return warnings
    
    async def process_intent(
        self,
        natural_language: str,
        user_address: str
    ) -> Dict[str, Any]:
        """
        Complete intent processing workflow
        Alias for parse_intent for backward compatibility
        """
        return await self.parse_intent(natural_language, user_address)
    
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
        logger.info(f"Creating execution plan for {intent.get('recipient', 'unknown')}")
        
        steps = []
        estimated_fees = {
            "gas": 0.0,
            "bridge": 0.0,
            "protocol": 0.0,
            "total": 0.0
        }
        
        frequency = intent.get("frequency", "once")
        source_chain = intent.get("source_chain", "ethereum")
        destination_chain = intent.get("destination_chain", "ethereum")
        amount = intent.get("amount", 0)
        bridge_required = intent.get("bridge_required", False)
        
        # Step 1: Create agent contract (if recurring or if user doesn't have one)
        if frequency != "once":
            steps.append({
                "step": 1,
                "action": "create_agent",
                "description": "Deploy autonomous agent contract",
                "estimated_gas": 0.005  # ~250k gas
            })
            estimated_fees["gas"] += 0.005
        
        # Step 2: Approve USDC to vault
        steps.append({
            "step": len(steps) + 1,
            "action": "approve_usdc",
            "description": f"Approve USDC spending to vault on {source_chain}",
            "estimated_gas": 0.001  # ~50k gas
        })
        estimated_fees["gas"] += 0.001
        
        # Step 3: Create plan in vault
        steps.append({
            "step": len(steps) + 1,
            "action": "create_plan",
            "description": f"Create {'recurring' if frequency != 'once' else 'one-time'} payment plan",
            "amount": amount,
            "frequency": frequency,
            "estimated_gas": 0.003  # ~150k gas
        })
        estimated_fees["gas"] += 0.003
        
        # Step 4: Bridge setup (if cross-chain)
        if bridge_required:
            steps.append({
                "step": len(steps) + 1,
                "action": "configure_bridge",
                "description": f"Configure Circle CCTP bridge from {source_chain} to {destination_chain}",
                "provider": "Circle CCTP",
                "estimated_time": 900,  # 15 minutes
                "note": "No bridge fees with Circle CCTP!"
            })
            estimated_fees["bridge"] = 0.0  # Circle CCTP is feeless
        
        # Step 5: Initial execution (if one-time) or schedule (if recurring)
        if frequency == "once":
            steps.append({
                "step": len(steps) + 1,
                "action": "execute_transfer",
                "description": "Execute immediate one-time transfer",
                "estimated_gas": 0.002
            })
            estimated_fees["gas"] += 0.002
        else:
            steps.append({
                "step": len(steps) + 1,
                "action": "schedule_execution",
                "description": f"Schedule {frequency} automatic execution",
                "interval": intent.get("interval_seconds", 86400),
                "next_execution": (datetime.utcnow() + timedelta(seconds=intent.get("interval_seconds", 86400))).isoformat()
            })
        
        # Calculate total
        estimated_fees["total"] = sum(estimated_fees.values())
        
        # Estimate total time
        total_time_seconds = sum(
            step.get("estimated_time", 30) for step in steps
        )
        estimated_time = f"{total_time_seconds // 60} minutes" if total_time_seconds > 60 else f"{total_time_seconds} seconds"
        
        return {
            "steps": steps,
            "estimated_fees": estimated_fees,
            "estimated_time": estimated_time,
            "requires_approval": True,
            "total_steps": len(steps)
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
        
        # Cross-chain with Circle CCTP
        return {
            "fees": {
                "gas": 0.003,  # Slightly higher for cross-chain
                "bridge": 0.0,  # Circle CCTP is feeless
                "total": 0.003
            },
            "time": "15 minutes",  # Circle CCTP attestation time
            "route": "Circle CCTP"
        }