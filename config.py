# ============================================================
# config.py — อ่านค่าจาก .env ทั้งหมด
# ไม่มี API key ใดๆ ในไฟล์นี้ ปลอดภัย push GitHub ได้
# ============================================================

import os
from pathlib import Path
from dotenv import load_dotenv

# โหลด .env จาก folder เดียวกับ config.py
load_dotenv(Path(__file__).parent / ".env")


def _get(key: str, default=None, cast=None):
    val = os.getenv(key, default)
    if val is None:
        return default
    if cast:
        try:
            return cast(val)
        except Exception:
            return default
    return val


# --- Binance ---
BINANCE_API_KEY     = _get("BINANCE_API_KEY", "")
BINANCE_SECRET_KEY  = _get("BINANCE_SECRET_KEY", "")
BINANCE_TH_BASE_URL = _get("BINANCE_TH_BASE_URL", "https://api.binance.com")
USE_TESTNET         = _get("USE_TESTNET", "False").lower() == "true"

# --- Anthropic ---
ANTHROPIC_API_KEY   = _get("ANTHROPIC_API_KEY", "")

# --- AI Models (centralized — change here to upgrade) ---
AI_MODEL_HAIKU  = "claude-haiku-4-5-20251001"   # cheap, fast — news filter & lesson engine
AI_MODEL_SONNET = "claude-sonnet-4-6"            # smart — trade decisions

# --- Email ---
EMAIL_SENDER   = _get("EMAIL_SENDER", "")
EMAIL_PASSWORD = _get("EMAIL_PASSWORD", "")
EMAIL_RECEIVER = _get("EMAIL_RECEIVER", "")

# --- Whale Alert ---
WHALE_ALERT_API_KEY = _get("WHALE_ALERT_API_KEY", "")

# --- Trading Pairs ---
_pairs_raw   = _get("TRADING_PAIRS", "BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,ADAUSDT,DOGEUSDT,XRPUSDT")
TRADING_PAIRS = [p.strip() for p in _pairs_raw.split(",")]

# --- Risk Management ---
TAKE_PROFIT_PCT   = _get("TAKE_PROFIT_PCT",   "8.0",  float)
STOP_LOSS_PCT     = _get("STOP_LOSS_PCT",      "4.0",  float)
TRADE_AMOUNT_USDT = _get("TRADE_AMOUNT_USDT",  "80",   float)
MAX_OPEN_TRADES   = _get("MAX_OPEN_TRADES",    "7",    int)

# --- AI Confidence ---
MIN_BUY_CONFIDENCE  = _get("MIN_BUY_CONFIDENCE",  "65", int)
MIN_SELL_CONFIDENCE = _get("MIN_SELL_CONFIDENCE",  "60", int)

# --- Timeframe ---
CANDLE_INTERVAL = _get("CANDLE_INTERVAL", "15m")
CANDLE_LIMIT    = _get("CANDLE_LIMIT",    "100", int)

# --- Bot Loop ---
SCAN_INTERVAL_SECONDS = _get("SCAN_INTERVAL_SECONDS", "180", int)

# --- Dashboard ---
DASHBOARD_PORT = _get("DASHBOARD_PORT", "8050", int)

# --- Signal Thresholds ---
DEAD_VOL_CONFIDENCE_THRESHOLD = _get("DEAD_VOL_CONFIDENCE_THRESHOLD", "35",  int)
EXTREME_FEAR_THRESHOLD        = _get("EXTREME_FEAR_THRESHOLD",        "20",  int)
AI_BEARISH_THRESHOLD          = _get("AI_BEARISH_THRESHOLD",          "-50", int)
BUY_SIGNAL_MIN_CONFIDENCE     = _get("BUY_SIGNAL_MIN_CONFIDENCE",     "60",  int)
RSI_OVERSOLD   = 35
RSI_OVERBOUGHT = 65
FEAR_GREED_BUY = 25
FEAR_GREED_SELL= 75

# --- Paper Trade ---
PAPER_TRADE = _get("PAPER_TRADE", "False").lower() == "true"

# --- BTC Gate (market-wide regime filter) ---
# Skip new entries (all pairs) when BTCUSDT 4H regime == BEAR.
# Validated: backtest8_btcgate_full.py — FULL +114.29%→+117.31%,
# TEST(2024-25) +24.21%→+28.35% (MaxDD 8.5%→6.4%), 2026 -3.31%→-2.43%
BTC_GATE_ENABLED = _get("BTC_GATE_ENABLED", "True").lower() == "true"

# --- Time Stop (force-close stale positions) ---
# Force-close a position that has been open >= TIME_STOP_BARS x 4H candles
# without hitting TP/SL, at current market price (reason="TIME_STOP").
# Validated: backtest8_time_stop_fine.py — TS35+btc_gate vs btc_gate:
# FULL ROI +117.31%→+120.62% (MaxDD 16.3%→14.3%, SL_hit 59.0%→46.7%),
# TRAIN(2020-23) 79.47%→79.39% (flat), TEST(2024-25) +28.35%→+29.25%,
# 2026 YTD -2.43%→-1.97% — Pareto improvement (no window worse off).
TIME_STOP_ENABLED = _get("TIME_STOP_ENABLED", "True").lower() == "true"
TIME_STOP_BARS    = _get("TIME_STOP_BARS", "35", int)   # x 4H candle
TIME_STOP_HOURS   = TIME_STOP_BARS * 4                  # 35 -> 140h (~5.8 days)

# --- Regime Overlay (bull_highvol) ---
# Layered on top of TS35+btc_gate above. 1H get_market_regime() (indicators.py)
# adjusts per-entry TP/SL multipliers + HIGH_VOL position cap (bot.py _regime_cap=3).
# BULL -> tp_mult=1.2 | HIGH_VOL -> tp_mult=1.3/sl_mult=1.3 + cap=3 |
# BEAR/SIDEWAYS -> neutral (1.0/1.0, no skip).
# Validated: backtest8_regime_decompose.py + decompose2.py — current production
# headline = +166.27% ROI / +30.47%/yr XIRR / MaxDD -14.6% / 684 trades (FULL 2020-2025),
# Normalized CAGR ex-2021 +18.87%/yr. See CLAUDE.md "Validated Backtest Results".
# No separate enable flag — always active (part of get_market_regime()).

# --- CPI Hard Pause (v1.1, NOT YET BACKTESTED) ---
# Hard-skip new entries (all pairs) during CPI window:
# [release(13:30 UTC) - 2h, UTC midnight after release].
# Position management (TP/SL/trailing/time_stop) unaffected.
# Default False until backtested vs current soft signal-only
# macro_events.get_macro_context() — see ROADMAP.md Priority 2 item 4.
CPI_HARD_PAUSE_ENABLED = _get("CPI_HARD_PAUSE_ENABLED", "False").lower() == "true"

# --- Notifier Schedule ---
LITE_CHECK_INTERVAL_HOURS = _get("LITE_CHECK_INTERVAL_HOURS", "1", int)
_full_hours_raw = _get("FULL_CHECK_HOURS", "08:00,16:00,00:00")
FULL_CHECK_HOURS = [h.strip() for h in _full_hours_raw.split(",")]


# --- Validation (แจ้งเตือนถ้าลืมใส่ key สำคัญ) ---
def validate():
    missing = []
    if not PAPER_TRADE:
        if not BINANCE_API_KEY:    missing.append("BINANCE_API_KEY")
        if not BINANCE_SECRET_KEY: missing.append("BINANCE_SECRET_KEY")
    if not ANTHROPIC_API_KEY:  missing.append("ANTHROPIC_API_KEY")
    if not EMAIL_SENDER:       missing.append("EMAIL_SENDER")
    if not EMAIL_PASSWORD:     missing.append("EMAIL_PASSWORD")
    if missing:
        print(f"⚠️  .env ขาด keys: {', '.join(missing)}")
        print("   กรุณาใส่ค่าใน .env ก่อนรัน")
        return False
    return True


if __name__ == "__main__":
    if validate():
        print("✅ config โหลดสำเร็จ")
        print(f"  Binance: {'*'*8}{BINANCE_API_KEY[-4:]}")
        print(f"  Pairs:   {TRADING_PAIRS}")
        print(f"  TP/SL:   {TAKE_PROFIT_PCT}% / {STOP_LOSS_PCT}%")
