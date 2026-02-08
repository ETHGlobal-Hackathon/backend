"""
Tests for agent creation and management
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_parse_intent():
    """Test natural language parsing"""
    
    response = client.post(
        "/api/v1/parse-intent",
        json={
            "natural_language": "Send $50 to chidi.eth every Friday from Ethereum to Base",
            "user_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["success"] == True
    assert data["parsed"]["recipient_ens"] == "chidi.eth"
    assert float(data["parsed"]["amount_usdc"]) == 50.0
    assert data["parsed"]["frequency"] == "WEEKLY"
    assert data["parsed"]["requires_bridge"] == True


def test_parse_intent_invalid():
    """Test parsing with invalid input"""
    
    response = client.post(
        "/api/v1/parse-intent",
        json={
            "natural_language": "gibberish",
            "user_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Should fail validation
    assert data["success"] == False or data["validation"]["sufficient_balance"] == False


def test_get_user_agents():
    """Test getting user's agents"""
    
    response = client.get(
        "/api/v1/users/0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb/agents"
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert "agents" in data
    assert isinstance(data["agents"], list)
    assert "total_count" in data


def test_get_user_stats():
    """Test getting user statistics"""
    
    response = client.get(
        "/api/v1/users/0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb/stats"
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert "total_agents" in data
    assert "active_agents" in data
    assert "total_payments_made" in data


@pytest.mark.asyncio
async def test_agent_lifecycle():
    """Test full agent lifecycle (requires actual blockchain connection)"""
    
    # This would require actual deployed contracts
    # Skipping for unit tests
    pass