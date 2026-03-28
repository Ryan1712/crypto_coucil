# src/core/config.py
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    # LLM — 3 providers
    OPENAI_API_KEY: str
    ANTHROPIC_API_KEY: str
    GOOGLE_API_KEY: str

    # LLM models
    TECHNICAL_MODEL: str = "gpt-4o"
    RISK_MODEL: str = "claude-sonnet-4-6"
    MACRO_MODEL: str = "gemini-2.5-flash"
    PORTFOLIO_MODEL: str = "gpt-4o"
    LLM_TEMPERATURE: float = 0.3

    # Embeddings + Vector DB
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    CHROMA_PATH: str = "./chroma_db"

    # Tools
    TAVILY_API_KEY: str

    # Agent behaviour
    MAX_RETRY: int = 2
    RECURSION_LIMIT: int = 8
    MIN_CONSENSUS: int = 2

    # Signal thresholds
    EXTREME_FEAR_THRESHOLD: int = 25
    EXTREME_GREED_THRESHOLD: int = 75
    NEWS_BLACK_SWAN_THRESHOLD: int = -70
    MIN_RISK_REWARD: float = 1.5
    VOLUME_CONFIRM_RATIO: float = 0.8

    # Supported coins
    SUPPORTED_COINS: dict = {
        "Bitcoin (BTC)":  {"id": "bitcoin",  "symbol": "BTCUSDT"},
        "Ethereum (ETH)": {"id": "ethereum", "symbol": "ETHUSDT"},
        "Solana (SOL)":   {"id": "solana",   "symbol": "SOLUSDT"},
        "BNB":            {"id": "bnb",      "symbol": "BNBUSDT"},
    }

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()