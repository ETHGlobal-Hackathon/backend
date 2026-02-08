# AI Cross-Chain Remittance Backend - Project Structure

```
backend/
├── app/                              # FastAPI application
│   ├── __init__.py
│   ├── main.py                       # FastAPI app entry point
│   ├── dependencies.py               # Dependency injection
│   └── routes/                       # API endpoints
│       ├── __init__.py
│       ├── health.py                 # Health check endpoints
│       └── remittance.py             # Remittance endpoints
│
├── agents/                           # AI agents
│   ├── __init__.py
│   ├── remittance_agent.py          # Main orchestration agent
│   ├── compliance_agent.py          # KYC/AML validation
│   └── tools.py                     # Specialized tools (ENS, LI.FI, Circle, Web3)
│
├── workflows/                        # LangGraph workflows
│   ├── __init__.py
│   └── remittance_graph.py          # State machine workflow
│
├── tests/                           # Test suite
│   ├── __init__.py
│   └── test_remittance_agent.py    # Agent tests
│
├── config.py                        # Configuration & settings
├── requirements.txt                 # Python dependencies
├── .env.example                     # Environment template
├── README.md                        # Documentation
├── start.sh                         # Quick start script
└── .gitignore                       # Git ignore rules
```

## Component Descriptions

### app/
FastAPI application with REST API endpoints.

**main.py**: Application entry point with CORS, routing, lifecycle management
**dependencies.py**: Dependency injection for agents and settings
**routes/health.py**: System health monitoring endpoints
**routes/remittance.py**: Core remittance API endpoints

### agents/
AI agents powered by LLMs for intelligent task execution.

**remittance_agent.py**: 
- Parses natural language into structured intents
- Creates execution plans with cost estimates
- Orchestrates multi-step workflows
- Integrates with blockchain tools

**compliance_agent.py**:
- KYC/AML validation
- Transaction limit checks
- Sanctions screening
- Regulatory compliance

**tools.py**:
- ENSTool: ENS name resolution
- LiFiBridgeTool: Cross-chain bridge quotes
- CircleCCTPTool: Circle USDC transfers
- Web3Tool: Blockchain interactions

### workflows/
LangGraph state machine for orchestrating complex workflows.

**remittance_graph.py**:
- Multi-stage workflow: Parse → Validate → Plan → Execute → Confirm
- Error handling at each stage
- Conditional routing based on state

### tests/
Pytest-based test suite with async support.

## Data Flow

```
1. User Input (Natural Language)
   ↓
2. FastAPI Endpoint (/api/v1/remittance/send)
   ↓
3. RemittanceAgent.parse_intent()
   ↓
4. LLM (Groq/OpenAI) → Structured Intent
   ↓
5. ComplianceAgent.validate_transaction()
   ↓
6. RemittanceAgent.create_execution_plan()
   ↓
7. Tools (ENS, LI.FI, Web3) → Plan Details
   ↓
8. LangGraph Workflow Execution
   ↓
9. Smart Contract Interaction (AgentFactory, RemittanceVault)
   ↓
10. Response to User
```

## API Flow Example

```
POST /api/v1/remittance/send
{
  "user_input": "Send $50 to chidi.eth every Friday",
  "user_address": "0x123...",
  "source_chain": "ethereum"
}

→ RemittanceAgent parses with LLM
→ ComplianceAgent validates
→ LiFiTool gets bridge quote
→ ENSTool resolves chidi.eth
→ Create execution plan
→ Return plan to user

Response:
{
  "success": true,
  "intent": {...},
  "plan": {
    "steps": [...],
    "estimated_fees": {...}
  }
}
```

## Configuration Hierarchy

```
Environment Variables (.env)
    ↓
Settings (config.py)
    ↓
Dependencies (app/dependencies.py)
    ↓
Agents & Tools
    ↓
API Routes
```

## Key Technologies

- **FastAPI**: Modern async web framework
- **LangGraph**: Workflow orchestration
- **LangChain**: LLM integration
- **Groq/OpenAI**: Language models
- **Web3.py**: Blockchain interactions
- **Pydantic**: Data validation
- **Aiohttp**: Async HTTP client

## Environment Variables Priority

1. System environment variables
2. .env file
3. Default values in Settings class

## Testing Strategy

- Unit tests for individual agents
- Integration tests for workflows
- Mocked LLM responses for deterministic tests
- Async test support with pytest-asyncio

## Error Handling

Each layer has error handling:
- API: FastAPI HTTPException
- Agents: Try-catch with logging
- Workflow: State-based error tracking
- Tools: Graceful degradation

## Logging

Structured logging at all levels:
- INFO: Normal operations
- WARNING: Validation failures
- ERROR: Exceptions with stack traces

## Security Layers

1. API key validation
2. Address checksum verification
3. Amount limit enforcement
4. Compliance checks
5. Signature validation (for execution)
