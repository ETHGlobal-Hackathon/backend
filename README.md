# AI Cross-Chain Remittance Backend

AI-powered backend for natural language cross-chain remittances using LangGraph, LI.FI, and Circle CCTP.

## 🏗️ Architecture

```
User → FastAPI → RemittanceAgent → LangGraph Workflow
                      ↓
            ┌─────────┴─────────┐
            ↓                   ↓
      ComplianceAgent    Specialized Tools
            ↓                   ↓
     ┌──────┴────┬──────────────┴────────┐
     ↓           ↓            ↓          ↓
  ENS Tool   LI.FI Tool  Circle CCTP  Web3 Tool
     ↓           ↓            ↓          ↓
  Ethereum   Bridge API   USDC API   Smart Contracts
```

## 🚀 Features

- **Natural Language Processing**: Parse remittance requests in plain English
- **Multi-Chain Support**: Ethereum, Base, Polygon, Arbitrum, Optimism
- **Cross-Chain Bridging**: Automated routing via LI.FI
- **Circle CCTP**: Native USDC transfers across chains
- **Compliance Checks**: KYC/AML validation, transaction limits
- **Recurring Payments**: Daily, weekly, or monthly schedules
- **ENS Integration**: Send to ENS names (e.g., vitalik.eth)

## 📋 Prerequisites

- Python 3.10+
- API Keys:
  - Groq or OpenAI (for LLM)
  - Alchemy (for blockchain RPC)
  - Circle (optional, for CCTP)

## 🛠️ Setup

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your API keys
```

Required variables:
- `GROQ_API_KEY` or `OPENAI_API_KEY`
- `ALCHEMY_API_KEY`
- `REMITTANCE_VAULT_ADDRESS`
- `AGENT_FACTORY_ADDRESS`

### 3. Run the Server

```bash
# Development
uvicorn app.main:app --reload

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The API will be available at:
- API: `http://localhost:8000`
- Docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/api/v1/health`

## 📡 API Endpoints

### POST /api/v1/remittance/send
Process a natural language remittance request.

```bash
curl -X POST http://localhost:8000/api/v1/remittance/send \
  -H "Content-Type: application/json" \
  -d '{
    "user_input": "Send $50 to chidi.eth every Friday from Ethereum to Base",
    "user_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
    "source_chain": "ethereum"
  }'
```

Response:
```json
{
  "success": true,
  "message": "Remittance plan created successfully",
  "intent": {
    "recipient": "chidi.eth",
    "recipient_type": "ens",
    "amount": 50.0,
    "frequency": "weekly",
    "source_chain": "ethereum",
    "destination_chain": "base",
    "bridge_required": true
  },
  "plan": {
    "steps": [...],
    "estimated_fees": {
      "gas": 0.011,
      "bridge": 0.05,
      "total": 0.061
    },
    "estimated_time": "5 minutes"
  }
}
```

### POST /api/v1/remittance/parse
Parse intent without execution.

### POST /api/v1/remittance/plan
Create execution plan from parsed intent.

### POST /api/v1/remittance/execute
Execute a remittance plan.

### GET /api/v1/remittance/status/{plan_id}
Get status of a plan.

### GET /api/v1/remittance/estimate
Estimate fees for a transfer.

## 🤖 AI Agents

### RemittanceAgent
Main orchestrator that parses natural language and coordinates execution.

**Capabilities:**
- Intent parsing using LLM
- Plan creation with cost estimates
- Multi-step execution coordination

### ComplianceAgent
Validates transactions against regulatory requirements.

**Checks:**
- Amount limits (min/max)
- User KYC verification
- Daily/monthly limits
- Sanctions screening
- Chain support validation

## 🔧 Tools

### ENSTool
- Resolve ENS names to addresses
- Reverse lookup addresses to names
- Generate ENS namehashes

### LiFiBridgeTool
- Get cross-chain bridge quotes
- Find optimal routes
- Estimate bridge costs and time

### CircleCCTPTool
- Initiate USDC transfers via Circle CCTP
- Track transfer status
- Handle attestations

### Web3Tool
- Multi-chain RPC connections
- Balance queries
- Gas estimation
- Contract interactions

## 📊 LangGraph Workflow

The workflow follows this state machine:

```
Parse → Validate → Plan → Execute → Confirm
  ↓         ↓        ↓       ↓        ↓
[Error handling at each stage]
```

**Stages:**
1. **Parse**: Natural language → structured intent
2. **Validate**: Compliance and security checks
3. **Plan**: Create execution steps with costs
4. **Execute**: Deploy agent and initiate transfers
5. **Confirm**: Verify and monitor completion

## 🧪 Testing

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=app --cov=agents --cov=workflows

# Run specific test
pytest tests/test_remittance_agent.py
```

## 🔒 Security Considerations

1. **API Keys**: Never commit `.env` file
2. **User Verification**: KYC required in production
3. **Transaction Limits**: Enforced at multiple levels
4. **Sanctions Screening**: Check addresses against OFAC lists
5. **Rate Limiting**: Add rate limits in production
6. **Signature Validation**: Verify user signatures for execution

## 📈 Monitoring

Health check endpoints:
- `/api/v1/health`: Basic health check
- `/api/v1/health/detailed`: System metrics (CPU, memory, disk)

## 🚧 Production Deployment

### Environment Setup
```bash
export ENVIRONMENT=production
export GROQ_API_KEY=prod_key_here
# ... other production configs
```

### Docker (Optional)
```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Nginx Reverse Proxy
```nginx
location /api/ {
    proxy_pass http://localhost:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
}
```

## 📝 Environment Variables Reference

| Variable | Required | Description |
|----------|----------|-------------|
| `GROQ_API_KEY` | Yes* | Groq API key for LLM |
| `OPENAI_API_KEY` | Yes* | OpenAI API key (alternative to Groq) |
| `ALCHEMY_API_KEY` | Yes | Alchemy API key for blockchain RPC |
| `REMITTANCE_VAULT_ADDRESS` | Yes | Deployed vault contract address |
| `AGENT_FACTORY_ADDRESS` | Yes | Deployed factory contract address |
| `CIRCLE_API_KEY` | No | Circle API key for CCTP |
| `ENVIRONMENT` | No | `development` or `production` |

*At least one LLM API key is required

## 🤝 Integration with Smart Contracts

The backend integrates with three main contracts:

1. **RemittanceVault**: Manages remittance plans and executions
2. **AgentFactory**: Deploys autonomous agent contracts
3. **Agent**: Individual agent instances for users

Contract ABIs are included in the `documents` folder.

## 📚 Additional Resources

- [LangGraph Documentation](https://python.langchain.com/docs/langgraph)
- [LI.FI API Docs](https://docs.li.fi/)
- [Circle CCTP Docs](https://developers.circle.com/stablecoins/docs/cctp-getting-started)
- [Groq API Docs](https://console.groq.com/docs)

## 🐛 Troubleshooting

### LLM Not Responding
- Check API key is set correctly
- Verify network connectivity
- Check rate limits

### Blockchain RPC Errors
- Verify Alchemy API key
- Check chain is supported
- Ensure sufficient RPC credits

### ENS Resolution Failing
- Confirm name ends with .eth
- Check Ethereum mainnet connection
- Verify ENS registry address

## 📄 License

MIT License - See LICENSE file for details

## 👥 Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests for new features
4. Submit a pull request

## 📞 Support

For issues or questions:
- Open a GitHub issue
- Contact: support@yourproject.com
