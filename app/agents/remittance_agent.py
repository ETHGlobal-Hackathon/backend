"""
Main AI agent for parsing natural language and orchestrating remittances
Uses LangGraph for state management
"""

from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from decimal import Decimal
import logging

from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import settings
from app.agents.tools import (
    parse_payment_intent,
    resolve_ens,
    check_usdc_balance,
    check_eth_balance,
    estimate_costs
)
from app.models.schemas import FrequencyType, ChainName

logger = logging.getLogger(__name__)


class RemittanceState(dict):
    """State for remittance agent workflow"""
    
    # Input
    natural_language: str
    user_address: str
    
    # Parsing
    parsed_intent: Optional[Dict[str, Any]]
    validation_errors: list
    
    # ENS Resolution
    resolved_addresses: Dict[str, str]
    
    # Validation
    user_usdc_balance: Optional[str]
    user_eth_balance: Optional[str]
    
    # Cost Estimation
    cost_estimates: Optional[Dict[str, Any]]
    
    # Final Result
    success: bool
    error: Optional[str]


class RemittanceAgent:
    """
    AI Agent for processing natural language remittance requests
    
    Workflow:
    1. Parse natural language → Extract structured intent
    2. Resolve ENS → Get recipient address
    3. Validate → Check balances, parameters
    4. Estimate → Calculate costs
    5. Return → Structured response
    """
    
    def __init__(self):
        """Initialize the agent with LLM and tools"""
        
        # Initialize LLM based on config
        if settings.LLM_PROVIDER == "anthropic":
            self.llm = ChatAnthropic(
                model=settings.LLM_MODEL,
                api_key=settings.ANTHROPIC_API_KEY,
                temperature=settings.LLM_TEMPERATURE
            )
        elif settings.LLM_PROVIDER == "openai":
            self.llm = ChatOpenAI(
                model=settings.LLM_MODEL,
                api_key=settings.OPENAI_API_KEY,
                temperature=settings.LLM_TEMPERATURE
            )
        elif settings.LLM_PROVIDER == "groq":
            self.llm = ChatGroq(
                model=settings.LLM_MODEL,
                api_key=settings.GROQ_API_KEY,
                temperature=settings.LLM_TEMPERATURE
            )
        else:
            raise ValueError(f"Unsupported LLM provider: {settings.LLM_PROVIDER}")
        
        # Build the workflow graph
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow"""
        
        workflow = StateGraph(RemittanceState)
        
        # Add nodes
        workflow.add_node("parse", self._parse_node)
        workflow.add_node("validate_parse", self._validate_parse_node)
        workflow.add_node("resolve_ens", self._resolve_ens_node)
        workflow.add_node("check_balances", self._check_balances_node)
        workflow.add_node("estimate_costs", self._estimate_costs_node)
        workflow.add_node("finalize", self._finalize_node)
        
        # Add edges
        workflow.set_entry_point("parse")
        workflow.add_edge("parse", "validate_parse")
        
        # Conditional: if parsing failed, skip to finalize with error
        workflow.add_conditional_edges(
            "validate_parse",
            lambda state: "resolve_ens" if state.get("parsed_intent") else "finalize"
        )
        
        workflow.add_edge("resolve_ens", "check_balances")
        workflow.add_edge("check_balances", "estimate_costs")
        workflow.add_edge("estimate_costs", "finalize")
        workflow.add_edge("finalize", END)
        
        return workflow.compile()
    
    async def process_intent(self, natural_language: str, user_address: str) -> Dict[str, Any]:
        """
        Process natural language intent through the workflow
        
        Args:
            natural_language: User's natural language input
            user_address: User's wallet address
            
        Returns:
            Structured response with parsed intent, validation, and estimates
        """
        
        # Initialize state
        initial_state = RemittanceState(
            natural_language=natural_language,
            user_address=user_address,
            parsed_intent=None,
            validation_errors=[],
            resolved_addresses={},
            user_usdc_balance=None,
            user_eth_balance=None,
            cost_estimates=None,
            success=False,
            error=None
        )
        
        # Run the graph
        try:
            final_state = await self.graph.ainvoke(initial_state)
            return self._format_response(final_state)
        except Exception as e:
            logger.error(f"Error processing intent: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "parsed": None,
                "estimates": None,
                "validation": None
            }
    
    async def _parse_node(self, state: RemittanceState) -> RemittanceState:
        """Node: Parse natural language using LLM"""
        
        logger.info(f"Parsing intent: {state['natural_language']}")
        
        try:
            parsed = await parse_payment_intent(
                self.llm,
                state["natural_language"]
            )
            state["parsed_intent"] = parsed
            logger.info(f"Parsed successfully: {parsed}")
        except Exception as e:
            logger.error(f"Parse error: {e}")
            state["validation_errors"].append(f"Parse error: {str(e)}")
        
        return state
    
    async def _validate_parse_node(self, state: RemittanceState) -> RemittanceState:
        """Node: Validate parsed intent"""
        
        if not state.get("parsed_intent"):
            state["error"] = "Failed to parse natural language input"
            return state
        
        parsed = state["parsed_intent"]
        errors = []
        
        # Validate required fields
        required_fields = ["recipient_ens", "amount", "frequency", "source_chain", "destination_chain"]
        for field in required_fields:
            if field not in parsed or not parsed[field]:
                errors.append(f"Missing required field: {field}")
        
        # Validate amount
        try:
            amount = float(parsed.get("amount", 0))
            if amount < 1:
                errors.append("Amount must be at least 1 USDC")
        except (ValueError, TypeError):
            errors.append("Invalid amount format")
        
        # Validate frequency
        valid_frequencies = ["DAILY", "WEEKLY", "BIWEEKLY", "MONTHLY"]
        if parsed.get("frequency", "").upper() not in valid_frequencies:
            errors.append(f"Invalid frequency. Must be one of: {valid_frequencies}")
        
        # Validate chains
        valid_chains = ["ethereum", "arbitrum", "base", "polygon", "optimism"]
        if parsed.get("source_chain", "").lower() not in valid_chains:
            errors.append(f"Invalid source chain. Supported: {valid_chains}")
        if parsed.get("destination_chain", "").lower() not in valid_chains:
            errors.append(f"Invalid destination chain. Supported: {valid_chains}")
        
        if errors:
            state["validation_errors"].extend(errors)
            state["error"] = "; ".join(errors)
        
        return state
    
    async def _resolve_ens_node(self, state: RemittanceState) -> RemittanceState:
        """Node: Resolve ENS names to addresses"""
        
        parsed = state["parsed_intent"]
        recipient_ens = parsed.get("recipient_ens", "")
        
        try:
            # Resolve ENS name
            resolved_address = await resolve_ens(recipient_ens)
            
            if not resolved_address:
                state["validation_errors"].append(f"ENS name '{recipient_ens}' not found")
            else:
                state["resolved_addresses"][recipient_ens] = resolved_address
                logger.info(f"Resolved {recipient_ens} → {resolved_address}")
                
        except Exception as e:
            logger.error(f"ENS resolution error: {e}")
            state["validation_errors"].append(f"Failed to resolve ENS: {str(e)}")
        
        return state
    
    async def _check_balances_node(self, state: RemittanceState) -> RemittanceState:
        """Node: Check user's USDC and ETH balances"""
        
        user_address = state["user_address"]
        parsed = state["parsed_intent"]
        source_chain = parsed.get("source_chain", "ethereum")
        
        try:
            # Check USDC balance
            usdc_balance = await check_usdc_balance(user_address, source_chain)
            state["user_usdc_balance"] = str(usdc_balance)
            
            # Check ETH balance (for gas)
            eth_balance = await check_eth_balance(user_address, source_chain)
            state["user_eth_balance"] = str(eth_balance)
            
            logger.info(f"Balances - USDC: {usdc_balance}, ETH: {eth_balance}")
            
            # Validate sufficient balance
            required_usdc = float(parsed.get("amount", 0)) * 6  # 6 months recommended
            if float(usdc_balance) < required_usdc:
                state["validation_errors"].append(
                    f"Insufficient USDC. Have {usdc_balance}, need {required_usdc} for 6 months"
                )
            
            if float(eth_balance) < 0.01:
                state["validation_errors"].append(
                    f"Insufficient ETH for gas. Have {eth_balance}, need at least 0.01 ETH"
                )
                
        except Exception as e:
            logger.error(f"Balance check error: {e}")
            state["validation_errors"].append(f"Failed to check balances: {str(e)}")
        
        return state
    
    async def _estimate_costs_node(self, state: RemittanceState) -> RemittanceState:
        """Node: Estimate deployment and execution costs"""
        
        parsed = state["parsed_intent"]
        
        try:
            estimates = await estimate_costs(
                amount=float(parsed.get("amount", 0)),
                frequency=parsed.get("frequency", "WEEKLY"),
                source_chain=parsed.get("source_chain", "ethereum"),
                destination_chain=parsed.get("destination_chain", "base")
            )
            
            state["cost_estimates"] = estimates
            logger.info(f"Cost estimates: {estimates}")
            
        except Exception as e:
            logger.error(f"Cost estimation error: {e}")
            state["validation_errors"].append(f"Failed to estimate costs: {str(e)}")
        
        return state
    
    async def _finalize_node(self, state: RemittanceState) -> RemittanceState:
        """Node: Finalize and prepare response"""
        
        if state.get("validation_errors"):
            state["success"] = False
            state["error"] = "; ".join(state["validation_errors"])
        else:
            state["success"] = True
        
        return state
    
    def _format_response(self, state: RemittanceState) -> Dict[str, Any]:
        """Format the final state into API response"""
        
        if not state.get("success"):
            return {
                "success": False,
                "error": state.get("error", "Unknown error"),
                "parsed": None,
                "estimates": None,
                "validation": None
            }
        
        parsed = state["parsed_intent"]
        recipient_address = state["resolved_addresses"].get(parsed["recipient_ens"], "")
        
        # Map day name to number
        day_mapping = {
            "MONDAY": 1, "TUESDAY": 2, "WEDNESDAY": 3, "THURSDAY": 4,
            "FRIDAY": 5, "SATURDAY": 6, "SUNDAY": 0
        }
        day_of_execution = day_mapping.get(parsed.get("day_of_week", "FRIDAY").upper(), 5)
        
        # Calculate start date (next occurrence of the day)
        today = datetime.now()
        days_ahead = day_of_execution - today.weekday()
        if days_ahead <= 0:
            days_ahead += 7
        start_date = today + timedelta(days=days_ahead)
        start_date = start_date.replace(hour=9, minute=0, second=0, microsecond=0)
        
        # Map chain names to IDs
        chain_id_map = {
            "ethereum": 1,
            "arbitrum": 42161,
            "base": 8453,
            "polygon": 137,
            "optimism": 10
        }
        
        source_chain_id = chain_id_map.get(parsed["source_chain"].lower(), 1)
        dest_chain_id = chain_id_map.get(parsed["destination_chain"].lower(), 1)
        
        return {
            "success": True,
            "parsed": {
                "recipient_ens": parsed["recipient_ens"],
                "recipient_address": recipient_address,
                "amount_usdc": Decimal(str(parsed["amount"])),
                "frequency": parsed["frequency"].upper(),
                "day_of_execution": day_of_execution,
                "source_chain": parsed["source_chain"],
                "destination_chain": parsed["destination_chain"],
                "requires_bridge": source_chain_id != dest_chain_id,
                "start_date": start_date.isoformat(),
                "source_chain_id": source_chain_id,
                "destination_chain_id": dest_chain_id
            },
            "estimates": state.get("cost_estimates"),
            "validation": {
                "ens_valid": bool(recipient_address),
                "ens_resolved_address": recipient_address,
                "user_has_usdc": float(state.get("user_usdc_balance", 0)) > 0,
                "user_usdc_balance": state.get("user_usdc_balance", "0"),
                "user_has_eth": float(state.get("user_eth_balance", 0)) > 0,
                "user_eth_balance": state.get("user_eth_balance", "0"),
                "sufficient_balance": len(state.get("validation_errors", [])) == 0,
                "warnings": state.get("validation_errors", [])
            },
            "error": None
        }