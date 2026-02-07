# AI Remittance Platform - Backend

FastAPI backend for the AI-driven cross-border remittance platform.

## Features

- 🤖 AI-powered natural language parsing (Claude/GPT/Groq)
- 🔗 Blockchain integration (Web3.py)
- 🌉 Cross-chain bridging (LI.FI)
- ⏰ Automated payment scheduling
- 📊 Payment tracking and history
- 🔒 Secure wallet management

## Quick Start

### 1. Install Dependencies
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
# Copy example env file
cp .env.example .env

# Edit .env with your values
nano .env
```

**Required Configuration:**
- `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` - For AI parsing
- `EXECUTOR_PRIVATE_KEY` - Wallet for executing payments
- `ETHEREUM_RPC_URL` (and other chain RPCs) - Blockchain connections
- `FACTORY_ADDRESS_*` - Your deployed factory contracts

### 3. Run Development Server
```bash
# Run with auto-reload
uvicorn app.main:app --reload --port 8000

# Or using the entry point
python -m app.main
```

Server will start at: `http://localhost:8000`

API docs available at: `http://localhost:8000/api/docs`

## Project Structure
```
backend/
├── app/
│   ├── main.py                 # FastAPI app entry point
│   ├── core/
│   │   ├── config.py           # Configuration management
│   │   └── database.py         # Database models and session
│   ├── models/
│   │   └── schemas.py          # Pydantic models for validation
│   ├── routes/
│   │   ├── remittance.py       # NL parsing and agent creation
│   │   ├── agents.py           # Agent management endpoints
│   │   └── users.py            # User-related endpoints
│   ├── agents/
│   │   ├── remittance_agent.py # LangGraph AI agent
│   │   └── tools.py            # Custom tools (ENS, balance checks)
│   └── services/
│       ├── blockchain_service.py   # Web3 interactions
│       ├── bridge_service.py       # LI.FI integration
│       └── scheduler.py            # Payment execution scheduler
├── requirements.txt
├── .env.example
└── README.md
```

## API Endpoints

### Remittance

**POST /api/v1/parse-intent**
- Parse natural language into structured config
- Input: `{"natural_language": "...", "user_address": "0x..."}`
- Output: Parsed intent with validation and cost estimates

**POST /api/v1/create-agent**
- Deploy new payment agent
- Input: Agent configuration + initial funding
- Output: Agent address and transaction hash

**POST /api/v1/bridge-quote**
- Get cross-chain bridge quote
- Input: Source/destination chains, amount
- Output: Quote with transaction data

### Agents

**GET /api/v1/agents/{address}**
- Get agent status and details

**POST /api/v1/agents/{address}/fund**
- Add USDC funding to agent

**PATCH /api/v1/agents/{address}**
- Update agent configuration

**POST /api/v1/agents/{address}/pause**
- Pause automatic payments

**POST /api/v1/agents/{address}/unpause**
- Resume automatic payments

**POST /api/v1/agents/{address}/deactivate**
- Permanently deactivate and withdraw funds

**GET /api/v1/agents/{address}/history**
- Get payment execution history

### Users

**GET /api/v1/users/{address}/agents**
- Get all agents for a user

**GET /api/v1/users/{address}/stats**
- Get user statistics

## AI Agent Workflow

The `RemittanceAgent` uses LangGraph for state management:
```
Input (Natural Language)
    ↓
Parse Node → Extract structured data
    ↓
Validate Parse Node → Check required fields
    ↓
Resolve ENS Node → Get recipient address
    ↓
Check Balances Node → Verify USDC and ETH
    ↓
Estimate Costs Node → Calculate fees
    ↓
Finalize Node → Build response
    ↓
Output (Structured Config)
```

## Payment Scheduler

The scheduler runs continuously and:

1. Checks database every hour for due payments
2. Validates execution conditions (time, day, balance)
3. Gets bridge quote if cross-chain
4. Executes payment on blockchain
5. Records result in database
6. Updates next execution time

### Manual Execution

For testing, you can manually trigger execution:
```python
from app.services.scheduler import PaymentScheduler

scheduler = PaymentScheduler()
result = await scheduler.execute_now("0xAGENT_ADDRESS")
```

## Database

Uses SQLAlchemy with async support.

**Development:** SQLite (`remittance.db`)  
**Production:** PostgreSQL (recommended)

### Migrations

For production, use Alembic for migrations:
```bash
# Install alembic
pip install alembic

# Initialize
alembic init alembic

# Create migration
alembic revision --autogenerate -m "Initial migration"

# Apply migration
alembic upgrade head
```

## Testing
```bash
# Run tests
pytest

# With coverage
pytest --cov=app --cov-report=html

# Specific test file
pytest tests/test_agents.py -v
```

## Production Deployment

### Using Docker
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Using Docker Compose
```yaml
version: '3.8'

services:
  backend:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql+asyncpg://user:pass@db:5432/remittance
    depends_on:
      - db
    env_file:
      - .env
  
  db:
    image: postgres:15
    environment:
      POSTGRES_DB: remittance
      POSTGRES_USER: user
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
```

### Environment Variables for Production
```bash
DEBUG=False
ENVIRONMENT=production
DATABASE_URL=postgresql+asyncpg://user:pass@host/db
LOG_LEVEL=WARNING
```

## Security Best Practices

1. **Private Keys:** 
   - Never commit private keys
   - Use environment variables
   - Consider using AWS KMS or HashiCorp Vault

2. **Rate Limiting:**
   - Implement rate limiting (use Redis + slowapi)
   - Protect against DOS attacks

3. **Input Validation:**
   - All inputs validated via Pydantic
   - Sanitize user-provided data

4. **Database:**
   - Use connection pooling
   - Implement query timeouts
   - Regular backups

## Monitoring

Recommended monitoring stack:

- **Logging:** Python logging + CloudWatch/DataDog
- **Metrics:** Prometheus + Grafana
- **Errors:** Sentry
- **Uptime:** UptimeRobot

## Troubleshooting

### LLM Parse Errors

If AI parsing fails:
1. Check API key is valid
2. Verify LLM_PROVIDER matches your key
3. Check API quotas/limits
4. Review prompt in `agents/tools.py`

### Blockchain Connection Issues

If Web3 calls fail:
1. Verify RPC URLs are accessible
2. Check rate limits on RPC providers
3. Try alternative RPC endpoints
4. Ensure contract addresses are correct

### Scheduler Not Running

If payments don't execute:
1. Check scheduler logs
2. Verify executor wallet has ETH for gas
3. Ensure agents have USDC balance
4. Check execution time window settings

## Support

For issues or questions:
1. Check logs: `tail -f app.log`
2. Review API docs: `/api/docs`
3. Test endpoints with Swagger UI
4. Enable DEBUG mode for detailed errors

## License

MIT License