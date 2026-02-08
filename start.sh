#!/bin/bash
# Quick start script for AI Remittance Backend

set -e

echo "🚀 AI Cross-Chain Remittance Backend - Quick Start"
echo "=================================================="

# Check Python version
echo "📋 Checking Python version..."
python --version

# Create virtual environment if it doesn't exist
# if [ ! -d "venv" ]; then
#     echo "🔧 Creating virtual environment..."
#     #python -m venv venv
# fi

# # Activate virtual environment
# echo "✨ Activating virtual environment..."
# #source venv/bin/activate
# venv\Scripts\activate

# Install dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "⚠️  No .env file found. Creating from template..."
    cp .env.example .env
    echo "📝 Please edit .env file with your API keys before running the server"
    echo "Required: GROQ_API_KEY or OPENAI_API_KEY, ALCHEMY_API_KEY"
    exit 1
fi

# Validate configuration
echo "🔍 Validating configuration..."
python -c "from config import validate_settings; validate_settings()" || {
    echo "❌ Configuration validation failed. Please check your .env file"
    exit 1
}

echo "✅ Setup complete!"
echo ""
echo "To start the server, run:"
echo "  source venv/bin/activate"
echo "  uvicorn app.main:app --reload"
echo ""
echo "The API will be available at:"
echo "  - API: http://localhost:8000"
echo "  - Docs: http://localhost:8000/docs"
echo "  - Health: http://localhost:8000/api/v1/health"
