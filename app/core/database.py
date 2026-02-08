"""
Database models and session management using SQLAlchemy
"""

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Integer, Boolean, DateTime, Numeric, Index
from datetime import datetime
from typing import Optional

from app.core.config import settings


# Create async engine
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True
)

# Create session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


class Base(DeclarativeBase):
    """Base class for all models"""
    pass


class Agent(Base):
    """Agent database model"""
    __tablename__ = "agents"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    agent_address: Mapped[str] = mapped_column(String(42), unique=True, index=True)
    owner_address: Mapped[str] = mapped_column(String(42), index=True)
    
    # Payment details
    recipient_ens: Mapped[str] = mapped_column(String(255))
    recipient_address: Mapped[str] = mapped_column(String(42))
    payment_amount: Mapped[int] = mapped_column(Integer)  # In token decimals
    
    # Chain info
    source_chain_id: Mapped[int] = mapped_column(Integer)
    destination_chain_id: Mapped[int] = mapped_column(Integer)
    
    # Schedule
    frequency: Mapped[str] = mapped_column(String(20))  # DAILY, WEEKLY, BIWEEKLY, MONTHLY
    day_of_execution: Mapped[int] = mapped_column(Integer)  # 0-6 for weekly, 1-28 for monthly
    next_execution_time: Mapped[datetime] = mapped_column(DateTime, index=True)
    last_execution_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    execution_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Indexes
    __table_args__ = (
        Index('idx_next_execution', 'next_execution_time', 'is_active', 'is_paused'),
        Index('idx_owner', 'owner_address'),
    )


class PaymentExecution(Base):
    """Payment execution history"""
    __tablename__ = "payment_executions"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    agent_address: Mapped[str] = mapped_column(String(42), index=True)
    
    # Transaction details
    transaction_hash: Mapped[Optional[str]] = mapped_column(String(66), nullable=True)
    bridge_transaction_hash: Mapped[Optional[str]] = mapped_column(String(66), nullable=True)
    
    # Execution details
    amount: Mapped[int] = mapped_column(Integer)
    destination_chain_id: Mapped[int] = mapped_column(Integer)
    scheduled_time: Mapped[datetime] = mapped_column(DateTime)
    executed_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Status
    status: Mapped[str] = mapped_column(String(20))  # PENDING, SUCCESS, FAILED, RETRYING
    error_message: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Gas & fees
    gas_used: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    gas_price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    bridge_fee: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_agent_status', 'agent_address', 'status'),
    )


async def init_db():
    """Initialize database tables"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:
    """Dependency for getting database session"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()