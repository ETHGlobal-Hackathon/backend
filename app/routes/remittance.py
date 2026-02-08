"""
Remittance API routes for natural language remittance processing.
Handles user requests, agent orchestration, and transaction execution.
"""

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any, List
from datetime import datetime
import logging

from agents.remittance_agent import RemittanceAgent
from workflows.remittance_graph import create_remittance_workflow
from app.dependencies import get_remittance_agent

logger = logging.getLogger(__name__)

router = APIRouter()


# Request/Response Models
class RemittanceRequest(BaseModel):
    """Natural language remittance request"""
    user_input: str = Field(..., description="Natural language description of remittance")
    user_address: str = Field(..., description="Sender's wallet address")
    source_chain: Optional[str] = Field(None, description="Source blockchain (optional, will be detected)")
    
    @validator('user_address')
    def validate_address(cls, v):
        if not v.startswith('0x') or len(v) != 42:
            raise ValueError('Invalid Ethereum address')
        return v.lower()
    
    class Config:
        schema_extra = {
            "example": {
                "user_input": "Send $50 to etette.eth every Friday, bridge from Sepolia to BaseSepolia if needed",
                "user_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
                "source_chain": "ethereum"
            }
        }


class ParsedIntent(BaseModel):
    """Structured intent parsed from natural language"""
    recipient: str
    recipient_type: str  # "ens" or "address"
    amount: float
    frequency: str  # "once", "daily", "weekly", "monthly"
    source_chain: str
    destination_chain: str
    bridge_required: bool
    parsed_at: datetime = Field(default_factory=datetime.utcnow)


class TransactionPlan(BaseModel):
    """Execution plan for the remittance"""
    plan_id: Optional[str] = None
    steps: List[Dict[str, Any]]
    estimated_fees: Dict[str, float]
    estimated_time: str
    requires_approval: bool


class RemittanceResponse(BaseModel):
    """Response for remittance request"""
    success: bool
    message: str
    intent: Optional[ParsedIntent] = None
    plan: Optional[TransactionPlan] = None
    agent_address: Optional[str] = None
    transaction_hash: Optional[str] = None
    execution_status: str  # "pending", "planning", "executing", "completed", "failed"
    error: Optional[str] = None


class RemittanceStatus(BaseModel):
    """Status of a remittance plan"""
    plan_id: str
    status: str
    created_at: datetime
    last_execution: Optional[datetime]
    next_execution: Optional[datetime]
    executions_count: int
    total_sent: float


# Endpoints
@router.post("/remittance/send", response_model=RemittanceResponse)
async def create_remittance(
    request: RemittanceRequest,
    background_tasks: BackgroundTasks,
    agent: RemittanceAgent = Depends(get_remittance_agent)
):
    """
    Process natural language remittance request.
    Parses intent, creates execution plan, and optionally executes.
    """
    try:
        logger.info(f"Processing remittance request from {request.user_address}")
        logger.info(f"User input: {request.user_input}")
        
        # Create workflow
        workflow = create_remittance_workflow()
        
        # Initial state
        initial_state = {
            "user_input": request.user_input,
            "user_address": request.user_address,
            "source_chain": request.source_chain,
            "stage": "parsing",
            "errors": []
        }
        
        # Run workflow
        result = await workflow.ainvoke(initial_state)
        
        # Check for errors
        if result.get("errors"):
            return RemittanceResponse(
                success=False,
                message="Failed to process remittance request",
                execution_status="failed",
                error="; ".join(result["errors"])
            )
        
        # Build response
        return RemittanceResponse(
            success=True,
            message="Remittance plan created successfully",
            intent=ParsedIntent(**result["parsed_intent"]) if result.get("parsed_intent") else None,
            plan=TransactionPlan(**result["execution_plan"]) if result.get("execution_plan") else None,
            agent_address=result.get("agent_address"),
            transaction_hash=result.get("transaction_hash"),
            execution_status=result.get("stage", "completed")
        )
        
    except Exception as e:
        logger.error(f"Error processing remittance: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/remittance/parse", response_model=ParsedIntent)
async def parse_intent(
    request: RemittanceRequest,
    agent: RemittanceAgent = Depends(get_remittance_agent)
):
    """
    Parse natural language input into structured intent.
    Does not execute, only analyzes the request.
    """
    try:
        logger.info(f"Parsing intent: {request.user_input}")
        
        parsed = await agent.parse_intent(
            request.user_input,
            request.user_address,
            request.source_chain
        )
        
        return ParsedIntent(**parsed)
        
    except Exception as e:
        logger.error(f"Error parsing intent: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/remittance/plan")
async def create_plan(
    intent: ParsedIntent,
    user_address: str,
    agent: RemittanceAgent = Depends(get_remittance_agent)
):
    """
    Create execution plan from parsed intent.
    Returns detailed steps and cost estimates.
    """
    try:
        logger.info(f"Creating execution plan for {intent.recipient}")
        
        plan = await agent.create_execution_plan(intent.dict(), user_address)
        
        return TransactionPlan(**plan)
        
    except Exception as e:
        logger.error(f"Error creating plan: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/remittance/execute")
async def execute_plan(
    plan_id: str,
    user_address: str,
    signature: str,
    agent: RemittanceAgent = Depends(get_remittance_agent)
):
    """
    Execute a created remittance plan.
    Requires user signature for approval.
    """
    try:
        logger.info(f"Executing plan {plan_id} for user {user_address}")
        
        result = await agent.execute_plan(plan_id, user_address, signature)
        
        return {
            "success": True,
            "transaction_hash": result["transaction_hash"],
            "agent_address": result["agent_address"],
            "status": result["status"]
        }
        
    except Exception as e:
        logger.error(f"Error executing plan: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/remittance/status/{plan_id}", response_model=RemittanceStatus)
async def get_plan_status(
    plan_id: str,
    agent: RemittanceAgent = Depends(get_remittance_agent)
):
    """Get status of a remittance plan"""
    try:
        status = await agent.get_plan_status(plan_id)
        
        if not status:
            raise HTTPException(status_code=404, detail="Plan not found")
        
        return RemittanceStatus(**status)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting plan status: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/remittance/user/{user_address}")
async def get_user_plans(
    user_address: str,
    agent: RemittanceAgent = Depends(get_remittance_agent)
):
    """Get all remittance plans for a user"""
    try:
        plans = await agent.get_user_plans(user_address.lower())
        
        return {
            "user_address": user_address.lower(),
            "plans_count": len(plans),
            "plans": plans
        }
        
    except Exception as e:
        logger.error(f"Error getting user plans: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/remittance/cancel/{plan_id}")
async def cancel_plan(
    plan_id: str,
    user_address: str,
    signature: str,
    agent: RemittanceAgent = Depends(get_remittance_agent)
):
    """Cancel a recurring remittance plan"""
    try:
        logger.info(f"Canceling plan {plan_id} for user {user_address}")
        
        result = await agent.cancel_plan(plan_id, user_address, signature)
        
        return {
            "success": True,
            "message": "Plan cancelled successfully",
            "transaction_hash": result.get("transaction_hash")
        }
        
    except Exception as e:
        logger.error(f"Error cancelling plan: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/remittance/estimate")
async def estimate_fees(
    source_chain: str,
    destination_chain: str,
    amount: float,
    agent: RemittanceAgent = Depends(get_remittance_agent)
):
    """
    Estimate fees for a cross-chain transfer.
    Uses LI.FI for bridge fee estimation.
    """
    try:
        estimate = await agent.estimate_transfer_fees(
            source_chain,
            destination_chain,
            amount
        )
        
        return {
            "source_chain": source_chain,
            "destination_chain": destination_chain,
            "amount_usd": amount,
            "estimated_fees": estimate["fees"],
            "estimated_time": estimate["time"],
            "route": estimate["route"]
        }
        
    except Exception as e:
        logger.error(f"Error estimating fees: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
