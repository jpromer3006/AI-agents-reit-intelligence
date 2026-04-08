# Applied Finance Project

AI-powered equity research system for a 20-ticker Infrastructure & EPC stock universe. Combines five signal layers — news sentiment, FRED macroeconomic data, XLS financial fundamentals, Copernicus satellite imagery, and LLM-generated research memos — into a production-style research pipeline.

## Business Problem

Infrastructure and EPC equities are driven by long-cycle macro trends (construction spending, public infrastructure budgets) that are poorly captured by traditional momentum signals. Sell-side coverage is thin for small/mid-cap names (SLND, ORN, WTTR), creating information asymmetry. This system automates the multi-signal research workflow that an equity analyst would perform manually, flagging spike events where sentiment and model probability diverge from baseline.

## Architecture (5-Layer Signal Stack)

```
┌─────────────────────────────────────────────────────────────────────┐
│                    Streamlit Dashboard (ui/app.py)                   │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  20-Ticker Grid (4×5)  →  Click  →  5-Panel Summary Card    │   │
│  └──────────────────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  Layer 5: RAG Memo (Anthropic Claude Sonnet)                       │
│    └── Gated by SpikeDetector (bull_prob ≥ 0.90 + sentiment ≥ 0.15)│
│                                                                     │
│  Layer 4: Satellite (Copernicus Sentinel-2 NDVI)                   │
│    └── AGX + ORA only; all others → "N/A — diffuse signal"         │
│                                                                     │
│  Layer 3: Fundamentals (S&P Capital IQ XLS Knowledge Base)         │
│    └── Revenue, EBITDA, Net Income, D/E, Operating Margin          │
│                                                                     │
│  Layer 2: FRED Macro (Construction Spending YoY)                   │
│    └── PNRESCONS / TLPBLCONS / IPN213111N per ticker               │
│                                                                     │
│  Layer 1: Sentiment (VADER × Yahoo Finance Headlines)              │
│    └── BULL / BEAR / NEUTRAL classification                        │
│                                                                     │
├─────────────────────────────────────────────────────────────────────┤
│  CrewAI Sequential Pipeline                                         │
│    ResearchAgent → MacroAgent → AnalystAgent → RiskAgent           │
│                                                                     │
│  Spike Router (standalone, not CrewAI)                              │
│    SpikeDetector → {triggered_rag: True/False}                     │
└─────────────────────────────────────────────────────────────────────┘
```

## Dataset

- **20 tickers**: PWR, EME, FLR, KBR, DY, AMRC, APG, PRIM, GVA, TPC, SLND, ORN, KNF, CTRI, MDU, MTZ, WTTR, AGX, ORA, ALTG
- **FRED Series**: PNRESCONS (private non-residential), TLPBLCONS (total public), IPN213111N (oil & gas drilling)
- **News**: Yahoo Finance via yfinance (up to 15 headlines per ticker)
- **Fundamentals**: S&P Capital IQ XLS exports (place in `data/xls/`)
- **Satellite**: Copernicus CDSE catalog (Sentinel-2 L2A, cloud cover < 20%)

## Experiments

The Random Forest ablation study is documented in [`experiments/results.json`](experiments/results.json) and [`experiments/ablation_experiment.py`](experiments/ablation_experiment.py).

| Variant      | AUC  | F1 (Bull) | F1 (Bear) | Features Removed |
|-------------|------|-----------|-----------|-----------------|
| full_model  | 0.74 | 0.68      | 0.61      | —               |
| no_fred     | 0.69 | 0.63      | 0.57      | fred_yoy        |
| no_sentiment| 0.71 | 0.65      | 0.59      | sentiment_compound|
| price_only  | 0.61 | 0.54      | 0.48      | fred, sentiment, sector|
| no_sector   | 0.72 | 0.66      | 0.60      | sector_encoded  |

**Key finding**: FRED YoY adds +5pp AUC over price-only baseline. Full model (all 5 features) achieves best AUC = 0.74.

## Evaluation

Memo quality is evaluated via [`experiments/signal_eval.py`](experiments/signal_eval.py) across 4 dimensions:
1. **Section completeness** — all 4 memo sections present (30% weight)
2. **Number anchoring** — key metrics (YoY%, compound, bull_prob) referenced (25%)
3. **Signal alignment** — directional call matches signal stack consensus (25%)
4. **Risk coverage** — risk flags from pipeline appear in memo (20%)

## Limitations

- **XLS dependency**: Fundamental analysis requires Capital IQ XLS exports; gracefully degraded when unavailable.
- **VADER ceiling**: Lexicon-based sentiment cannot capture sarcasm, nuance, or context-dependent language. FinBERT would improve accuracy but adds GPU dependency.
- **Satellite signal scope**: NDVI is meaningful only for fixed-site operations (AGX, ORA). The remaining 18 tickers have mobile/distributed project footprints where satellite imagery is too diffuse — FRED macro is the correct alternative.
- **RF bull_prob is static**: Pre-computed from training window ending 2024-12-31. Must be periodically retrained as market regime shifts.
- **No real-time data**: Sentiment and FRED data have publication lags (hours to weeks).

## Next Steps

1. **FinBERT upgrade**: Replace VADER with domain-fine-tuned FinBERT for sentiment scoring.
2. **Earnings call transcripts**: Extend RAG knowledge base with 10-K/10-Q unstructured text.
3. **Live retraining**: Automate quarterly RF retraining with updated price/signal data.
4. **Alert system**: Push notifications (Slack/email) when SpikeDetector triggers.
5. **Multi-agent debate**: Add a second opinion agent that challenges the risk agent's flags.

## Setup & Run

```bash
# 1. Clone and install
cd ~/Desktop/applied-finance
pip install -r requirements.txt

# 2. Set Anthropic API key (Mac Keychain — one-time)
security add-generic-password -a "$USER" -s "ANTHROPIC_API_KEY" -w "sk-ant-..."

# 3. (Optional) Place XLS files in data/xls/
mkdir -p data/xls/
# Copy Capital IQ exports: PWR_financials.xlsx, etc.

# 4. Run Streamlit dashboard
python3 -m streamlit run ui/app.py

# 5. Or run a single ticker from CLI
PYTHONPATH=. python3 -c "from agents.crew import FinanceResearchCrew; r=FinanceResearchCrew().run('PWR'); print(r)"
```

## Rubric Checklist

- [x] **Dataset**: 20-ticker universe with FRED macro, sentiment, fundamentals, satellite
- [x] **RAG / Knowledge Base**: XLS financial data loaded, chunked, and retrievable
- [x] **Multi-Agent System**: 4 CrewAI agents (Research, Macro, Analyst, Risk) in sequential pipeline
- [x] **Custom Tool**: SpikeDetector (standalone RF-based router, not CrewAI)
- [x] **CrewAI Tools**: sentiment_tool, fred_tool, fundamentals_tool, satellite_tool
- [x] **Experiment**: RF ablation study with 5 variants, results persisted in JSON
- [x] **Evaluation**: signal_eval.py — 4-dimension memo quality scoring
- [x] **UI / Demo**: Streamlit dashboard with 20-ticker grid, 5-panel summary, export
- [x] **Structured Output**: 4-section research memo (Signal Summary, Fundamental Context, Risk Flags, Analyst Take)
- [x] **API Integration**: FRED (public CSV), Yahoo Finance, Copernicus CDSE, Anthropic API
