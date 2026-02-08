"""
LangGraph workflow for orchestrating the remittance process.
Defines state machine with stages: parse → validate → plan → execute → confirm
"""

from typing import TypedDict, Annotated, List, Dict, Any
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolExecutor
import logging

from agents.remittance_agent import RemittanceAgent
from agents.compliance_agent import ComplianceAgent
from config import settings

logger = logging.getLogger(__name__)


class RemittanceState(TypedDict):
    """State object that flows through the workflow"""
    # Input
    user_input: str
    user_address: str
    source_chain: str
    
    # Processing
    stage: str
    parsed_intent: Dict[str, Any]
    validation_result: Dict[str, Any]
    execution_plan: Dict[str, Any]
    
    # Output
    agent_address: str
    transaction_hash: str
    status: str
    
    # Errors and metadata
    errors: List[str]
    metadata: Dict[str, Any]


def create_remittance_workflow() -> StateGraph:
    """
    Create the LangGraph workflow for processing remittance requests.
    
    Flow:
    1. Parse intent from natural language
    2. Validate compliance (KYC, limits, etc.)
    3. Create execution plan
    4. Execute plan (with user approval)
    5. Confirm and monitor
    """
    
    # Initialize agents
    remittance_agent = RemittanceAgent(settings)
    compliance_agent = ComplianceAgent(settings)
    
    # Define workflow nodes
    async def parse_intent_node(state: RemittanceState) -> RemittanceState:
        """Parse natural language input into structured intent"""
        logger.info("📝 Stage: Parsing intent")
        
        try:
            parsed = await remittance_agent.parse_intent(
                state["user_input"],
                state["user_address"],
                state.get("source_chain")
            )
            
            state["parsed_intent"] = parsed
            state["stage"] = "validating"
            logger.info(f"✅ Intent parsed: {parsed['recipient']} ${parsed['amount']}")
            
        except Exception as e:
            logger.error(f"❌ Error parsing intent: {str(e)}")
            state["errors"].append(f"Parse error: {str(e)}")
            state["stage"] = "failed"
        
        return state
    
    async def validate_compliance_node(state: RemittanceState) -> RemittanceState:
        """Validate compliance requirements"""
        logger.info("🔍 Stage: Validating compliance")
        
        try:
            validation = await compliance_agent.validate_transaction(
                state["user_address"],
                state["parsed_intent"]
            )
            
            state["validation_result"] = validation
            
            if validation["approved"]:
                state["stage"] = "planning"
                logger.info("✅ Compliance validation passed")
            else:
                state["stage"] = "failed"
                state["errors"].append(f"Compliance check failed: {validation['reason']}")
                logger.warning(f"❌ Compliance validation failed: {validation['reason']}")
            
        except Exception as e:
            logger.error(f"❌ Error in compliance validation: {str(e)}")
            state["errors"].append(f"Validation error: {str(e)}")
            state["stage"] = "failed"
        
        return state
    
    async def create_plan_node(state: RemittanceState) -> RemittanceState:
        """Create execution plan with cost estimates"""
        logger.info("📋 Stage: Creating execution plan")
        
        try:
            plan = await remittance_agent.create_execution_plan(
                state["parsed_intent"],
                state["user_address"]
            )
            
            state["execution_plan"] = plan
            state["stage"] = "pending_approval"
            logger.info(f"✅ Plan created with {plan['total_steps']} steps")
            
        except Exception as e:
            logger.error(f"❌ Error creating plan: {str(e)}")
            state["errors"].append(f"Planning error: {str(e)}")
            state["stage"] = "failed"
        
        return state
    
    async def execute_plan_node(state: RemittanceState) -> RemittanceState:
        """Execute the remittance plan"""
        logger.info("⚡ Stage: Executing plan")
        
        # In real implementation, this would:
        # 1. Deploy agent contract (if recurring)
        # 2. Approve USDC spending
        # 3. Initiate bridge (if needed)
        # 4. Create remittance plan in vault
        # 5. Execute first transfer (if one-time)
        
        # For now, this is a placeholder
        state["stage"] = "executing"
        state["agent_address"] = "0x" + "0" * 40  # Placeholder
        state["transaction_hash"] = "0x" + "0" * 64  # Placeholder
        state["status"] = "pending"
        
        logger.info("✅ Execution initiated (placeholder)")
        
        return state
    
    async def confirm_execution_node(state: RemittanceState) -> RemittanceState:
        """Confirm execution and update status"""
        logger.info("✅ Stage: Confirming execution")
        
        state["stage"] = "completed"
        state["status"] = "confirmed"
        
        logger.info(f"✅ Remittance completed: {state['transaction_hash']}")
        
        return state
    
    # Define routing logic
    def route_after_parse(state: RemittanceState) -> str:
        """Route after parsing"""
        if state["stage"] == "failed":
            return "end"
        return "validate"
    
    def route_after_validate(state: RemittanceState) -> str:
        """Route after validation"""
        if state["stage"] == "failed":
            return "end"
        return "plan"
    
    def route_after_plan(state: RemittanceState) -> str:
        """Route after planning"""
        if state["stage"] == "failed":
            return "end"
        # In real implementation, would wait for user approval here
        return "execute"
    
    def route_after_execute(state: RemittanceState) -> str:
        """Route after execution"""
        return "confirm"
    
    # Build the graph
    workflow = StateGraph(RemittanceState)
    
    # Add nodes
    workflow.add_node("parse", parse_intent_node)
    workflow.add_node("validate", validate_compliance_node)
    workflow.add_node("plan", create_plan_node)
    workflow.add_node("execute", execute_plan_node)
    workflow.add_node("confirm", confirm_execution_node)
    
    # Set entry point
    workflow.set_entry_point("parse")
    
    # Add edges with routing
    workflow.add_conditional_edges(
        "parse",
        route_after_parse,
        {
            "validate": "validate",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "validate",
        route_after_validate,
        {
            "plan": "plan",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "plan",
        route_after_plan,
        {
            "execute": "execute",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "execute",
        route_after_execute,
        {
            "confirm": "confirm"
        }
    )
    
    workflow.add_edge("confirm", END)
    
    # Compile the graph
    compiled_workflow = workflow.compile()
    
    logger.info("✅ Remittance workflow created")
    
    return compiled_workflow


# Helper function to initialize state
def create_initial_state(
    user_input: str,
    user_address: str,
    source_chain: str = None
) -> RemittanceState:
    """Create initial state for workflow"""
    return RemittanceState(
        user_input=user_input,
        user_address=user_address,
        source_chain=source_chain or "ethereum",
        stage="parsing",
        parsed_intent={},
        validation_result={},
        execution_plan={},
        agent_address="",
        transaction_hash="",
        status="pending",
        errors=[],
        metadata={}
    )
