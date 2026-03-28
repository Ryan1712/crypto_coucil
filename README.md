# 🏛️ Crypto Council — Multi-LLM Crypto Analyst Agent

An AI-powered crypto analysis system where **3 different LLMs debate** to generate trading recommendations.

> Built as a capstone project for an AI Agent Development course
> Educational purposes only — not financial advice.

---

## How it works

Instead of one LLM pretending to be multiple analysts, Crypto Council uses **3 genuinely different LLMs** with distinct personalities arguing about the same market data:
```
Market Data (5 APIs)
        │
        ▼
┌───────────────────────────────────────┐
│  node_data_fetch                      │
│  CoinGecko + Binance + Futures +      │
│  Fear&Greed + Tavily + ChromaDB RAG   │
└───────────────────────────────────────┘
        │
        ├─────────────────┬─────────────────┐
        ▼                 ▼                 ▼
  🔵 Technical       🟡 Risk           🟢 Macro
    GPT-4o           Claude            Gemini
  Chart & numbers  Protect capital   Market cycles
        │                 │                 │
        └─────────────────┴─────────────────┘
                          │
                    node_debate
                  Consensus scoring
                          │
               ⏸ Human-in-the-loop
                  Confirm / Override
                          │
                  node_portfolio
                  Final decision
                  Entry / SL / TP
```
<img width="545" height="594" alt="image" src="https://github.com/user-attachments/assets/5b6e659a-69a1-4515-9ef7-381cf382a872" />


---

## Features

- **Multi-LLM debate** — GPT-4o (Technical) + Claude (Risk) + Gemini (Macro)
- **Parallel execution** — 3 analysts run simultaneously
- **Consensus scoring** — signal only when 2/3 analysts agree
- **Conditional retry** — if consensus < 2/3, re-fetch data with different query
- **Human-in-the-loop** — review debate before final decision
- **MemorySaver checkpoint** — resume last session without re-fetching
- **Multi-coin** — BTC, ETH, SOL, BNB
- **RAG knowledge base** — 2 ChromaDB collections (strategies + risk rules)
- **5 real APIs** — no mock data

---

## Tech Stack

| Package | Purpose |
|---------|---------|
| `langgraph` | Graph orchestration |
| `langchain-openai` | GPT-4o — Technical Analyst + Portfolio Manager |
| `langchain-anthropic` | Claude — Risk Analyst |
| `langchain-google-genai` | Gemini — Macro Analyst |
| `langchain-chroma` + `chromadb` | Vector DB (RAG) |
| `tavily-python` | News search |
| `requests` + `numpy` | API calls + indicator math |
| `gradio` | UI |

---

## Setup

### 1. Clone
```bash
git clone https://github.com/Ryan1712/crypto_coucil.git
cd crypto_coucil
```

### 2. Virtual environment
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Environment variables
```bash
cp .env.example .env
```

Edit `.env`:
```
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
GOOGLE_API_KEY=AI...
TAVILY_API_KEY=tvly-...
```

| Key | Where to get | Free? |
|-----|-------------|-------|
| `OPENAI_API_KEY` | [platform.openai.com](https://platform.openai.com) | ~$0.004/run |
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) | $5 credit on signup |
| `GOOGLE_API_KEY` | [aistudio.google.com](https://aistudio.google.com) | $5 credit on signup |
| `TAVILY_API_KEY` | [app.tavily.com](https://app.tavily.com) | 1,000 searches/month |

### 5. Run
```bash
python main.py
```

Open `http://localhost:7860`

---

## Validate Graph Structure
```bash
python src/graph_validator.py
```

Expected output:
```
=======================================================
  CRYPTO COUNCIL — Graph Validator
=======================================================
--- ASCII Graph ---
...
--- Mermaid Diagram ---
...
--- Running Tests ---

  ✅ Min 3 nodes
  ✅ node_data_fetch exists
  ✅ node_technical exists
  ✅ node_risk exists
  ✅ node_macro exists
  ✅ node_debate exists
  ✅ node_portfolio exists
  ✅ Conditional edge exists
  ✅ All paths end at __end__
  ✅ 3 analysts parallel after data_fetch
  ✅ Debate receives from 3 analysts
  ✅ Low consensus (1/3) → retry
  ✅ Good consensus (2/3) → proceed
  ✅ Loop bound ≤ MAX_RETRY (2)
  ✅ HITL before node_portfolio

  Results: 15 passed, 0 failed
=======================================================
```

---

## Project Structure
```
crypto_council/
├── main.py
├── .env
├── requirements.txt
├── data/
│   ├── strategies.txt        # RAG KB: trading strategies (6 docs)
│   └── risk_rules.txt        # RAG KB: risk management rules (6 docs)
└── src/
    ├── core/
    │   ├── config.py         # settings, model names, thresholds
    │   └── state.py          # AgentState + all Pydantic schemas
    ├── tools/
    │   ├── price_fetcher.py  # CoinGecko + Binance (with fallback)
    │   ├── indicator_calc.py # RSI, StochRSI, EMA, MACD, BB, ATR
    │   ├── derivatives_fetcher.py  # Funding rate, L/S ratio, OI
    │   ├── news_fetcher.py   # Tavily search
    │   ├── fear_greed.py     # Fear & Greed API
    │   └── vector_store.py   # ChromaDB: 2 collections
    ├── analysts/
    │   ├── data_fetch.py     # Node 1: fetch all data + RAG + news scoring
    │   ├── technical.py      # Node 2: GPT-4o Technical Analyst
    │   ├── risk.py           # Node 3: Claude Risk Analyst
    │   ├── macro.py          # Node 4: Gemini Macro Analyst
    │   ├── debate.py         # Node 5: consensus scoring (0 LLM)
    │   └── portfolio.py      # Node 6: GPT-4o Portfolio Manager
    ├── graph.py              # LangGraph: nodes + edges + compile
    ├── graph_validator.py    # graph export + 15 structural tests
    └── ui/
        └── gradio_app.py     # Gradio UI: 3 tabs
```

---

## The 3 Analysts

### 🔵 Technical Analyst — GPT-4o
Analyzes price action, indicators, and chart patterns only.
Cites specific numbers. If setup is unclear → WATCH, not BUY.

**Inputs:** RSI, Stochastic RSI, EMA cross (9/21), MACD, Bollinger Bands,
volume ratio, support/resistance, ATR, macro trend (EMA200 daily)

### 🟡 Risk Analyst — Claude Sonnet
Job is to find reasons NOT to enter a position.
Focuses on: funding rate traps, liquidation risk, R:R ratio, drawdown scenarios.
Only agrees to BUY when R:R > 2.0 and no overleveraged long.

**Inputs:** Funding rate, Long/Short ratio, Open Interest, Fear & Greed, ATR, support levels

### 🟢 Macro Analyst — Gemini Flash
Thinks in weeks and months, not hours.
Identifies where we are in the 4-year BTC halving cycle.
Never repeats RSI/MACD — adds context the other two analysts don't have.

**Inputs:** Fear & Greed cycle, halving position, DXY, institutional flow, news sentiment

---

## Consensus Logic
```python
# Pure Python — no LLM

signals = [technical.signal, risk.signal, macro.signal]
verdict = most_common(signals)
consensus_score = count(verdict in signals)

if consensus_score == 3: confidence = "HIGH"
elif consensus_score == 2: confidence = "MEDIUM"
else:
    verdict = "WATCH"  # 3 different signals = unclear market
    confidence = "LOW"

# If consensus < 2/3 → retry data fetch with different query (max 2x)
# If consensus >= 2/3 → proceed to HITL + Portfolio Manager
```

---

## Supported Coins

| Display | CoinGecko ID | Binance Symbol |
|---------|-------------|----------------|
| Bitcoin (BTC) | `bitcoin` | `BTCUSDT` |
| Ethereum (ETH) | `ethereum` | `ETHUSDT` |
| Solana (SOL) | `solana` | `SOLUSDT` |
| BNB | `bnb` | `BNBUSDT` |

---

## Disclaimer

This project is for **educational and research purposes only**.

- Not intended for real trading or investment decisions
- No investment advice provided
- Past performance does not indicate future results
- Always do your own research before making financial decisions

---

## Lessons Covered

| Lesson | Concept | Where |
|--------|---------|-------|
| L1 | PromptTemplate + Pydantic structured output | `analysts/*.py`, `core/state.py` |
| L2 | RAG + Embeddings + ChromaDB | `vector_store.py`, `data_fetch.py` |
| L3 | Tool calling (5 real APIs) | `tools/` |
| L4 | LangGraph: parallel nodes, fan-in, conditional edge, HITL, checkpoint | `graph.py` |
