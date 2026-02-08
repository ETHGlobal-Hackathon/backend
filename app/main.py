"""
FastAPI main application for AI-powered cross-chain remittance system.
Orchestrates agent workflows for parsing natural language requests and executing blockchain transactions.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn
import logging

from app.routes import remittance, health, onboarding, user
from app.dependencies import get_settings
from config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for startup/shutdown events"""
    logger.info("🚀 Starting AI Remittance Backend...")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Supported chains: {settings.SUPPORTED_CHAINS}")
    yield
    logger.info("👋 Shutting down AI Remittance Backend...")


# Initialize FastAPI app
app = FastAPI(
    title="AI Cross-Chain Remittance API",
    description="Natural language interface for cross-chain remittances using AI agents",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(remittance.router, prefix="/api/v1", tags=["remittance"])
app.include_router(onboarding.router, prefix="/api/v1", tags=["onboarding"])
app.include_router(user.router, prefix="/api/v1", tags=["user"])


@app.get("/")
async def root():
    """Root endpoint with API info"""
    return {
        "service": "AI Cross-Chain Remittance API",
        "version": "1.0.0",
        "status": "operational",
        "docs": "/docs",
        "health": "/api/v1/health"
    }


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.ENVIRONMENT == "development",
        log_level="info"
    )
