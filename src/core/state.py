# src/core/state.py
from typing import Optional
from pydantic import BaseModel


class MarketData(BaseModel):
    price_usd: float = 0.0
    change_24h_pct: float = 0.0
    volume_24h: float = 0.0
    market_cap: float = 0.0
    high_24h: float = 0.0
    low_24h: float = 0.0


class TechnicalIndicators(BaseModel):
    rsi: float = 50.0
    rsi_divergence: str = "NONE"
    stoch_rsi: float = 50.0
    stoch_rsi_signal: str = "neutral"
    ema_cross: str = "neutral"
    macd_signal: str = "neutral"
    bb_position: str = "inside"
    volume_ratio: float = 1.0
    mid_trend: str = "SIDEWAYS"
    macro_trend: str = "BULL"
    nearest_support: float = 0.0
    nearest_resistance: float = 0.0
    atr: float = 0.0


class DerivativesData(BaseModel):
    funding_rate: float = 0.0
    funding_label: str = "neutral"
    long_short_ratio: float = 1.0
    ls_label: str = "neutral"
    open_interest: float = 0.0
    oi_change_pct: float = 0.0


class NewsItem(BaseModel):
    title: str = ""
    snippet: str = ""
    sentiment: str = "neutral"


class MarketSnapshot(BaseModel):
    coin: str = "bitcoin"
    symbol: str = "BTCUSDT"
    display_name: str = "Bitcoin (BTC)"
    market_data: Optional[MarketData] = None
    indicators: Optional[TechnicalIndicators] = None
    derivatives: Optional[DerivativesData] = None
    fear_greed_score: int = 50
    fear_greed_label: str = "Neutral"
    news_items: list[NewsItem] = []
    news_sentiment_score: int = 0
    matched_strategies: list[dict] = []
    matched_risk_rules: list[dict] = []


class AnalystOpinion(BaseModel):
    analyst: str = ""
    llm_model: str = ""
    signal: str = "HOLD"
    confidence: int = 50
    reasoning: str = ""
    key_factors: list[str] = []
    concerns: list[str] = []


class ConsensusResult(BaseModel):
    verdict: str = "HOLD"
    consensus_score: int = 0
    confidence: str = "LOW"
    agree_on: list[str] = []
    key_disagreement: str = ""
    debate_summary: str = ""


class PortfolioDecision(BaseModel):
    action: str = "HOLD"
    position_size_pct: float = 0.0
    entry_price: float = 0.0
    stop_loss: float = 0.0
    take_profit_1: float = 0.0
    take_profit_2: float = 0.0
    risk_reward: float = 0.0
    final_reasoning: str = ""


class AgentState(BaseModel):
    # User input
    coin: str = "bitcoin"
    symbol: str = "BTCUSDT"
    display_name: str = "Bitcoin (BTC)"
    user_risk: str = "moderate"

    # Node data_fetch output
    market: Optional[MarketSnapshot] = None

    # Parallel analysts
    technical_opinion: Optional[AnalystOpinion] = None
    risk_opinion: Optional[AnalystOpinion] = None
    macro_opinion: Optional[AnalystOpinion] = None

    # Debate output
    consensus: Optional[ConsensusResult] = None
    debate_log: str = ""

    # HITL
    user_confirmed: bool = False
    user_override: str = ""

    # Portfolio output
    decision: Optional[PortfolioDecision] = None

    # Loop control
    retry_count: int = 0
    errors: list[str] = []