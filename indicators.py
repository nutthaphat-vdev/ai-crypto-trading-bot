"""
indicators.py — คำนวณ technical indicators จาก Binance OHLCV
ไม่ต้องใช้ library หนัก ทำเองทั้งหมด
"""
import requests


def get_ohlcv(symbol="BTCUSDT", interval="1d", limit=200):
    """ดึง OHLCV จาก Binance public API (ไม่ต้อง key)"""
    url = "https://api.binance.com/api/v3/klines"
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    candles = r.json()
    closes = [float(c[4]) for c in candles]
    highs  = [float(c[2]) for c in candles]
    lows   = [float(c[3]) for c in candles]
    volumes= [float(c[5]) for c in candles]
    return closes, highs, lows, volumes


def calc_rsi(closes, period=14):
    """RSI 14"""
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i-1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100
    rs = avg_gain / avg_loss
    return round(100 - 100 / (1 + rs), 2)


def calc_ema(closes, period):
    """EMA"""
    if len(closes) < period:
        return None
    k = 2 / (period + 1)
    ema = sum(closes[:period]) / period
    for price in closes[period:]:
        ema = price * k + ema * (1 - k)
    return round(ema, 2)


def calc_sma(closes, period):
    if len(closes) < period:
        return None
    return round(sum(closes[-period:]) / period, 2)


def calc_macd(closes):
    """MACD (12, 26, 9) — returns macd, signal, histogram"""
    ema12 = calc_ema(closes, 12)
    ema26 = calc_ema(closes, 26)
    if ema12 is None or ema26 is None:
        return None, None, None
    macd_line = ema12 - ema26
    # approximate signal using last 9 MACD values
    macd_vals = []
    for i in range(max(26, len(closes)-20), len(closes)):
        e12 = calc_ema(closes[:i+1], 12)
        e26 = calc_ema(closes[:i+1], 26)
        if e12 and e26:
            macd_vals.append(e12 - e26)
    signal = calc_ema(macd_vals, 9) if len(macd_vals) >= 9 else None
    histogram = round(macd_line - signal, 2) if signal else None
    return round(macd_line, 2), signal, histogram


def calc_bollinger(closes, period=20, std_mult=2):
    """Bollinger Bands — returns upper, middle, lower"""
    if len(closes) < period:
        return None, None, None
    window = closes[-period:]
    mid = sum(window) / period
    variance = sum((x - mid) ** 2 for x in window) / period
    std = variance ** 0.5
    return round(mid + std_mult * std, 2), round(mid, 2), round(mid - std_mult * std, 2)


def calc_volume_signal(volumes):
    """เปรียบเทียบ volume 24h vs เฉลี่ย 20 วัน"""
    if len(volumes) < 20:
        return None, None
    avg20 = sum(volumes[-20:]) / 20
    current = volumes[-1]
    ratio = round(current / avg20, 2)
    return round(current, 0), round(avg20, 0), ratio


def get_all_indicators(symbol="BTCUSDT"):
    """รวม indicators ทั้งหมดสำหรับ 1 เหรียญ
    รับได้ทั้ง symbol string หรือ DataFrame (จาก bot.py)
    """
    import pandas as pd
    try:
        # ถ้าได้รับ DataFrame แทน symbol string — extract จาก df โดยตรง
        if isinstance(symbol, pd.DataFrame):
            df = symbol
            closes_d  = df["close"].tolist()
            highs_d   = df["high"].tolist()
            lows_d    = df["low"].tolist()
            vols_d    = df["volume"].tolist()
            closes_4h = closes_d
            vols_4h   = vols_d
            sym_name  = "UNKNOWN"
        else:
            sym_name = symbol
            # Daily candles สำหรับ mid-term
            closes_d, highs_d, lows_d, vols_d = get_ohlcv(symbol, "1d", 200)
            # 4h candles สำหรับ short-term
            closes_4h, _, _, vols_4h = get_ohlcv(symbol, "4h", 100)

        current_price = closes_d[-1]

        # Short-term (4h)
        rsi_short  = calc_rsi(closes_4h, 14)
        macd_s, macd_sig_s, macd_h_s = calc_macd(closes_4h)
        bb_up_s, bb_mid_s, bb_low_s  = calc_bollinger(closes_4h)

        # Mid-term (daily)
        rsi_mid    = calc_rsi(closes_d, 14)
        ma50       = calc_sma(closes_d, 50)
        ma200      = calc_sma(closes_d, 200)
        macd_m, macd_sig_m, macd_h_m = calc_macd(closes_d)
        bb_up_m, bb_mid_m, bb_low_m  = calc_bollinger(closes_d)
        vol_cur, vol_avg, vol_ratio   = calc_volume_signal(vols_d)

        # EMA trend flags
        ema9_val  = calc_ema(closes_d, 9)
        ema21_val = calc_ema(closes_d, 21)
        ema50_val = calc_ema(closes_d, 50)
        ema9_above_21  = ema9_val  > ema21_val
        ema21_above_50 = ema21_val > ema50_val

        # bb_pct = position within BB (0=lower, 100=upper)
        bb_range = bb_up_s - bb_low_s
        bb_pct   = ((current_price - bb_low_s) / bb_range * 100) if bb_range > 0 else 50

        # ATR
        atr_list = []
        for i in range(1, len(closes_d)):
            tr = max(highs_d[i] - lows_d[i],
                     abs(highs_d[i] - closes_d[i-1]),
                     abs(lows_d[i]  - closes_d[i-1]))
            atr_list.append(tr)
        atr = sum(atr_list[-14:]) / 14 if len(atr_list) >= 14 else 0

        return {
            # flat fields (for ai_analyzer.py backward compat)
            "symbol":        sym_name,
            "price":         current_price or 0,
            "rsi":           rsi_short  or 50,
            "macd":          macd_s     or 0,
            "macd_signal":   macd_sig_s or 0,
            "macd_hist":     macd_h_s   or 0,
            "bb_upper":      bb_up_s    or current_price,
            "bb_lower":      bb_low_s   or current_price,
            "bb_mid":        bb_mid_s   or current_price,
            "bb_pct":        bb_pct     or 50,
            "ma50":          ma50       or current_price,
            "ma200":         ma200      or current_price,
            "volume_ratio":  vol_ratio  or 1.0,
            "atr":           atr        or 0,
            "ema9_above_21":  ema9_above_21,
            "ema21_above_50": ema21_above_50,
            # nested (for signals.py)
            "short": {
                "rsi": rsi_short,
                "macd": macd_s,
                "macd_signal": macd_sig_s,
                "macd_hist": macd_h_s,
                "bb_upper": bb_up_s,
                "bb_lower": bb_low_s,
                "bb_mid": bb_mid_s,
                "volume_ratio": vol_ratio,
            },
            "mid": {
                "rsi": rsi_mid,
                "ma50": ma50,
                "ma200": ma200,
                "macd": macd_m,
                "macd_signal": macd_sig_m,
                "macd_hist": macd_h_m,
                "bb_upper": bb_up_m,
                "bb_lower": bb_low_m,
                "bb_mid": bb_mid_m,
                "volume_ratio": vol_ratio,
            }
        }
    except Exception as e:
        print(f"[!] Indicator error ({symbol}): {e}")
        return None


def get_mtf_trend(df) -> dict:
    """
    วิเคราะห์ multi-timeframe trend จาก DataFrame (1h candles)
    Returns: {trend: BULL/BEAR/SIDEWAYS, strength: 1-5, aligned: bool}
    """
    try:
        closes  = df["close"].tolist()
        ema9    = calc_ema(closes, 9)
        ema21   = calc_ema(closes, 21)
        ema50   = calc_ema(closes, 50)
        ma200   = calc_sma(closes, 200) if len(closes) >= 200 else closes[-1]

        bull_signals = 0
        bear_signals = 0

        if ema9  > ema21:  bull_signals += 1
        else:              bear_signals += 1
        if ema21 > ema50:  bull_signals += 1
        else:              bear_signals += 1
        if closes[-1] > ma200: bull_signals += 1
        else:                  bear_signals += 1

        rsi = calc_rsi(closes)
        if rsi > 50:  bull_signals += 1
        else:         bear_signals += 1

        total = bull_signals + bear_signals
        if bull_signals >= 3:
            trend    = "BULL"
            strength = bull_signals
        elif bear_signals >= 3:
            trend    = "BEAR"
            strength = bear_signals
        else:
            trend    = "SIDEWAYS"
            strength = 2

        aligned = bull_signals >= 3 or bear_signals >= 3
        return {"trend": trend, "strength": strength, "aligned": aligned}
    except Exception as e:
        print(f"[!] get_mtf_trend error: {e}")
        return {"trend": "UNKNOWN", "strength": 3, "aligned": True}


def get_market_regime(df) -> dict:
    """
    วิเคราะห์ market regime จาก volatility + trend
    Returns: {regime: BULL/BEAR/SIDEWAYS/HIGH_VOL, tp_multiplier, sl_multiplier, should_trade}
    """
    try:
        closes  = df["close"].tolist()
        highs   = df["high"].tolist()
        lows    = df["low"].tolist()

        # ATR-based volatility
        atr_vals = []
        for i in range(1, len(closes)):
            tr = max(highs[i] - lows[i],
                     abs(highs[i] - closes[i-1]),
                     abs(lows[i]  - closes[i-1]))
            atr_vals.append(tr)
        atr     = sum(atr_vals[-14:]) / 14 if len(atr_vals) >= 14 else atr_vals[-1]
        atr_pct = atr / closes[-1] * 100

        ma200   = calc_sma(closes, 200) if len(closes) >= 200 else closes[-1]
        above_ma200 = closes[-1] > ma200

        # NOTE: BEAR/SIDEWAYS multipliers neutralized to 1.0/1.0 (should_trade=True) —
        # backtest8_regime_decompose.py + decompose2.py: bull_highvol config
        # (BULL tp1.2 + HIGH_VOL tp1.3/sl1.3/cap3 only, BEAR-skip+SIDEWAYS-tighten dropped)
        # passes Pareto FULL/TRAIN/TEST dROI=+45.65/+31.8/+4.93pp (vs old live_full
        # which FAILED TEST -1.69pp). See RESEARCH_NOTES.md "Live Bot 4-Branch Regime
        # Overlay". btc_gate (separate, in bot.py) still handles BTCUSDT BEAR skip.
        if atr_pct > 4.0:
            return {"regime": "HIGH_VOL", "tp_multiplier": 1.3,
                    "sl_multiplier": 1.3, "should_trade": True}
        elif not above_ma200:
            return {"regime": "BEAR",     "tp_multiplier": 1.0,
                    "sl_multiplier": 1.0, "should_trade": True}
        elif atr_pct < 1.5:
            return {"regime": "SIDEWAYS", "tp_multiplier": 1.0,
                    "sl_multiplier": 1.0, "should_trade": True}
        else:
            return {"regime": "BULL",     "tp_multiplier": 1.2,
                    "sl_multiplier": 1.0, "should_trade": True}
    except Exception as e:
        print(f"[!] get_market_regime error: {e}")
        return {"regime": "UNKNOWN", "tp_multiplier": 1.0,
                "sl_multiplier": 1.0, "should_trade": True}
