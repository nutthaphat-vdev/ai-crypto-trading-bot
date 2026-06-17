# ============================================================
# candle_patterns.py — Candlestick Pattern Detection
# Detects 6 key patterns and sends as context to Sonnet
# ============================================================

from dataclasses import dataclass


@dataclass
class CandlePattern:
    name: str
    direction: str   # "bullish" | "bearish" | "neutral"
    strength: str    # "strong" | "moderate"
    description: str


def _body(o, c): return abs(c - o)
def _upper_shadow(o, h, c): return h - max(o, c)
def _lower_shadow(o, l, c): return min(o, c) - l
def _is_bullish(o, c): return c > o
def _is_bearish(o, c): return c < o


# ── Single candle patterns ────────────────────────────────────

def detect_hammer(o, h, l, c) -> CandlePattern | None:
    """
    Hammer — bullish reversal at bottom
    Small body at top, long lower shadow (≥2x body), tiny upper shadow
    """
    body = _body(o, c)
    lower = _lower_shadow(o, l, c)
    upper = _upper_shadow(o, h, c)
    if body == 0:
        return None
    if lower >= body * 2.0 and upper <= body * 0.3:
        strength = "strong" if lower >= body * 3.0 else "moderate"
        return CandlePattern("Hammer", "bullish", strength,
                             "potential reversal from bottom")
    return None


def detect_shooting_star(o, h, l, c) -> CandlePattern | None:
    """
    Shooting Star — bearish reversal at top
    Small body at bottom, long upper shadow (≥2x body), tiny lower shadow
    """
    body = _body(o, c)
    upper = _upper_shadow(o, h, c)
    lower = _lower_shadow(o, l, c)
    if body == 0:
        return None
    if upper >= body * 2.0 and lower <= body * 0.3:
        strength = "strong" if upper >= body * 3.0 else "moderate"
        return CandlePattern("ShootingStar", "bearish", strength,
                             "potential reversal from top")
    return None


def detect_marubozu(o, h, l, c) -> CandlePattern | None:
    """
    Marubozu — strong momentum, almost no shadows
    Body covers ≥90% of candle range
    """
    total = h - l
    if total == 0:
        return None
    body = _body(o, c)
    if body / total >= 0.90:
        if _is_bullish(o, c):
            return CandlePattern("BullishMarubozu", "bullish", "strong",
                                 "strong buying momentum, no hesitation")
        else:
            return CandlePattern("BearishMarubozu", "bearish", "strong",
                                 "strong selling momentum, no hesitation")
    return None


def detect_doji(o, h, l, c) -> CandlePattern | None:
    """
    Doji — indecision
    Body ≤ 5% of total range
    """
    total = h - l
    if total == 0:
        return None
    body = _body(o, c)
    if body / total <= 0.05:
        return CandlePattern("Doji", "neutral", "moderate",
                             "market indecision, watch next candle")
    return None


# ── Two candle patterns ───────────────────────────────────────

def detect_engulfing(prev_o, prev_h, prev_l, prev_c,
                     curr_o, curr_h, curr_l, curr_c) -> CandlePattern | None:
    """
    Engulfing — current candle body fully covers previous candle body
    """
    prev_body = _body(prev_o, prev_c)
    curr_body = _body(curr_o, curr_c)

    if curr_body <= prev_body:
        return None

    # Bullish Engulfing: prev bearish, curr bullish, curr body > prev body
    if (_is_bearish(prev_o, prev_c) and _is_bullish(curr_o, curr_c)
            and curr_o <= prev_c and curr_c >= prev_o):
        strength = "strong" if curr_body >= prev_body * 1.5 else "moderate"
        return CandlePattern("BullishEngulfing", "bullish", strength,
                             "buyers overwhelmed sellers, reversal likely")

    # Bearish Engulfing: prev bullish, curr bearish, curr body > prev body
    if (_is_bullish(prev_o, prev_c) and _is_bearish(curr_o, curr_c)
            and curr_o >= prev_c and curr_c <= prev_o):
        strength = "strong" if curr_body >= prev_body * 1.5 else "moderate"
        return CandlePattern("BearishEngulfing", "bearish", strength,
                             "sellers overwhelmed buyers, reversal likely")

    return None


def detect_piercing_dark_cloud(prev_o, prev_c,
                                curr_o, curr_c) -> CandlePattern | None:
    """
    Piercing Line (bullish) / Dark Cloud Cover (bearish)
    """
    prev_mid = (prev_o + prev_c) / 2

    # Piercing Line: prev bearish, curr bullish opens below prev low, closes above midpoint
    if (_is_bearish(prev_o, prev_c) and _is_bullish(curr_o, curr_c)
            and curr_o < prev_c and curr_c > prev_mid
            and curr_c < prev_o):
        return CandlePattern("PiercingLine", "bullish", "moderate",
                             "buyers pushing back, partial reversal")

    # Dark Cloud Cover: prev bullish, curr bearish opens above prev high, closes below midpoint
    if (_is_bullish(prev_o, prev_c) and _is_bearish(curr_o, curr_c)
            and curr_o > prev_c and curr_c < prev_mid
            and curr_c > prev_o):
        return CandlePattern("DarkCloudCover", "bearish", "moderate",
                             "sellers pushing back, partial reversal")

    return None


# ── Three candle patterns ─────────────────────────────────────

def detect_morning_evening_star(c1_o, c1_c,
                                 c2_o, c2_h, c2_l, c2_c,
                                 c3_o, c3_c) -> CandlePattern | None:
    """
    Morning Star (bullish) / Evening Star (bearish)
    3-candle reversal pattern
    """
    c2_body = _body(c2_o, c2_c)
    c2_range = c2_h - c2_l
    c1_body  = _body(c1_o, c1_c)
    c3_body  = _body(c3_o, c3_c)

    # Star candle = small body (indecision)
    if c2_range > 0 and c2_body / c2_range > 0.3:
        return None

    # Morning Star: bearish → star → bullish
    if (_is_bearish(c1_o, c1_c) and _is_bullish(c3_o, c3_c)
            and c3_body >= c1_body * 0.5):
        return CandlePattern("MorningStar", "bullish", "strong",
                             "3-candle reversal, high reliability")

    # Evening Star: bullish → star → bearish
    if (_is_bullish(c1_o, c1_c) and _is_bearish(c3_o, c3_c)
            and c3_body >= c1_body * 0.5):
        return CandlePattern("EveningStar", "bearish", "strong",
                             "3-candle reversal, high reliability")

    return None


def detect_three_soldiers_crows(c1_o, c1_c,
                                 c2_o, c2_c,
                                 c3_o, c3_c) -> CandlePattern | None:
    """
    Three White Soldiers (bullish) / Three Black Crows (bearish)
    3 consecutive strong candles in same direction
    """
    all_bullish = (all([_is_bullish(o, c) for o, c in
                        [(c1_o, c1_c), (c2_o, c2_c), (c3_o, c3_c)]]) and
                   c2_c > c1_c and c3_c > c2_c)

    all_bearish = (all([_is_bearish(o, c) for o, c in
                        [(c1_o, c1_c), (c2_o, c2_c), (c3_o, c3_c)]]) and
                   c2_c < c1_c and c3_c < c2_c)

    if all_bullish:
        return CandlePattern("ThreeWhiteSoldiers", "bullish", "strong",
                             "strong sustained buying, trend continuation")
    if all_bearish:
        return CandlePattern("ThreeBlackCrows", "bearish", "strong",
                             "strong sustained selling, trend continuation")
    return None


# ── Main detector ─────────────────────────────────────────────

def detect_patterns(candles: list[dict]) -> list[CandlePattern]:
    """
    Detect all patterns from recent candles
    candles = list of dicts with keys: open, high, low, close
    Order: oldest first, newest last
    Needs at least 3 candles
    """
    patterns = []
    n = len(candles)
    if n < 3:
        return patterns

    # Latest candle
    c  = candles[-1]
    c1 = candles[-2]
    c2 = candles[-3]

    o, h, l, cl = c["open"], c["high"], c["low"], c["close"]

    # Single candle
    for fn in [detect_hammer, detect_shooting_star,
               detect_marubozu, detect_doji]:
        p = fn(o, h, l, cl)
        if p: patterns.append(p)

    # Two candle
    p = detect_engulfing(c1["open"], c1["high"], c1["low"], c1["close"],
                         o, h, l, cl)
    if p: patterns.append(p)

    p = detect_piercing_dark_cloud(c1["open"], c1["close"], o, cl)
    if p: patterns.append(p)

    # Three candle
    p = detect_morning_evening_star(
        c2["open"], c2["close"],
        c1["open"], c1["high"], c1["low"], c1["close"],
        o, cl
    )
    if p: patterns.append(p)

    p = detect_three_soldiers_crows(
        c2["open"], c2["close"],
        c1["open"], c1["close"],
        o, cl
    )
    if p: patterns.append(p)

    return patterns


def format_for_sonnet(patterns: list[CandlePattern]) -> str:
    """
    Format detected patterns as context string for Sonnet prompt
    Returns empty string if no patterns
    """
    if not patterns:
        return ""

    # Prioritize: strong > moderate, reversal > continuation
    priority = {"strong": 2, "moderate": 1}
    patterns.sort(key=lambda p: priority.get(p.strength, 0), reverse=True)

    parts = []
    for p in patterns[:3]:   # max 3 patterns
        parts.append(f"{p.name}({p.strength})")

    bull = [p for p in patterns if p.direction == "bullish"]
    bear = [p for p in patterns if p.direction == "bearish"]

    if bull and not bear:
        bias = "bullish_bias"
    elif bear and not bull:
        bias = "bearish_bias"
    else:
        bias = "mixed_signal"

    return f"CANDLE: {' + '.join(parts)} → {bias}"


def get_pattern_context(df) -> str:
    """
    Helper — accepts pandas DataFrame with OHLCV columns
    Returns formatted string for Sonnet
    """
    try:
        recent = df.tail(5)
        candles = [
            {"open": row["open"], "high": row["high"],
             "low": row["low"], "close": row["close"]}
            for _, row in recent.iterrows()
        ]
        patterns = detect_patterns(candles)
        return format_for_sonnet(patterns)
    except Exception:
        return ""
