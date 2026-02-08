"""
Pydantic models for request/response validation
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from enum import Enum


class FrequencyType(str, Enum):
    """Payment frequency enum"""
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    BIWEEKLY = "BIWEEKLY"
    MONTHLY = "MONTHLY"


class ChainName(str, Enum):
    """Supported blockchain networks"""
    ETHEREUM = "ethereum"
    ARBITRUM = "arbitrum"
    BASE = "base"
    POLYGON = "polygon"
    OPTIMISM = "optimism"


# ============ Parse Intent ============

class ParseIntentRequest(BaseModel):
    """Request to parse natural language intent"""
    natural_language: str = Field(..., min_length=10, max_length=500)
    user_address: str = Field(..., pattern=r"^0x[a-fA-F0-9]{40}$")
    
    class Config:
        json_schema_extra = {
            "example": {
                "natural_language": "Send $50 to chidi.eth every Friday, bridge from Ethereum to Base",
                "user_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb"
            }
        }


class CostEstimate(BaseModel):
    """Cost estimation for deployment and payments"""
    deployment_cost_eth: str
    gas_per_payment_eth: str
    bridge_fee_usdc: Optional[str]
    total_estimated_cost_eth: str
    recommended_funding_usdc: str


class ValidationResult(BaseModel):
    """Validation results"""
    ens_valid: bool
    ens_resolved_address: Optional[str]
    user_has_usdc: bool
    user_usdc_balance: str
    user_has_eth: bool
    user_eth_balance: str
    sufficient_balance: bool
    warnings: List[str] = []


class ParsedIntent(BaseModel):
    """Parsed intent from natural language"""
    recipient_ens: str
    recipient_address: str
    amount_usdc: Decimal
    frequency: FrequencyType
    day_of_execution: int
    source_chain: ChainName
    destination_chain: ChainName
    requires_bridge: bool
    start_date: Optional[datetime]


class ParseIntentResponse(BaseModel):
    """Response from intent parsing"""
    success: bool
    parsed: Optional[ParsedIntent]
    estimates: Optional[CostEstimate]
    validation: Optional[ValidationResult]
    error: Optional[str]


# ============ Create Agent ============

class AgentConfig(BaseModel):
    """Agent configuration"""
    recipient_ens: str
    recipient_address: str = Field(..., pattern=r"^0x[a-fA-F0-9]{40}$")
    payment_amount: int = Field(..., gt=0)  # In USDC decimals (6)
    source_chain_id: int
    destination_chain_id: int
    frequency: FrequencyType
    day_of_execution: int = Field(..., ge=0, le=28)
    start_date: datetime
    
    @validator('payment_amount')
    def validate_amount(cls, v):
        if v < 1_000_000:  # Minimum 1 USDC
            raise ValueError("Payment amount must be at least 1 USDC")
        return v


class CreateAgentRequest(BaseModel):
    """Request to create a new agent"""
    config: AgentConfig
    initial_funding: int = Field(..., gt=0)  # In USDC decimals
    user_signature: Optional[str] = None  # For verification
    
    class Config:
        json_schema_extra = {
            "example": {
                "config": {
                    "recipient_ens": "chidi.eth",
                    "recipient_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
                    "payment_amount": 50_000_000,
                    "source_chain_id": 1,
                    "destination_chain_id": 8453,
                    "frequency": "WEEKLY",
                    "day_of_execution": 5,
                    "start_date": "2026-02-13T09:00:00Z"
                },
                "initial_funding": 300_000_000
            }
        }


class CreateAgentResponse(BaseModel):
    """Response from agent creation"""
    success: bool
    agent_address: Optional[str]
    transaction_hash: Optional[str]
    estimated_next_execution: Optional[datetime]
    error: Optional[str]


# ============ Agent Status ============

class RecipientInfo(BaseModel):
    """Recipient information"""
    ens_name: str
    address: str


class AgentStatusResponse(BaseModel):
    """Agent status response"""
    agent_address: str
    owner: str
    recipient: RecipientInfo
    payment_amount: Decimal
    frequency: FrequencyType
    day_of_execution: int
    next_execution: datetime
    last_execution: Optional[datetime]
    balance_usdc: Decimal
    is_active: bool
    is_paused: bool
    execution_count: int
    payments_remaining: int
    source_chain: str
    destination_chain: str
    created_at: datetime


# ============ Fund Agent ============

class FundAgentRequest(BaseModel):
    """Request to fund an agent"""
    amount: int = Field(..., gt=0)
    
    @validator('amount')
    def validate_amount(cls, v):
        if v < 1_000_000:  # Minimum 1 USDC
            raise ValueError("Funding amount must be at least 1 USDC")
        return v


class FundAgentResponse(BaseModel):
    """Response from funding"""
    success: bool
    transaction_hash: Optional[str]
    new_balance: Optional[Decimal]
    error: Optional[str]


# ============ Update Agent ============

class UpdateAgentRequest(BaseModel):
    """Request to update agent configuration"""
    recipient_ens: Optional[str] = None
    recipient_address: Optional[str] = None
    payment_amount: Optional[int] = None
    frequency: Optional[FrequencyType] = None
    day_of_execution: Optional[int] = None


class UpdateAgentResponse(BaseModel):
    """Response from update"""
    success: bool
    transaction_hash: Optional[str]
    updated_fields: List[str]
    error: Optional[str]


# ============ Agent List ============

class AgentListItem(BaseModel):
    """Agent list item for dashboard"""
    agent_address: str
    recipient_ens: str
    payment_amount: Decimal
    frequency: str
    next_execution: datetime
    balance_usdc: Decimal
    is_active: bool
    is_paused: bool
    execution_count: int
    payments_remaining: int


class UserAgentsResponse(BaseModel):
    """Response with user's agents"""
    agents: List[AgentListItem]
    total_count: int


# ============ Payment History ============

class PaymentRecord(BaseModel):
    """Individual payment record"""
    id: int
    transaction_hash: Optional[str]
    amount: Decimal
    scheduled_time: datetime
    executed_time: Optional[datetime]
    status: str
    error_message: Optional[str]
    gas_used: Optional[int]
    bridge_fee: Optional[Decimal]


class PaymentHistoryResponse(BaseModel):
    """Payment history response"""
    payments: List[PaymentRecord]
    total_count: int


# ============ Bridge Quote ============

class BridgeQuoteRequest(BaseModel):
    """Request for bridge quote"""
    from_chain: ChainName
    to_chain: ChainName
    amount: int
    from_address: str
    to_address: str


class BridgeQuoteResponse(BaseModel):
    """Bridge quote response"""
    from_amount: Decimal
    to_amount: Decimal
    bridge_fee: Decimal
    estimated_time_seconds: int
    transaction_data: str
    provider: str