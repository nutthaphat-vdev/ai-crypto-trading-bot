# ============================================================
# backtest8.py — Short grid + Yearly Breakdown
#
# Mode: baseline only (corr_cap/regime_sl proven worse — same as backtest7)
# ATR combos (TP/SL, R:R kept >= 1.5):
#   (4.2, 2.8), (4.5, 2.9), (4.8, 3.0), (5.0, 3.2)
# CONF sweep: 0.62, 0.65
# Total: 4 x 2 = 8 configs
#
# Adds per-year ROI breakdown for each config — used to answer
# "what did the bot actually do in [blackswan year]?"
#
# Run: python backtest8.py
# (needs internet access to api.binance.com + api.alternative.me)
# ============================================================

import pandas as pd
import numpy as np
import requests
import time as _time

try:
    from signals import (
        score_rsi, score_macd, score_bollinger, score_ma,
        score_fear_greed, score_volume,
        score_ema_trend, score_ma200_trend,
        score_atr_regime, score_volume_spike,
        aggregate_score, DEFAULT_WEIGHTS,
    )
    USE_SIGNALS = True
    print("[OK] signals.py loaded")
except ImportError:
    print("[ERR] signals.py not found — abort")
    exit(1)

try:
    from candle_patterns import detect_patterns
    USE_CANDLE_PATTERNS = True
except ImportError:
    USE_CANDLE_PATTERNS = False
    print("[WARN] candle_patterns.py not found — candle_bias will be 0 everywhere")

# ─── Config ───────────────────────────────────────────────────
PAIRS           = ["BTCUSDT", "ETHUSDT", "SOLUSDT",
                   "BNBUSDT", "DOGEUSDT", "XRPUSDT"]
INITIAL_CASH    = 10_000.0
ANNUAL_DEPOSIT  = 10_000.0
MAX_TRADES      = 5
MAX_TRADES_CAP  = 3
SIZE_PCT        = 0.12
YEARS           = 5
CD_BARS         = 4
FEE_RATE        = 0.001
SLIPPAGE_PCT    = 0.001

# Chop detector (mode="chop_conf"): when row["chop_score"] (rolling count
# of close/MA200 crosses, computed by caller and added as a column to
# inds[pair]) >= CHOP_THRESHOLD, raise the BUY confidence bar by
# CHOP_CONF_BOOST for that bar. Monkey-patchable per run.
CHOP_THRESHOLD  = 4
CHOP_CONF_BOOST = 0.10

# Downtrend mode (mode="downtrend_filter"/"downtrend_btc_gate"): mirrors
# bot.py's live downtrend filter (L688-793) — when ema9<ema21<ema50 for a
# pair at entry, raise the BUY confidence bar to DOWNTREND_MIN_CONF, halve
# position size, and cap the SL multiplier at DOWNTREND_SL_CAP (tighter
# stop). Independent of the MA200/regime gate (can fire during BULL/SIDEWAYS
# pullbacks where close > ma200 but short-EMA alignment is bearish).
DOWNTREND_MIN_CONF  = 0.90
DOWNTREND_SIZE_MULT = 0.5
DOWNTREND_SL_CAP    = 0.8

# Mean-reversion mode (mode="mean_reversion_sideways"/"mr_sideways_btcgate"):
# regime-conditional strategy switch. When a pair's OWN regime == "SIDEWAYS"
# (close > ma200, 20-bar range < 5%), skip the trend-following signal entirely
# and instead use a mean-reversion entry: RSI oversold + price near/below the
# lower Bollinger Band. Exit on a tight ATR TP/SL OR when RSI reverts back
# toward neutral (MR_RSI_EXIT) — whichever comes first. Pairs NOT in SIDEWAYS
# regime (BULL/BEAR) keep using the validated trend-following logic unchanged.
# "mr_sideways_btcgate" additionally applies the market-wide BTC BEAR gate.
MR_RSI_OVERSOLD = 35     # entry: RSI below this = oversold
MR_BB_PCT_MAX   = 15     # entry: bb_pct below this = near/below lower band
MR_RSI_EXIT     = 55     # exit: RSI back above this = reverted to mean
MR_ATR_TP       = 1.5    # tight TP — mean reversion, not trend continuation
MR_ATR_SL       = 1.0    # tight SL — wrong-way moves in chop are punished fast

# Time-based exit (mode="time_stop"/"time_stop_btcgate"): if a position
# has been open >= TIME_STOP_BARS (4H bars) without hitting TP or SL,
# force-close at market. Targets "death by a thousand SL cuts" in chop
# (2026 baseline: SL_hit=81.6%) by cutting stalled trades faster than
# waiting for the (wider) SL to be hit. Applies to both TREND and MR
# positions. Swept across a few bar-counts in backtest8_time_stop.py.
TIME_STOP_BARS = 24   # 24 x 4H = 4 days

# Candlestick pattern proxy (mode="candle_gate_*"/"candle_confirm_*"): test
# whether candle_patterns.py's pattern detector — used LIVE only as context
# for Sonnet's decision (bot.py L674), never present in any backtest to
# date — adds value as a rule-based entry filter.
#
# candle_bias is computed per-bar (calc_indicators -> compute_candle_bias)
# from detect_patterns() on the trailing 3 candles (same window as
# get_pattern_context's logic, just OHLC not last-5):
#   +1 = only bullish pattern(s) detected this bar
#   -1 = only bearish pattern(s) detected this bar
#    0 = none, neutral-only (Doji), or mixed bull+bear
#
# "candle_gate_*"    : veto BUY this bar if candle_bias == -1 (a bearish
#                      candle pattern fired despite a rule-based BUY signal).
# "candle_confirm_*" : stricter — only BUY if candle_bias == +1 (a bullish
#                      pattern must actively confirm the BUY signal).
#
# "*_btcgate" applies on top of production btc_gate; "*_ts35_btcgate"
# applies on top of production TS35+btc_gate (current live default) —
# same layering convention as downtrend_*/mr_sideways_* modes.

# Pinned date range — fixed window for reproducible "validated" numbers
# (2026 YTD excluded on purpose; do separately as live/rolling backtest)
START_DATE = "2020-01-01"
END_DATE   = "2025-12-30"

CONF_SWEEP = [0.62, 0.65]

# ATR combos: (TP, SL) — short list, R:R >= 1.5:1
ATR_COMBOS = [
    (4.2, 2.8),   # current Gumroad product (R:R=1.5)
    (4.5, 2.9),   # balanced wider
    (4.8, 3.0),   # backtest7 optimized (R:R=1.6)
    (5.0, 3.2),   # max wide
]

# ── Build configs: baseline only × CONF × ATR = 8 runs ────────
CONFIGS = []
for atr_tp, atr_sl in ATR_COMBOS:
    for c in CONF_SWEEP:
        label = f"TP{int(atr_tp*10)}_SL{int(atr_sl*10)}_C{int(c*100)}"
        CONFIGS.append({
            "name":   label,
            "CONF":   c,
            "mode":   "baseline",
            "ATR_TP": atr_tp,
            "ATR_SL": atr_sl,
        })


# ─── Fear & Greed ─────────────────────────────────────────────
def fetch_fear_greed_history():
    from datetime import datetime
    print("  [*] Fetching Fear & Greed history...")
    url = "https://api.alternative.me/fng/?limit=3000&format=json"  # cover back to 2020
    try:
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        data = r.json().get("data", [])
        fg_map = {}
        for item in data:
            date = datetime.fromtimestamp(int(item["timestamp"])).strftime("%Y-%m-%d")
            fg_map[date] = int(item["value"])
        print(f"  [OK] {len(fg_map)} days ({min(fg_map)} → {max(fg_map)})")
        return fg_map
    except Exception as e:
        print(f"  [ERR] F&G: {e}")
        return {}


def get_fg(fg_map, ts):
    try:
        val = fg_map.get(pd.Timestamp(ts).strftime("%Y-%m-%d"), 50)
    except Exception:
        val = 50
    if val <= 15: return {"value": val, "should_buy": False, "tp_mult": 0.70, "sl_mult": 0.80}
    if val <= 35: return {"value": val, "should_buy": True,  "tp_mult": 0.85, "sl_mult": 0.90}
    if val >= 85: return {"value": val, "should_buy": True,  "tp_mult": 0.80, "sl_mult": 1.00}
    if val >= 70: return {"value": val, "should_buy": True,  "tp_mult": 0.90, "sl_mult": 1.00}
    return         {"value": val, "should_buy": True,  "tp_mult": 1.00, "sl_mult": 1.00}


# ─── Data ─────────────────────────────────────────────────────
def fetch(symbol):
    from datetime import datetime, timezone
    end_ms   = int(datetime.strptime(END_DATE,   "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)
    start_ms = int(datetime.strptime(START_DATE, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)
    all_df, cur = [], start_ms
    url = "https://api.binance.com/api/v3/klines"
    while cur < end_ms:
        try:
            r = requests.get(url, params={
                "symbol": symbol, "interval": "4h",
                "startTime": cur, "limit": 1000,
            }, timeout=15)
            r.raise_for_status()
            klines = r.json()
            if not klines: break
            df = pd.DataFrame(klines, columns=[
                "open_time","open","high","low","close","volume",
                "close_time","quote_vol","trades","taker_buy_base","taker_buy_quote","ignore",
            ])
            for col in ["open","high","low","close","volume"]:
                df[col] = pd.to_numeric(df[col])
            df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
            df = df.set_index("open_time")
            all_df.append(df)
            cur = int(klines[-1][0]) + 1
            if len(klines) < 1000: break
            _time.sleep(0.2)
        except Exception as e:
            print(f"    error: {e}"); break
    if not all_df: raise ValueError(f"No data for {symbol}")
    result = pd.concat(all_df)
    result = result[~result.index.duplicated(keep="first")].sort_index()
    end_ts = pd.Timestamp(end_ms, unit="ms")
    return result[result.index <= end_ts]


def ema(s, p): return s.ewm(span=p, adjust=False).mean()


def compute_candle_bias(df):
    """
    Per-bar candlestick pattern bias from candle_patterns.detect_patterns()
    on the trailing 3 candles (oldest-first, as detect_patterns expects).
    +1 = bullish-only pattern(s), -1 = bearish-only, 0 = none/neutral/mixed.
    First 2 bars (insufficient history) = 0.
    """
    n = len(df)
    bias = np.zeros(n)
    if not USE_CANDLE_PATTERNS or n < 3:
        return bias
    o = df["open"].values; h = df["high"].values
    l = df["low"].values;  c = df["close"].values
    for i in range(2, n):
        candles = [
            {"open": o[i-2], "high": h[i-2], "low": l[i-2], "close": c[i-2]},
            {"open": o[i-1], "high": h[i-1], "low": l[i-1], "close": c[i-1]},
            {"open": o[i],   "high": h[i],   "low": l[i],   "close": c[i]},
        ]
        patterns = detect_patterns(candles)
        if not patterns:
            continue
        bull = any(p.direction == "bullish" for p in patterns)
        bear = any(p.direction == "bearish" for p in patterns)
        if bull and not bear: bias[i] = 1
        elif bear and not bull: bias[i] = -1
    return bias


def calc_indicators(df):
    c = df["close"]; h = df["high"]; l = df["low"]; v = df["volume"]
    e9, e21, e50 = ema(c,9), ema(c,21), ema(c,50)
    ma50  = c.rolling(50).mean()
    ma200 = c.rolling(200).mean()
    d  = c.diff()
    g  = d.clip(lower=0).ewm(com=13, adjust=False).mean()
    ls = (-d.clip(upper=0)).ewm(com=13, adjust=False).mean()
    rsi = 100 - 100/(1 + g/ls.replace(0, np.nan))
    ml  = ema(c,12) - ema(c,26)
    mh  = ml - ema(ml,9)
    s20 = c.rolling(20).mean()
    std = c.rolling(20).std()
    bb_pct = (c - (s20 - 2*std)) / ((4*std) + 1e-9) * 100
    tr  = pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(span=14, adjust=False).mean()
    vr  = v / v.rolling(20).mean()
    pc  = c.pct_change() * 100
    price_range = (c.rolling(20).max() - c.rolling(20).min()) / c.rolling(20).mean() * 100
    regime = pd.Series("BEAR", index=c.index)
    regime[c > ma200] = "BULL"
    regime[(c > ma200) & (price_range < 5.0)] = "SIDEWAYS"

    candle_bias = compute_candle_bias(df)

    return pd.DataFrame({
        "close": c, "high": h, "low": l,
        "ema9": e9, "ema21": e21, "ema50": e50,
        "ma50": ma50, "ma200": ma200,
        "rsi": rsi, "macd": ml, "macd_signal": ema(ml,9),
        "macd_hist": mh, "bb_pct": bb_pct,
        "bb_upper": s20+2*std, "bb_lower": s20-2*std, "bb_mid": s20,
        "atr": atr, "vol_ratio": vr, "price_change_pct": pc,
        "regime": regime, "candle_bias": candle_bias,
    }, index=df.index)


# ─── Signal ───────────────────────────────────────────────────
def get_signal(row, min_conf):
    price  = row["close"]
    e9_21  = row["ema9"] > row["ema21"]
    e21_50 = row["ema21"] > row["ema50"]
    scores = [
        score_rsi(row["rsi"]),
        score_macd(row["macd"], row["macd_signal"], row["macd_hist"]),
        score_ma(price, row.get("ma50"), row.get("ma200")),
        score_bollinger(price, row["bb_upper"], row["bb_lower"], row["bb_mid"]),
        score_fear_greed(50),
        score_volume(row["vol_ratio"]),
        score_ema_trend(e9_21, e21_50, price, row.get("ma50")),
        score_ma200_trend(price, row.get("ma200")),
        score_atr_regime(row["atr"], price),
        score_volume_spike(row["vol_ratio"], row.get("price_change_pct", 0)),
    ]
    action, _, conf = aggregate_score(scores, DEFAULT_WEIGHTS)
    conf_n = conf / 100.0
    if not e9_21 and not e21_50:
        if conf_n < 0.90 or action != "BUY": return "HOLD", conf_n
    if action == "BUY"  and conf_n >= min_conf: return "BUY",  conf_n
    if action == "SELL" and conf_n >= 0.60:     return "SELL", conf_n
    return "HOLD", conf_n


# ─── XIRR ────────────────────────────────────────────────────
def xirr(cashflows):
    amounts = [cf[0] for cf in cashflows]
    dates   = [cf[1] for cf in cashflows]
    t0      = dates[0]
    years   = [(d - t0).days / 365.25 for d in dates]

    def npv(r):
        return sum(a / (1 + r) ** t for a, t in zip(amounts, years))

    def dnpv(r):
        return sum(-t * a / (1 + r) ** (t + 1) for a, t in zip(amounts, years))

    r = 0.1
    for _ in range(500):
        try:
            f  = npv(r)
            df = dnpv(r)
            if abs(df) < 1e-12: break
            r_new = r - f / df
            if abs(r_new - r) < 1e-8:
                return r_new
            r = max(-0.999, min(r_new, 100.0))
        except Exception:
            break
    return r if abs(npv(r)) < 1.0 else None


# ─── Simulate ────────────────────────────────────────────────
def simulate(inds, idx, min_conf, fg_map, mode, atr_tp=4.2, atr_sl=2.8):
    max_pos       = MAX_TRADES_CAP if mode in ("corr_cap", "both") else MAX_TRADES
    use_regime_sl = mode in ("regime_sl", "both")

    cash = INITIAL_CASH
    pos  = {}; cd = {}; trd = []
    peak_eq = INITIAL_CASH; max_dd = 0.0
    total_dep = INITIAL_CASH
    last_dep_yr = pd.Timestamp(idx[0]).year
    cashflows = [(-INITIAL_CASH, pd.Timestamp(idx[0]))]

    # ── Yearly tracking ───────────────────────────────────────
    yearly = {}
    def _ensure_year(yr, start_eq):
        if yr not in yearly:
            yearly[yr] = {"start_eq": start_eq, "end_eq": start_eq,
                           "deposit": 0.0, "trades": 0, "wins": 0, "pnl_usd": 0.0}

    _ensure_year(last_dep_yr, INITIAL_CASH)

    for i, ts in enumerate(idx):
        if i < 50: continue

        yr = pd.Timestamp(ts).year
        _ensure_year(yr, None)  # placeholder; start_eq set below if new

        # ── TP/SL ─────────────────────────────────────────────
        to_close = []
        for pair, p in pos.items():
            row   = inds[pair].loc[ts]
            price = row["close"]
            if price > p["highest"]:
                p["highest"] = price
                sl_m = 0.8 if (use_regime_sl and row.get("regime") == "SIDEWAYS") else 1.0
                nsl  = price - row["atr"] * atr_sl * sl_m
                if nsl > p["sl"]: p["sl"] = nsl
            if row["high"] >= p["tp"]:  to_close.append((pair, "TP", p["tp"]))
            elif row["low"] <= p["sl"]: to_close.append((pair, "SL", p["sl"]))
            elif p.get("strategy") == "MR" and row["rsi"] >= MR_RSI_EXIT:
                to_close.append((pair, "MR_EXIT", row["close"]))
            elif mode in ("time_stop", "time_stop_btcgate",
                          "candle_gate_ts35_btcgate", "candle_confirm_ts35_btcgate") \
                    and (i - p.get("entry_bar", i)) >= TIME_STOP_BARS:
                to_close.append((pair, "TIME_STOP", row["close"]))

        for pair, reason, exit_px in to_close:
            p    = pos[pair]
            ex   = exit_px * (1 - SLIPPAGE_PCT)
            proc = p["qty"] * ex * (1 - FEE_RATE)
            cost = p["cost"]
            usd  = proc - cost
            pct  = usd / cost * 100 if cost > 0 else 0
            cash += proc
            trd.append({"pair": pair, "pnl_pct": round(pct,3),
                         "pnl_usd": round(usd,2), "reason": reason,
                         "year": yr,
                         "fg_value":   p.get("fg_value"),
                         "fg_sl_mult": p.get("fg_sl_mult"),
                         "regime":     p.get("regime"),
                         "strategy":   p.get("strategy", "TREND")})
            yearly[yr]["trades"] += 1
            yearly[yr]["pnl_usd"] += usd
            if usd > 0: yearly[yr]["wins"] += 1
            if reason == "SL": cd[pair] = i
            del pos[pair]

        # ── MaxDD ─────────────────────────────────────────────
        pos_val = sum(inds[p].loc[ts,"close"]*pos[p]["qty"]
                      for p in list(pos) if ts in inds[p].index)
        eq = cash + pos_val
        if eq > peak_eq: peak_eq = eq
        dd = (peak_eq - eq) / peak_eq * 100 if peak_eq > 0 else 0
        if dd > max_dd: max_dd = dd

        # if this is the first bar of a new year, record carry-over eq as start_eq
        if yearly[yr]["start_eq"] is None:
            yearly[yr]["start_eq"] = eq
            yearly[yr]["end_eq"]   = eq

        # ── Annual deposit ────────────────────────────────────
        if yr > last_dep_yr:
            cash += ANNUAL_DEPOSIT; total_dep += ANNUAL_DEPOSIT; last_dep_yr = yr
            cashflows.append((-ANNUAL_DEPOSIT, pd.Timestamp(ts)))
            yearly[yr]["deposit"] += ANNUAL_DEPOSIT
            eq = cash + pos_val
            if eq > peak_eq: peak_eq = eq

        yearly[yr]["end_eq"] = eq

        # ── BUY scan ──────────────────────────────────────────
        fg = get_fg(fg_map, ts) if fg_map else \
             {"value":50,"should_buy":True,"tp_mult":1.0,"sl_mult":1.0}

        # market-wide regime gate: skip ALL new entries when BTCUSDT
        # itself is in BEAR regime, regardless of each pair's own
        # regime (6 pairs are highly correlated — a pair flashing
        # BULL/SIDEWAYS while BTC is BEAR is often noise).
        if mode in ("btc_gate", "btc_gate_chop", "downtrend_btc_gate", "mr_sideways_btcgate",
                    "time_stop_btcgate", "candle_gate_btcgate", "candle_gate_ts35_btcgate",
                    "candle_confirm_btcgate", "candle_confirm_ts35_btcgate") \
                and "BTCUSDT" in inds and ts in inds["BTCUSDT"].index:
            if inds["BTCUSDT"].loc[ts].get("regime") == "BEAR":
                continue

        for pair in PAIRS:
            if pair not in inds or pair in pos: continue
            if len(pos) >= max_pos: continue
            if pair in cd and (i - cd[pair]) < CD_BARS: continue

            row = inds[pair].loc[ts]

            # ── Mean-reversion entry for SIDEWAYS-regime pairs ─────
            # Regime-conditional strategy switch: when this pair's OWN
            # regime is SIDEWAYS, skip trend-following entirely and use
            # mean-reversion (RSI oversold + near/below lower BB). The
            # pair never falls through to trend-following below, win or
            # lose — BULL/BEAR pairs are unaffected.
            if mode in ("mean_reversion_sideways", "mr_sideways_btcgate") and row.get("regime") == "SIDEWAYS":
                if fg_map and not fg["should_buy"]: continue
                if not (row["rsi"] < MR_RSI_OVERSOLD and row.get("bb_pct", 50) < MR_BB_PCT_MAX): continue
                price = row["close"]
                entry = price * (1 + SLIPPAGE_PCT)
                amt   = min(cash * SIZE_PCT, cash * 0.95)
                if amt < 10 or cash < 10: continue
                qty  = amt / (entry * (1 + FEE_RATE))
                cost = qty * entry * (1 + FEE_RATE)
                cash -= cost
                pos[pair] = {
                    "entry": entry, "qty": qty, "cost": cost,
                    "tp":    entry + row["atr"] * MR_ATR_TP,
                    "sl":    entry - row["atr"] * MR_ATR_SL,
                    "highest": entry,
                    "fg_value":   fg["value"],
                    "fg_sl_mult": fg["sl_mult"],
                    "regime":     row.get("regime"),
                    "strategy":   "MR",
                    "entry_bar":  i,
                }
                continue

            eff_conf = min_conf
            if mode in ("chop_conf", "chop_all") and row.get("chop_score", 0) >= CHOP_THRESHOLD:
                eff_conf = min_conf + CHOP_CONF_BOOST

            # downtrend mode (mirrors bot.py live filter): ema9<ema21<ema50
            # for this pair at this bar -> require much higher confidence
            is_downtrend = (row.get("ema9",0) > 0 and row.get("ema21",0) > 0 and row.get("ema50",0) > 0
                            and row["ema9"] < row["ema21"] < row["ema50"])
            if mode in ("downtrend_filter", "downtrend_btc_gate") and is_downtrend:
                eff_conf = max(eff_conf, DOWNTREND_MIN_CONF)

            act, _ = get_signal(row, eff_conf)
            if act != "BUY": continue
            if fg_map and not fg["should_buy"]: continue
            ma200v = row.get("ma200")
            if ma200v is not None and row["close"] < ma200v: continue

            # candlestick pattern gate/confirm (proxy test — see comment block
            # near TIME_STOP_BARS for mode semantics)
            cbias = row.get("candle_bias", 0)
            if mode in ("candle_gate_btcgate", "candle_gate_ts35_btcgate") and cbias < 0:
                continue
            if mode in ("candle_confirm_btcgate", "candle_confirm_ts35_btcgate") and cbias <= 0:
                continue

            price = row["close"]
            entry = price * (1 + SLIPPAGE_PCT)
            amt   = min(cash * SIZE_PCT, cash * 0.95)
            if mode in ("downtrend_filter", "downtrend_btc_gate") and is_downtrend:
                amt *= DOWNTREND_SIZE_MULT
            if amt < 10 or cash < 10: continue
            qty  = amt / (entry * (1 + FEE_RATE))
            cost = qty * entry * (1 + FEE_RATE)
            cash -= cost
            sl_m  = 0.8 if (use_regime_sl and row.get("regime") == "SIDEWAYS") else 1.0
            if mode in ("downtrend_filter", "downtrend_btc_gate") and is_downtrend:
                sl_m = min(sl_m, DOWNTREND_SL_CAP)
            pos[pair] = {
                "entry": entry, "qty": qty, "cost": cost,
                "tp":    entry + row["atr"] * atr_tp * fg["tp_mult"],
                "sl":    entry - row["atr"] * atr_sl * sl_m * fg["sl_mult"],
                "highest": entry,
                "fg_value":   fg["value"],
                "fg_sl_mult": fg["sl_mult"],
                "regime":     row.get("regime"),
                "strategy":   "TREND",
                "entry_bar":  i,
            }

    # ปิดสุดท้าย
    last = idx[-1]
    last_yr = pd.Timestamp(last).year
    for pair, p in pos.items():
        ex   = inds[pair].loc[last,"close"] * (1 - SLIPPAGE_PCT)
        proc = p["qty"] * ex * (1 - FEE_RATE)
        usd  = proc - p["cost"]
        pct  = usd / p["cost"] * 100 if p["cost"] > 0 else 0
        cash += proc
        trd.append({"pair":pair,"pnl_pct":round(pct,3),
                     "pnl_usd":round(usd,2),"reason":"END","year":last_yr,
                     "fg_value":   p.get("fg_value"),
                     "fg_sl_mult": p.get("fg_sl_mult"),
                     "regime":     p.get("regime"),
                     "strategy":   p.get("strategy", "TREND")})
        yearly[last_yr]["trades"] += 1
        yearly[last_yr]["pnl_usd"] += usd
        if usd > 0: yearly[last_yr]["wins"] += 1
        yearly[last_yr]["end_eq"] += usd

    cashflows.append((cash, pd.Timestamp(idx[-1])))
    return pd.DataFrame(trd), cash, round(max_dd,1), round(peak_eq*max_dd/100,2), total_dep, cashflows, yearly


# ─── Run ──────────────────────────────────────────────────────
def run():
    print("=" * 70)
    print(f"  Backtest8 | 4H | {START_DATE} -> {END_DATE} (pinned) | DCA ${ANNUAL_DEPOSIT:,.0f}/yr")
    print(f"  Short grid: ATR_TP {[c[0] for c in ATR_COMBOS]} x CONF {CONF_SWEEP}")
    print(f"  Mode: WithSig + RealFG + MA200 + per-year breakdown")
    print("=" * 70)

    inds = {}
    print("\nFetching data...")
    for pair in PAIRS:
        try:
            df = fetch(pair)
            ind = calc_indicators(df).dropna()
            inds[pair] = ind
            print(f"  {pair}: {len(ind)} bars")
        except Exception as e:
            print(f"  {pair}: ERROR {e}")
    if not inds: return

    idx = None
    for ind in inds.values():
        idx = ind.index if idx is None else idx.intersection(ind.index)
    idx = sorted(idx)
    print(f"\n{len(idx)} bars × {len(inds)} pairs\n")

    fg_map = fetch_fear_greed_history()
    print(f"\nRunning {len(CONFIGS)} configs...\n")

    results = []
    yearly_rows = []
    fg_rows = []
    regime_rows = []
    for cfg in CONFIGS:
        atr_tp = cfg.get("ATR_TP", 4.2)
        atr_sl = cfg.get("ATR_SL", 2.8)
        df, cash, max_dd, max_dd_usd, total_dep, cfs, yearly = simulate(
            inds, idx, cfg["CONF"], fg_map, cfg["mode"],
            atr_tp=atr_tp, atr_sl=atr_sl)
        if df.empty: continue

        wins   = df[df.pnl_pct > 0]
        losses = df[df.pnl_pct <= 0]
        wr     = len(wins)/len(df)*100
        profit = cash - total_dep
        roi    = profit / total_dep * 100
        tp_ct  = len(df[df.reason == "TP"])
        sl_ct  = len(df[df.reason == "SL"])
        irr    = xirr(cfs)
        xirr_pct = round(irr * 100, 2) if irr is not None else None

        results.append({
            "Config":   cfg["name"],
            "ATR_TP":   atr_tp,
            "ATR_SL":   atr_sl,
            "RR":       round(atr_tp/atr_sl, 2),
            "CONF":     cfg["CONF"],
            "Trades":   len(df), "WR%": round(wr,1),
            "TP": tp_ct, "SL": sl_ct,
            "AvgWin%":  round(wins.pnl_pct.mean(),2) if len(wins) else 0,
            "AvgLoss%": round(losses.pnl_pct.mean(),2) if len(losses) else 0,
            "Profit$":  round(profit,2), "ROI%": round(roi,2),
            "XIRR%":    xirr_pct,
            "MaxDD%":   max_dd, "MaxDD$": max_dd_usd,
            "Deposited$": round(total_dep,0), "Final$": round(cash,2),
        })

        # ── FG-bucket breakdown rows (SL-tightening hypothesis) ─
        # fg_sl_mult == 0.90 → entered during F&G 15-35 (fear, SL tightened 10%)
        # fg_sl_mult == 1.00 → entered during F&G 35-100 (normal/greed, SL untouched)
        df_fg = df.copy()
        df_fg["fg_bucket"] = df_fg["fg_sl_mult"].map(
            lambda x: "Fear(15-35,SLx0.90)" if x == 0.90
            else ("ExtremeFear(<=15)" if x == 0.80 else "Normal/Greed(>35,SLx1.0)")
        )
        for (yr, bucket), grp in df_fg.groupby(["year", "fg_bucket"]):
            tp_c = len(grp[grp.reason == "TP"])
            sl_c = len(grp[grp.reason == "SL"])
            end_c = len(grp[grp.reason == "END"])
            wr_b = len(grp[grp.pnl_pct > 0]) / len(grp) * 100 if len(grp) else 0
            fg_rows.append({
                "Config": cfg["name"], "ATR_TP": atr_tp, "ATR_SL": atr_sl, "CONF": cfg["CONF"],
                "Year": yr, "FG_bucket": bucket, "Trades": len(grp),
                "TP": tp_c, "SL": sl_c, "END": end_c, "WR%": round(wr_b,1),
                "PnL$": round(grp.pnl_usd.sum(),2),
            })

        # ── Regime breakdown rows (mean-reversion hypothesis check) ─
        # BULL/SIDEWAYS/BEAR tagged at entry — across ALL 5 years
        df_rg = df.copy()
        df_rg["regime"] = df_rg["regime"].fillna("UNKNOWN")
        for regime, grp in df_rg.groupby("regime"):
            tp_c = len(grp[grp.reason == "TP"])
            sl_c = len(grp[grp.reason == "SL"])
            end_c = len(grp[grp.reason == "END"])
            wr_r = len(grp[grp.pnl_pct > 0]) / len(grp) * 100 if len(grp) else 0
            regime_rows.append({
                "Config": cfg["name"], "ATR_TP": atr_tp, "ATR_SL": atr_sl, "CONF": cfg["CONF"],
                "Regime": regime, "Trades": len(grp),
                "TP": tp_c, "SL": sl_c, "END": end_c, "WR%": round(wr_r,1),
                "AvgPnL%": round(grp.pnl_pct.mean(),2) if len(grp) else 0,
                "PnL$": round(grp.pnl_usd.sum(),2),
            })

        # ── Yearly breakdown rows ──────────────────────────────
        for yr, yd in sorted(yearly.items()):
            start_eq = yd["start_eq"] or INITIAL_CASH
            yr_roi = (yd["end_eq"] - start_eq - yd["deposit"]) / start_eq * 100 if start_eq > 0 else 0
            yr_wr  = (yd["wins"] / yd["trades"] * 100) if yd["trades"] else 0
            yearly_rows.append({
                "Config": cfg["name"], "ATR_TP": atr_tp, "ATR_SL": atr_sl,
                "CONF": cfg["CONF"], "Year": yr,
                "Trades": yd["trades"], "WR%": round(yr_wr,1),
                "PnL$": round(yd["pnl_usd"],2),
                "StartEq$": round(start_eq,2), "EndEq$": round(yd["end_eq"],2),
                "Deposit$": round(yd["deposit"],2),
                "YearROI%": round(yr_roi,2),
            })

        icon = "[+]" if roi > 0 else "[-]"
        xirr_str = f" XIRR={xirr_pct:+.1f}%/yr" if xirr_pct else ""
        print(f"  {icon} TP={atr_tp}/SL={atr_sl} CONF={cfg['CONF']} "
              f"Trades={len(df):>4} WR={wr:.1f}% "
              f"ROI={roi:+.2f}%{xirr_str} MaxDD={max_dd:.1f}%")

    summary = pd.DataFrame(results).sort_values("ROI%", ascending=False)
    yearly_df = pd.DataFrame(yearly_rows)

    print("\n" + "=" * 75)
    print("  RESULTS — sorted by ROI%")
    print("=" * 75)
    cols = ["Config","ATR_TP","ATR_SL","RR","CONF",
            "Trades","WR%","AvgWin%","Profit$","ROI%","XIRR%","MaxDD%","Final$"]
    print(summary[cols].to_string(index=False))

    fg_df = pd.DataFrame(fg_rows)
    regime_df = pd.DataFrame(regime_rows)

    summary.to_csv("backtest8_results.csv", index=False)
    yearly_df.to_csv("backtest8_yearly.csv", index=False)
    fg_df.to_csv("backtest8_fg_breakdown.csv", index=False)
    regime_df.to_csv("backtest8_regime_breakdown.csv", index=False)
    print(f"\n  Saved → backtest8_results.csv")
    print(f"  Saved → backtest8_yearly.csv")
    print(f"  Saved → backtest8_fg_breakdown.csv")
    print(f"  Saved → backtest8_regime_breakdown.csv")

    print("\n" + "=" * 75)
    print("  REGIME BREAKDOWN (all 5 years) — mean-reversion hypothesis check")
    print("  SIDEWAYS = above MA200 but range<5% | BULL = above MA200, trending")
    print("  BEAR = below MA200 (rare — should_buy blocks most of these)")
    print("=" * 75)
    for cfg in CONFIGS:
        sub = regime_df[regime_df.Config == cfg["name"]]
        if sub.empty: continue
        print(f"\n  -- {cfg['name']} (ATR {cfg['ATR_TP']}/{cfg['ATR_SL']}, CONF={cfg['CONF']}) --")
        print(sub[["Regime","Trades","TP","SL","END","WR%","AvgPnL%","PnL$"]].to_string(index=False))

    print("\n" + "=" * 75)
    print("  FG-BUCKET BREAKDOWN — 2026 (SL-tightening hypothesis check)")
    print("  Fear(15-35) bucket has SL x0.90 (tighter) — compare WR%/SL count")
    print("  vs Normal/Greed bucket (SL x1.0) for the same year")
    print("=" * 75)
    for cfg in CONFIGS:
        sub = fg_df[(fg_df.Config == cfg["name"]) & (fg_df.Year == 2026)]
        if sub.empty: continue
        print(f"\n  -- {cfg['name']} (ATR {cfg['ATR_TP']}/{cfg['ATR_SL']}, CONF={cfg['CONF']}) — Year 2026 --")
        print(sub[["FG_bucket","Trades","TP","SL","END","WR%","PnL$"]].to_string(index=False))

    print("\n" + "=" * 75)
    print("  YEARLY BREAKDOWN (per config) — find your 'blackswan year' here")
    print("=" * 75)
    for cfg in CONFIGS:
        sub = yearly_df[(yearly_df.Config == cfg["name"])]
        if sub.empty: continue
        print(f"\n  -- {cfg['name']} (ATR {cfg['ATR_TP']}/{cfg['ATR_SL']}, CONF={cfg['CONF']}) --")
        print(sub[["Year","Trades","WR%","PnL$","YearROI%","EndEq$"]].to_string(index=False))

    print("\n" + "=" * 75)
    print("  TOP CONFIGS")
    print("=" * 75)
    for _, r in summary.head(4).iterrows():
        xirr_s = f" | XIRR={r['XIRR%']:+.1f}%/yr" if r['XIRR%'] else ""
        print(f"  ATR {r['ATR_TP']}/{r['ATR_SL']} R:R={r['RR']} "
              f"CONF={r['CONF']} → ROI={r['ROI%']:+.2f}%{xirr_s} "
              f"WR={r['WR%']}% MaxDD={r['MaxDD%']}%")
    print("=" * 75)


if __name__ == "__main__":
    run()
