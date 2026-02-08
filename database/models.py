"""
Database models for the AI Remittance platform.
Uses SQLAlchemy 2.0 with typed mappings.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Boolean, Integer, String, DateTime, Index, ForeignKey, 
    create_engine, Enum as SQLEnum
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all database models"""
    pass


class User(Base):
    """User account model"""
    __tablename__ = "users"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    wallet_address: Mapped[str] = mapped_column(String(42), unique=True, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    username: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    # Chain preference
    chain_id: Mapped[int] = mapped_column(Integer, default=1)
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    agents = relationship("Agent", back_populates="user", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index('idx_wallet', 'wallet_address'),
    )


class Agent(Base):
    """Agent database model"""
    __tablename__ = "agents"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    agent_address: Mapped[str] = mapped_column(String(42), unique=True, index=True)
    owner_address: Mapped[str] = mapped_column(String(42), ForeignKey('users.wallet_address'), index=True)
    vault_address: Mapped[Optional[str]] = mapped_column(String(42), nullable=True)
    
    # Payment details (for plans associated with this agent)
    recipient_ens: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    recipient_address: Mapped[Optional[str]] = mapped_column(String(42), nullable=True)
    payment_amount: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    # Chain info
    source_chain_id: Mapped[int] = mapped_column(Integer)
    destination_chain_id: Mapped[int] = mapped_column(Integer)
    
    # Schedule (optional - for recurring plans)
    frequency: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    day_of_execution: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    next_execution_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_execution_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    execution_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="agents")
    
    __table_args__ = (
        Index('idx_owner', 'owner_address'),
    )


class RemittancePlan(Base):
    """Remittance plan tracking model"""
    __tablename__ = "remittance_plans"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    plan_id: Mapped[str] = mapped_column(String(66), unique=True, index=True)  # On-chain plan ID
    agent_id: Mapped[int] = mapped_column(Integer, ForeignKey('agents.id'))
    
    # Plan details
    recipient: Mapped[str] = mapped_column(String(255))
    amount: Mapped[int] = mapped_column(Integer)
    interval: Mapped[int] = mapped_column(Integer)
    
    # Status
    status: Mapped[str] = mapped_column(String(20), default="active")  # active, paused, cancelled
    
    # Execution tracking
    total_executions: Mapped[int] = mapped_column(Integer, default=0)
    total_sent: Mapped[int] = mapped_column(Integer, default=0)
    last_execution: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    next_execution: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_plan_id', 'plan_id'),
        Index('idx_agent', 'agent_id'),
    )