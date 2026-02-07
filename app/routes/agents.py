"""
Agent management routes
"""

from fastapi import APIRouter, HTTPException, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.schemas import (
    AgentStatusResponse,
    FundAgentRequest,
    FundAgentResponse,
    UpdateAgentRequest,
    UpdateAgentResponse,
    PaymentHistoryResponse,
    PaymentRecord
)
from app.core.database import get_db, Agent, PaymentExecution
from app.services.blockchain_service import BlockchainService
from decimal import Decimal

router = APIRouter()


@router.get("/agents/{agent_address}", response_model=AgentStatusResponse)
async def get_agent_status(
    agent_address: str = Path(..., pattern=r"^0x[a-fA-F0-9]{40}$"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed status of a specific agent
    """
    try:
        # Get from database
        result = await db.execute(
            select(Agent).where(Agent.agent_address == agent_address)
        )
        agent = result.scalar_one_or_none()
        
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        # Get on-chain data
        blockchain_service = BlockchainService()
        on_chain_status = await blockchain_service.get_agent_status(agent_address)
        
        # Calculate payments remaining
        balance = Decimal(on_chain_status["balance"]) / 1_000_000  # Convert from decimals
        amount = Decimal(agent.payment_amount) / 1_000_000
        payments_remaining = int(balance / amount) if amount > 0 else 0
        
        return AgentStatusResponse(
            agent_address=agent.agent_address,
            owner=agent.owner_address,
            recipient={
                "ens_name": agent.recipient_ens,
                "address": agent.recipient_address
            },
            payment_amount=amount,
            frequency=agent.frequency,
            day_of_execution=agent.day_of_execution,
            next_execution=agent.next_execution_time,
            last_execution=agent.last_execution_time,
            balance_usdc=balance,
            is_active=on_chain_status["is_active"],
            is_paused=on_chain_status["is_paused"],
            execution_count=on_chain_status["execution_count"],
            payments_remaining=payments_remaining,
            source_chain=str(agent.source_chain_id),
            destination_chain=str(agent.destination_chain_id),
            created_at=agent.created_at
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agents/{agent_address}/fund", response_model=FundAgentResponse)
async def fund_agent(
    agent_address: str,
    request: FundAgentRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Add USDC funding to an existing agent
    """
    try:
        # Verify agent exists
        result = await db.execute(
            select(Agent).where(Agent.agent_address == agent_address)
        )
        agent = result.scalar_one_or_none()
        
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        # Fund via blockchain service
        blockchain_service = BlockchainService()
        result = await blockchain_service.fund_agent(
            agent_address=agent_address,
            amount=request.amount
        )
        
        if not result["success"]:
            raise HTTPException(status_code=400, detail=result.get("error"))
        
        return FundAgentResponse(
            success=True,
            transaction_hash=result["transaction_hash"],
            new_balance=Decimal(result["new_balance"]) / 1_000_000
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/agents/{agent_address}", response_model=UpdateAgentResponse)
async def update_agent(
    agent_address: str,
    request: UpdateAgentRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Update agent configuration (recipient, amount, schedule)
    """
    try:
        # Verify agent exists
        result = await db.execute(
            select(Agent).where(Agent.agent_address == agent_address)
        )
        agent = result.scalar_one_or_none()
        
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        blockchain_service = BlockchainService()
        updated_fields = []
        tx_hashes = []
        
        # Update recipient if provided
        if request.recipient_ens and request.recipient_address:
            result = await blockchain_service.update_recipient(
                agent_address=agent_address,
                new_ens=request.recipient_ens,
                new_address=request.recipient_address
            )
            if result["success"]:
                agent.recipient_ens = request.recipient_ens
                agent.recipient_address = request.recipient_address
                updated_fields.append("recipient")
                tx_hashes.append(result["transaction_hash"])
        
        # Update amount if provided
        if request.payment_amount:
            result = await blockchain_service.update_payment_amount(
                agent_address=agent_address,
                new_amount=request.payment_amount
            )
            if result["success"]:
                agent.payment_amount = request.payment_amount
                updated_fields.append("payment_amount")
                tx_hashes.append(result["transaction_hash"])
        
        # Update schedule if provided
        if request.frequency or request.day_of_execution:
            result = await blockchain_service.update_schedule(
                agent_address=agent_address,
                frequency=request.frequency,
                day_of_execution=request.day_of_execution
            )
            if result["success"]:
                if request.frequency:
                    agent.frequency = request.frequency.value
                if request.day_of_execution is not None:
                    agent.day_of_execution = request.day_of_execution
                updated_fields.append("schedule")
                tx_hashes.append(result["transaction_hash"])
        
        await db.commit()
        
        return UpdateAgentResponse(
            success=True,
            transaction_hash=tx_hashes[0] if tx_hashes else None,
            updated_fields=updated_fields
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agents/{agent_address}/pause")
async def pause_agent(
    agent_address: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Pause an agent (stops automatic payments)
    """
    try:
        blockchain_service = BlockchainService()
        result = await blockchain_service.pause_agent(agent_address)
        
        if result["success"]:
            # Update database
            result = await db.execute(
                select(Agent).where(Agent.agent_address == agent_address)
            )
            agent = result.scalar_one_or_none()
            if agent:
                agent.is_paused = True
                await db.commit()
        
        return {"success": result["success"], "transaction_hash": result.get("transaction_hash")}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agents/{agent_address}/unpause")
async def unpause_agent(
    agent_address: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Unpause an agent (resumes automatic payments)
    """
    try:
        blockchain_service = BlockchainService()
        result = await blockchain_service.unpause_agent(agent_address)
        
        if result["success"]:
            # Update database
            result = await db.execute(
                select(Agent).where(Agent.agent_address == agent_address)
            )
            agent = result.scalar_one_or_none()
            if agent:
                agent.is_paused = False
                await db.commit()
        
        return {"success": result["success"], "transaction_hash": result.get("transaction_hash")}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agents/{agent_address}/deactivate")
async def deactivate_agent(
    agent_address: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Permanently deactivate agent and withdraw remaining funds
    """
    try:
        blockchain_service = BlockchainService()
        result = await blockchain_service.deactivate_agent(agent_address)
        
        if result["success"]:
            # Update database
            result = await db.execute(
                select(Agent).where(Agent.agent_address == agent_address)
            )
            agent = result.scalar_one_or_none()
            if agent:
                agent.is_active = False
                await db.commit()
        
        return {"success": result["success"], "transaction_hash": result.get("transaction_hash")}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/agents/{agent_address}/history", response_model=PaymentHistoryResponse)
async def get_payment_history(
    agent_address: str,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db)
):
    """
    Get payment execution history for an agent
    """
    try:
        # Get total count
        count_result = await db.execute(
            select(PaymentExecution).where(PaymentExecution.agent_address == agent_address)
        )
        total_count = len(count_result.scalars().all())
        
        # Get paginated results
        result = await db.execute(
            select(PaymentExecution)
            .where(PaymentExecution.agent_address == agent_address)
            .order_by(PaymentExecution.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        executions = result.scalars().all()
        
        payments = [
            PaymentRecord(
                id=exec.id,
                transaction_hash=exec.transaction_hash,
                amount=Decimal(exec.amount) / 1_000_000,
                scheduled_time=exec.scheduled_time,
                executed_time=exec.executed_time,
                status=exec.status,
                error_message=exec.error_message,
                gas_used=exec.gas_used,
                bridge_fee=Decimal(exec.bridge_fee) / 1_000_000 if exec.bridge_fee else None
            )
            for exec in executions
        ]
        
        return PaymentHistoryResponse(
            payments=payments,
            total_count=total_count
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))