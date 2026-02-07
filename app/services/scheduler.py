"""
Payment scheduler service
Monitors agents and executes scheduled payments
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal, Agent, PaymentExecution
from app.services.blockchain_service import BlockchainService
from app.services.bridge_service import BridgeService

logger = logging.getLogger(__name__)


class PaymentScheduler:
    """
    Scheduler service that monitors agents and executes payments
    
    Runs continuously in the background:
    1. Checks for agents due for execution
    2. Validates conditions (time, day, balance)
    3. Gets bridge quote if cross-chain
    4. Executes payment on-chain
    5. Records execution in database
    6. Updates next execution time
    """
    
    def __init__(self):
        """Initialize scheduler"""
        self.is_running = False
        self.task = None
        self.blockchain_service = BlockchainService()
        self.bridge_service = BridgeService()
        self.check_interval = settings.SCHEDULER_CHECK_INTERVAL  # Default: 1 hour
        self.execution_window = settings.SCHEDULER_EXECUTION_WINDOW  # Default: 5 minutes
    
    async def start(self):
        """Start the scheduler"""
        if self.is_running:
            logger.warning("Scheduler already running")
            return
        
        logger.info("Starting payment scheduler...")
        self.is_running = True
        self.task = asyncio.create_task(self._run_loop())
    
    async def stop(self):
        """Stop the scheduler"""
        if not self.is_running:
            return
        
        logger.info("Stopping payment scheduler...")
        self.is_running = False
        
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        
        await self.bridge_service.close()
        logger.info("Scheduler stopped")
    
    async def _run_loop(self):
        """Main scheduler loop"""
        
        logger.info(f"Scheduler loop started (check interval: {self.check_interval}s)")
        
        while self.is_running:
            try:
                await self._check_and_execute_payments()
                
                # Wait for next check
                await asyncio.sleep(self.check_interval)
                
            except asyncio.CancelledError:
                logger.info("Scheduler loop cancelled")
                break
            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}", exc_info=True)
                # Continue after error, wait a bit
                await asyncio.sleep(60)
    
    async def _check_and_execute_payments(self):
        """Check for due payments and execute them"""
        
        logger.info("Checking for due payments...")
        
        async with AsyncSessionLocal() as db:
            try:
                # Get agents due for execution
                now = datetime.utcnow()
                execution_window_start = now - timedelta(seconds=self.execution_window)
                execution_window_end = now + timedelta(seconds=self.execution_window)
                
                # Query agents that need execution
                result = await db.execute(
                    select(Agent)
                    .where(
                        Agent.is_active == True,
                        Agent.is_paused == False,
                        Agent.next_execution_time >= execution_window_start,
                        Agent.next_execution_time <= execution_window_end
                    )
                )
                
                agents = result.scalars().all()
                
                logger.info(f"Found {len(agents)} agents due for execution")
                
                # Execute each agent
                for agent in agents:
                    await self._execute_agent_payment(agent, db)
                
            except Exception as e:
                logger.error(f"Error checking payments: {e}", exc_info=True)
    
    async def _execute_agent_payment(self, agent: Agent, db: AsyncSession):
        """
        Execute payment for a single agent
        
        Args:
            agent: Agent database model
            db: Database session
        """
        
        logger.info(f"Executing payment for agent {agent.agent_address}")
        
        # Create execution record
        execution = PaymentExecution(
            agent_address=agent.agent_address,
            amount=agent.payment_amount,
            destination_chain_id=agent.destination_chain_id,
            scheduled_time=agent.next_execution_time,
            status="PENDING"
        )
        
        db.add(execution)
        await db.commit()
        
        try:
            # Step 1: Check if agent can execute now
            can_execute = await self._can_execute_now(agent)
            
            if not can_execute:
                logger.warning(f"Agent {agent.agent_address} cannot execute now")
                execution.status = "FAILED"
                execution.error_message = "Execution conditions not met"
                await db.commit()
                return
            
            # Step 2: Get bridge data if cross-chain
            bridge_data = b""
            
            if agent.source_chain_id != agent.destination_chain_id:
                logger.info(f"Getting bridge quote for cross-chain payment")
                
                try:
                    # Map chain IDs to ChainName enum
                    from app.models.schemas import ChainName
                    
                    chain_map = {
                        1: ChainName.ETHEREUM,
                        42161: ChainName.ARBITRUM,
                        8453: ChainName.BASE,
                        137: ChainName.POLYGON,
                        10: ChainName.OPTIMISM
                    }
                    
                    from_chain = chain_map.get(agent.source_chain_id, ChainName.ETHEREUM)
                    to_chain = chain_map.get(agent.destination_chain_id, ChainName.BASE)
                    
                    quote = await self.bridge_service.get_quote(
                        from_chain=from_chain,
                        to_chain=to_chain,
                        amount=agent.payment_amount,
                        from_address=agent.agent_address,
                        to_address=agent.recipient_address
                    )
                    
                    # Extract transaction data
                    bridge_data = bytes.fromhex(quote["transaction_data"][2:])  # Remove 0x
                    
                    # Record bridge fee
                    execution.bridge_fee = int(quote["bridge_fee"] * 1_000_000)
                    
                    logger.info(f"Bridge quote obtained: {quote['from_amount']} → {quote['to_amount']}")
                    
                except Exception as e:
                    logger.error(f"Error getting bridge quote: {e}")
                    execution.status = "FAILED"
                    execution.error_message = f"Bridge quote error: {str(e)}"
                    await db.commit()
                    return
            
            # Step 3: Execute payment on-chain
            logger.info(f"Executing payment transaction...")
            
            result = await self.blockchain_service.execute_payment(
                agent_address=agent.agent_address,
                bridge_data=bridge_data
            )
            
            if result["success"]:
                # Success!
                execution.status = "SUCCESS"
                execution.transaction_hash = result["transaction_hash"]
                execution.executed_time = datetime.utcnow()
                execution.gas_used = result.get("gas_used")
                
                # Update agent
                agent.execution_count += 1
                agent.last_execution_time = datetime.utcnow()
                agent.next_execution_time = self._calculate_next_execution(agent)
                
                logger.info(f"Payment executed successfully! Tx: {result['transaction_hash']}")
                
                # TODO: Send notification to user
                
            else:
                # Failed
                execution.status = "FAILED"
                execution.error_message = result.get("error", "Unknown error")
                
                logger.error(f"Payment execution failed: {result.get('error')}")
                
                # TODO: Implement retry logic
            
            await db.commit()
            
        except Exception as e:
            logger.error(f"Error executing agent payment: {e}", exc_info=True)
            
            execution.status = "FAILED"
            execution.error_message = str(e)
            execution.retry_count += 1
            
            await db.commit()
    
    async def _can_execute_now(self, agent: Agent) -> bool:
        """
        Check if agent can execute payment now
        
        Validates:
        - Current time matches schedule
        - Day of week/month is correct
        - Agent has sufficient balance
        - Agent is active and not paused
        
        Args:
            agent: Agent to check
            
        Returns:
            True if can execute, False otherwise
        """
        
        try:
            # Get on-chain status
            status = await self.blockchain_service.get_agent_status(agent.agent_address)
            
            # Check active and not paused
            if not status["is_active"] or status["is_paused"]:
                logger.warning(f"Agent {agent.agent_address} is inactive or paused")
                return False
            
            # Check balance
            if status["balance"] < agent.payment_amount:
                logger.warning(f"Agent {agent.agent_address} has insufficient balance")
                return False
            
            # Check time window
            now = datetime.utcnow()
            time_diff = abs((now - agent.next_execution_time).total_seconds())
            
            if time_diff > self.execution_window:
                logger.warning(f"Agent {agent.agent_address} outside execution window")
                return False
            
            # Check day of week/month
            if not self._is_correct_day(agent, now):
                logger.warning(f"Agent {agent.agent_address} not on correct day")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking execution conditions: {e}")
            return False
    
    def _is_correct_day(self, agent: Agent, now: datetime) -> bool:
        """Check if current day matches agent's schedule"""
        
        frequency = agent.frequency.upper()
        
        if frequency == "DAILY":
            return True
        
        elif frequency in ["WEEKLY", "BIWEEKLY"]:
            # Check day of week (0 = Monday, 6 = Sunday)
            current_day = now.weekday()
            # Convert to our format (0 = Sunday, 6 = Saturday)
            current_day = (current_day + 1) % 7
            return current_day == agent.day_of_execution
        
        elif frequency == "MONTHLY":
            # Check day of month
            current_day = now.day
            return current_day == agent.day_of_execution
        
        return False
    
    def _calculate_next_execution(self, agent: Agent) -> datetime:
        """Calculate next execution time based on frequency"""
        
        now = datetime.utcnow()
        frequency = agent.frequency.upper()
        
        if frequency == "DAILY":
            next_time = now + timedelta(days=1)
        elif frequency == "WEEKLY":
            next_time = now + timedelta(weeks=1)
        elif frequency == "BIWEEKLY":
            next_time = now + timedelta(weeks=2)
        elif frequency == "MONTHLY":
            # Approximate (30 days)
            next_time = now + timedelta(days=30)
        else:
            next_time = now + timedelta(weeks=1)  # Default to weekly
        
        return next_time
    
    async def execute_now(self, agent_address: str) -> Dict[str, Any]:
        """
        Manually trigger execution for an agent (for testing/admin)
        
        Args:
            agent_address: Agent contract address
            
        Returns:
            Execution result
        """
        
        async with AsyncSessionLocal() as db:
            try:
                # Get agent
                result = await db.execute(
                    select(Agent).where(Agent.agent_address == agent_address)
                )
                agent = result.scalar_one_or_none()
                
                if not agent:
                    return {
                        "success": False,
                        "error": "Agent not found"
                    }
                
                # Execute
                await self._execute_agent_payment(agent, db)
                
                return {
                    "success": True,
                    "message": "Execution triggered"
                }
                
            except Exception as e:
                logger.error(f"Error in manual execution: {e}")
                return {
                    "success": False,
                    "error": str(e)
                }