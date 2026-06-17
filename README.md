# 🤖 AI Crypto Trading Bot

An autonomous cryptocurrency trading system powered by **Claude AI (Haiku + Sonnet)** for multi-agent market analysis and trade decisions. Runs on Binance Spot with institutional-grade risk management.

Built solo by [Nutthaphat Vichitasutanun](https://github.com/nutthaphat-vdev) · Python · Anthropic API · Binance API

---

## 📊 Backtest Results (6-Year, Pinned Window)

> Config: `bull_highvol` regime overlay · 4H candle · 6 pairs · fee+slippage 0.1%  
> Window: 2020-01-01 → 2025-12-30 (backtest8, reproducible)  
> DCA $10k/year · $60k total capital

| Metric | Result |
|---|---|
| **Total ROI** | **+166.27%** |
| **XIRR (annualized)** | **+30.47%/yr** |
| **Max Drawdown** | **-14.6%** |
| Win Rate | 47.4% |
| Total Trades | 684 |
| AI Cost / Month | **$4.24** |

### Yearly Breakdown
| Year | ROI |
|---|---|
| 2020 | +6.44% |
| 2021 | +238.66% |
| 2022 | +15.93% |
| 2023 | +16.50% |
| 2024 | +52.66% |
| 2025 | +8.12% |

**TRAIN (2020–2023):** ROI +111.19% · XIRR +35.86%/yr · MaxDD -14.6%  
**TEST (2024–2025):** ROI +34.18% · XIRR +21.36%/yr · MaxDD -6.4%

---

## 🏗️ Architecture (3-Layer)

```
┌──────────────────────────────────────────┐
│  Layer 1: Signal System                  │
│  scheduler.py → notifier.py → signal.json│
└─────────────────────┬────────────────────┘
                      │
┌─────────────────────▼────────────────────┐
│  Layer 2: Orchestration                  │
│  bot_controller.py (reads signal every 60s)│
└─────────────────────┬────────────────────┘
                      │
┌─────────────────────▼────────────────────┐
│  Layer 3: Trading Bot                    │
│  bot.py → ai_analyzer.py → Binance API  │
└──────────────────────────────────────────┘
```

---

## 🧠 AI Pipeline (2-Stage)

**Stage 1 — Haiku (pre-filter, cheap)**
- RSS news every 30 min (cached)
- Injects macro events (FOMC/CPI context)
- Neutral + boring indicators → HOLD, skips Sonnet (~45% cost saved)

**Stage 2 — Sonnet (decision)**
- Runs when news important OR indicators interesting
- Returns `{action: BUY|HOLD, confidence: 0–100, reason}`
- TP/SL calculated from ATR in bot.py, not Sonnet

---

## 🛡️ Risk Management

| Layer | Mechanism |
|---|---|
| Portfolio Stop | DD > 15% → halt all trading |
| Daily Loss Guard | Loss > 5% → no new positions |
| BTC Regime Gate | BTCUSDT 4H BEAR → pause all entries |
| ATR TP/SL | TP×4.8 / SL×3.0 (R:R = 1.6) |
| Regime Overlay | BULL tp×1.2 · HIGH_VOL tp/sl×1.3 · cap=3 |
| Time-Based Exit | Force-close positions held ≥ 35 bars (140h) |
| SL Cooldown | 16h cooldown after stop-loss hit |
| Lesson Engine | Haiku analyzes losing trades, injects context into next Sonnet call |

---

## 📁 File Structure

```
├── bot.py                  # Main trading loop + risk management
├── ai_analyzer.py          # Two-stage AI pipeline (Haiku + Sonnet)
├── signals.py              # 10-indicator rule-based scoring
├── indicators.py           # RSI, MACD, BB, EMA, ATR, get_market_regime
├── binance_client.py       # Binance API wrapper (exponential backoff)
├── lesson_engine.py        # AI learning from losing trades
├── fear_greed.py           # Fear & Greed Index (1h cache)
├── candle_patterns.py      # 12 candlestick pattern detector
├── macro_events.py         # FOMC/CPI date injection (2025–2026)
├── notifier.py             # Signal analysis (lite/full mode)
├── signal_writer.py        # Writes signal.json
├── bot_controller.py       # Auto start/stop orchestration
├── scheduler.py            # Signal scheduler
├── api_server.py           # Flask API server for dashboard
├── dashboard.html          # Static demo dashboard
├── dashboard_realtime.html # Realtime dashboard (pulls live API)
├── bot_gui.py              # Tkinter GUI
├── config.py               # All configuration (reads .env)
├── backtest8.py            # Production backtest (pinned window)
├── .env.example            # Template — copy to .env
└── requirements.txt
```

---

## 🚀 Quick Start

**1. Clone and install**
```bash
git clone https://github.com/nutthaphat-vdev/ai-crypto-trading-bot.git
cd ai-crypto-trading-bot
pip install -r requirements.txt
```

**2. Configure `.env`**
```bash
cp .env.example .env
# Edit .env with your API keys
```

**3. Run**
```bash
# Terminal 1 — Signal system
python scheduler.py

# Terminal 2 — Bot controller
python bot_controller.py
```

**4. Dashboard** (optional)
```bash
python api_server.py
# Open dashboard_realtime.html in browser
```

---

## ⚙️ Key Parameters

| Parameter | Value | Notes |
|---|---|---|
| `ATR_TP_MULT` | 4.8 | Take profit multiplier |
| `ATR_SL_MULT` | 3.0 | Stop loss multiplier (R:R = 1.6) |
| `MIN_BUY_CONFIDENCE` | 0.62 | Minimum Sonnet confidence |
| `TIME_STOP_BARS` | 35 | Force-close after 35×4H bars |
| `CANDLE_INTERVAL` | 4h | Primary timeframe |
| `MAX_OPEN_TRADES` | 5 | Max simultaneous positions |
| `PORTFOLIO_STOP_LOSS_PCT` | 15.0 | System halt threshold |

---

## 💸 API Cost

| Model | Usage | Cost/Month |
|---|---|---|
| Haiku | News pre-filter (cached 30 min) | ~$0.04 |
| Sonnet | Trade decisions | ~$4.20 |
| **Total** | | **~$4.24/month** |

---

## 💡 Signal Scoring (signals.py)

10 indicators, weighted:

| Indicator | Weight |
|---|---|
| MA200 filter | 2.0 |
| EMA 9/21/50 | 1.5 |
| Volume spike | 1.5 |
| RSI | 1.0 |
| MACD | 1.0 |
| MA cross | 1.0 |
| Bollinger Bands | 1.0 |
| Fear & Greed | 1.0 |
| ATR regime | 0.5 |
| Volume ratio | 0.5 |

Score ≥ +2.0 → BUY · Score ≤ -2.0 → SELL

---

## 🔒 Security

- API keys in `.env` only — never in code
- `.env` in `.gitignore` — never pushed
- Binance API: IP whitelist + Spot trading only (no withdrawal)

---

## ⚠️ Disclaimer

For educational and research purposes. Cryptocurrency trading carries significant risk. Past backtest performance does not guarantee future results.

---

## 📄 License

© 2026 Nutthaphat Vichitasutanun. All Rights Reserved.

This source code is provided for reference and portfolio purposes only. You may not copy, distribute, resell, or use this code commercially without explicit written permission from the author.
