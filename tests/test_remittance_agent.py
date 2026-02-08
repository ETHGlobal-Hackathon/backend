"""
Tests for RemittanceAgent
"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from agents.remittance_agent import RemittanceAgent, ParsedRemittanceIntent
from config import Settings


@pytest.fixture
def mock_settings():
    """Mock settings for testing"""
    settings = Mock(spec=Settings)
    settings.GROQ_API_KEY = "test_key"
    settings.OPENAI_API_KEY = None
    settings.DEFAULT_LLM_MODEL = "llama-3.1-70b-versatile"
    settings.TEMPERATURE = 0.1
    settings.MAX_TOKENS = 2000
    settings.SUPPORTED_CHAINS = ["ethereum", "base"]
    settings.CHAIN_IDS = {"ethereum": 1, "base": 8453}
    settings.USDC_ADDRESSES = {
        "ethereum": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
        "base": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
    }
    return settings


@pytest.mark.asyncio
async def test_parse_intent_weekly_payment(mock_settings):
    """Test parsing weekly payment intent"""
    agent = RemittanceAgent(mock_settings)
    
    # Mock LLM response
    mock_response = Mock()
    mock_response.content = """{
        "recipient": "chidi.eth",
        "recipient_type": "ens",
        "amount": 50.0,
        "frequency": "weekly",
        "source_chain": "ethereum",
        "destination_chain": "base",
        "bridge_required": true,
        "confidence": 0.95
    }"""
    
    with patch.object(agent.llm, 'ainvoke', return_value=mock_response):
        with patch.object(agent.ens_tool, 'resolve_ens', 
                         return_value="0x6cecfd38f2e831c4634721127888bbfaf526c5be"):
            
            result = await agent.parse_intent(
                "Send $50 to chidi.eth every Friday from Ethereum to Base",
                "0x123...",
                "ethereum"
            )
    
    assert result["recipient"] == "chidi.eth"
    assert result["amount"] == 50.0
    assert result["frequency"] == "weekly"
    assert result["interval_seconds"] == 604800
    assert result["bridge_required"] is True


@pytest.mark.asyncio
async def test_parse_intent_one_time_payment(mock_settings):
    """Test parsing one-time payment intent"""
    agent = RemittanceAgent(mock_settings)
    
    mock_response = Mock()
    mock_response.content = """{
        "recipient": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
        "recipient_type": "address",
        "amount": 100.0,
        "frequency": "once",
        "source_chain": "ethereum",
        "destination_chain": "ethereum",
        "bridge_required": false,
        "confidence": 0.98
    }"""
    
    with patch.object(agent.llm, 'ainvoke', return_value=mock_response):
        result = await agent.parse_intent(
            "Send $100 to 0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
            "0x123...",
            None
        )
    
    assert result["frequency"] == "once"
    assert result["interval_seconds"] is None
    assert result["bridge_required"] is False


@pytest.mark.asyncio
async def test_create_execution_plan_cross_chain(mock_settings):
    """Test creating execution plan for cross-chain transfer"""
    agent = RemittanceAgent(mock_settings)
    
    intent = {
        "recipient": "chidi.eth",
        "recipient_address": "0x6cecfd38f2e831c4634721127888bbfaf526c5be",
        "amount": 50.0,
        "frequency": "weekly",
        "source_chain": "ethereum",
        "destination_chain": "base",
        "bridge_required": True,
        "interval_seconds": 604800
    }
    
    # Mock LI.FI quote
    mock_quote = {
        "route": "Stargate",
        "estimate": {
            "executionDuration": 300,
            "gasCosts": [{"amountUSD": "0.05"}]
        }
    }
    
    with patch.object(agent.lifi_tool, 'get_quote', return_value=mock_quote):
        plan = await agent.create_execution_plan(intent, "0x123...")
    
    assert len(plan["steps"]) >= 4
    assert any(step["action"] == "bridge_tokens" for step in plan["steps"])
    assert plan["estimated_fees"]["total"] > 0


@pytest.mark.asyncio
async def test_estimate_transfer_fees_same_chain(mock_settings):
    """Test fee estimation for same-chain transfer"""
    agent = RemittanceAgent(mock_settings)
    
    estimate = await agent.estimate_transfer_fees(
        "ethereum",
        "ethereum",
        100.0
    )
    
    assert estimate["fees"]["bridge"] == 0
    assert estimate["route"] == "direct"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
