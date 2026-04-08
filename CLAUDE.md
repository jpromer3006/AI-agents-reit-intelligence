# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AI equity research system for a 20-ticker Infrastructure & EPC stock universe. Five signal layers feed a sequential CrewAI agent pipeline that produces structured research memos.

## Architecture

```
data/ (clients)  →  tools/ (@tool wrappers)  →  agents/ (CrewAI YAML + crew.py)
                                                       ↓
                                              SpikeDetector (gate)
                                                       ↓ triggered_rag=True
                                              rag/ (MemoGenerator → Anthropic API)
                                                       ↓
                                              ui/ (Streamlit dashboard)
```

**5 Signal Layers:**
1. **Sentiment** — VADER scoring of Yahoo Finance headlines
2. **FRED Macro** — Construction spending YoY via public CSV endpoint (no API key)
3. **Fundamentals** — S&P Capital IQ XLS exports (rag/knowledge_base.py)
4. **Satellite** — Copernicus NDVI for AGX/ORA only; N/A for all others
5. **RAG Memo** — Claude Sonnet generates 4-section research memo (gated by SpikeDetector)

## Key Commands

```bash
# Run Streamlit dashboard
cd ~/Desktop/applied-finance && python3 -m streamlit run ui/app.py

# Run full crew for a single ticker
PYTHONPATH=. python3 -c "from agents.crew import FinanceResearchCrew; print(FinanceResearchCrew().run('PWR'))"

# Test individual components
PYTHONPATH=. python3 data/tickers.py
PYTHONPATH=. python3 data/fred_client.py
PYTHONPATH=. python3 data/sentiment_client.py
PYTHONPATH=. python3 tools/spike_detector.py
PYTHONPATH=. python3 experiments/ablation_experiment.py
```

## Secrets

ANTHROPIC_API_KEY is stored in Mac Keychain (`security find-generic-password -s ANTHROPIC_API_KEY -w`). Falls back to `.env` file.

## Critical Constraints

- **SpikeDetector is standalone** — works without CrewAI, can be called directly
- FRED uses the **public CSV endpoint** — no API key needed
- Satellite tool **must check satellite_eligible** before any API call — only AGX and ORA
- All CrewAI task outputs are **appended to experiments/results.json**
- XLS files go in `data/xls/` — if missing, knowledge_base gracefully returns None
- bull_prob values in results.json are pre-computed by the RF ablation experiment — not recomputed at runtime
- BULL spike: bull_prob >= 0.90 AND sentiment_compound >= 0.15
- BEAR spike: bull_prob <= 0.10 AND sentiment_compound <= -0.15

## FRED Driver Mapping

- **PNRESCONS** (Private Non-Residential): PWR, EME, APG, DY, PRIM, AMRC, AGX, ORA, FLR, KBR, ALTG
- **TLPBLCONS** (Total Public): GVA, TPC, SLND, ORN, KNF, CTRI, MDU
- **IPN213111N** (Oil & Gas Drilling): MTZ, WTTR
