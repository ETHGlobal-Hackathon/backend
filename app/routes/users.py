"""
User-related routes
"""

from fastapi import APIRouter, HTTPException, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.schemas import UserAgentsResponse, AgentListItem
from app.core.database import get_db, Agent
from decimal import Decimal

router = APIRouter()


@router.get("/users/{user_address}/agents", response_model=UserAgentsResponse)
async def get_user_agents(
    user_address: str = Path(..., pattern=r"^0x[a-fA-F0-9]{40}$"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get all agents owned by a specific user
    
    Returns a list of agents with their current status
    """
    try:
        # Query all agents for this user
        result = await db.execute(
            select(Agent)
            .where(Agent.owner_address == user_address)
            .order_by(Agent.created_at.desc())
        )
        agents = result.scalars().all()
        
        # Convert to response format
        agent_list = []
        for agent in agents:
            # Calculate payments remaining
            balance = Decimal(agent.payment_amount) / 1_000_000  # Placeholder, should get from chain
            amount = Decimal(agent.payment_amount) / 1_000_000
            payments_remaining = int(balance / amount) if amount > 0 else 0
            
            agent_list.append(AgentListItem(
                agent_address=agent.agent_address,
                recipient_ens=agent.recipient_ens,
                payment_amount=amount,
                frequency=agent.frequency,
                next_execution=agent.next_execution_time,
                balance_usdc=balance,  # Should fetch from chain
                is_active=agent.is_active,
                is_paused=agent.is_paused,
                execution_count=agent.execution_count,
                payments_remaining=payments_remaining
            ))
        
        return UserAgentsResponse(
            agents=agent_list,
            total_count=len(agent_list)
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/users/{user_address}/stats")
async def get_user_stats(
    user_address: str = Path(..., pattern=r"^0x[a-fA-F0-9]{40}$"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get statistics for a user's agents
    
    Returns:
    - Total agents created
    - Active agents
    - Total payments made
    - Total USDC sent
    """
    try:
        # Get all user agents
        result = await db.execute(
            select(Agent).where(Agent.owner_address == user_address)
        )
        agents = result.scalars().all()
        
        total_agents = len(agents)
        active_agents = sum(1 for a in agents if a.is_active and not a.is_paused)
        total_executions = sum(a.execution_count for a in agents)
        total_usdc_sent = sum(a.payment_amount * a.execution_count for a in agents) / 1_000_000
        
        return {
            "total_agents": total_agents,
            "active_agents": active_agents,
            "paused_agents": sum(1 for a in agents if a.is_paused),
            "inactive_agents": sum(1 for a in agents if not a.is_active),
            "total_payments_made": total_executions,
            "total_usdc_sent": float(total_usdc_sent)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))