"""
Remittance routes - Main natural language interface
"""

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import (
    ParseIntentRequest,
    ParseIntentResponse,
    CreateAgentRequest,
    CreateAgentResponse,
    BridgeQuoteRequest,
    BridgeQuoteResponse
)
from app.core.database import get_db
from app.agents.remittance_agent import RemittanceAgent
from app.services.bridge_service import BridgeService
from app.services.blockchain_service import BlockchainService

router = APIRouter()


@router.post("/parse-intent", response_model=ParseIntentResponse)
async def parse_intent(
    request: ParseIntentRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Parse natural language input into structured agent configuration
    
    Example:
        Input: "Send $50 to chidi.eth every Friday from Ethereum to Base"
        Output: Structured configuration with validation and cost estimates
    """
    try:
        # Initialize agent
        agent = RemittanceAgent()
        
        # Process natural language
        result = await agent.process_intent(
            natural_language=request.natural_language,
            user_address=request.user_address
        )
        
        return ParseIntentResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/create-agent", response_model=CreateAgentResponse)
async def create_agent(
    request: CreateAgentRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new payment agent on the blockchain
    
    This endpoint:
    1. Validates the configuration
    2. Deploys agent contract via factory
    3. Funds the agent with initial USDC
    4. Registers agent in database for monitoring
    """
    try:
        blockchain_service = BlockchainService()
        
        # Deploy agent
        result = await blockchain_service.deploy_agent(
            config=request.config,
            initial_funding=request.initial_funding
        )
        
        if not result["success"]:
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        # Register in database
        from app.core.database import Agent
        
        agent = Agent(
            agent_address=result["agent_address"],
            owner_address=request.config.recipient_address,  # This should be user's address
            recipient_ens=request.config.recipient_ens,
            recipient_address=request.config.recipient_address,
            payment_amount=request.config.payment_amount,
            source_chain_id=request.config.source_chain_id,
            destination_chain_id=request.config.destination_chain_id,
            frequency=request.config.frequency.value,
            day_of_execution=request.config.day_of_execution,
            next_execution_time=request.config.start_date,
            is_active=True,
            is_paused=False
        )
        
        db.add(agent)
        await db.commit()
        
        return CreateAgentResponse(
            success=True,
            agent_address=result["agent_address"],
            transaction_hash=result["transaction_hash"],
            estimated_next_execution=request.config.start_date
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/bridge-quote", response_model=BridgeQuoteResponse)
async def get_bridge_quote(request: BridgeQuoteRequest):
    """
    Get a bridge quote from LI.FI for cross-chain transfers
    
    Returns the optimal route and transaction data
    """
    try:
        bridge_service = BridgeService()
        
        quote = await bridge_service.get_quote(
            from_chain=request.from_chain,
            to_chain=request.to_chain,
            amount=request.amount,
            from_address=request.from_address,
            to_address=request.to_address
        )
        
        return BridgeQuoteResponse(**quote)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))