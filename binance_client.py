# ============================================================
# binance_client.py — Binance Global API Client (Clean Version)
# ============================================================

import math
import time as _time
import logging
import functools
import pandas as pd
from binance.client import Client
from binance.exceptions import BinanceAPIException

from config import (
    BINANCE_API_KEY, BINANCE_SECRET_KEY,
    BINANCE_TH_BASE_URL, USE_TESTNET,
    TRADE_AMOUNT_USDT, TAKE_PROFIT_PCT, STOP_LOSS_PCT,
    CANDLE_INTERVAL, CANDLE_LIMIT,
)

logger = logging.getLogger("TradingBot")


# ── Retry with exponential backoff ────────────────────────────
def _retry(max_attempts: int = 3, base_delay: float = 1.0, exceptions=(Exception,)):
    """Decorator: retry on transient errors with exponential backoff."""
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            delay = base_delay
            for attempt in range(1, max_attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except BinanceAPIException as e:
                    # 4xx = client error (bad symbol, low balance) → don't retry
                    if e.status_code and 400 <= e.status_code < 500:
                        raise
                    if attempt == max_attempts:
                        raise
                    logger.warning(
                        f"[RETRY] {fn.__name__} attempt {attempt}/{max_attempts} "
                        f"BinanceAPIError: {e} — retry in {delay:.1f}s"
                    )
                except exceptions as e:
                    if attempt == max_attempts:
                        raise
                    logger.warning(
                        f"[RETRY] {fn.__name__} attempt {attempt}/{max_attempts} "
                        f"error: {e} — retry in {delay:.1f}s"
                    )
                _time.sleep(delay)
                delay = min(delay * 2, 30.0)   # cap at 30s
        return wrapper
    return decorator


class BinanceTrader:
    def __init__(self):
        self.client = Client(BINANCE_API_KEY, BINANCE_SECRET_KEY)
        if USE_TESTNET:
            self.client.API_URL = "https://testnet.binance.vision/api"
            logger.info("Binance connected (testnet=True)")
        else:
            self.client.API_URL = f"{BINANCE_TH_BASE_URL}/api"
            logger.info(f"Binance TH connected → {BINANCE_TH_BASE_URL}")

    @_retry(max_attempts=3, base_delay=1.0)
    def get_price(self, symbol: str) -> float:
        try:
            return float(self.client.get_symbol_ticker(symbol=symbol)["price"])
        except BinanceAPIException as e:
            logger.error(f"get_price {symbol}: {e}")
            return 0.0

    @_retry(max_attempts=3, base_delay=2.0)
    def get_candles(self, symbol: str, interval: str = None, limit: int = None) -> pd.DataFrame:
        klines = self.client.get_klines(
            symbol=symbol,
            interval=interval or CANDLE_INTERVAL,
            limit=limit or CANDLE_LIMIT,
        )
        df = pd.DataFrame(klines, columns=[
            "open_time","open","high","low","close","volume",
            "close_time","quote_vol","trades","taker_buy_base",
            "taker_buy_quote","ignore",
        ])
        for col in ["open","high","low","close","volume"]:
            df[col] = pd.to_numeric(df[col])
        df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
        return df

    @_retry(max_attempts=3, base_delay=2.0)
    def get_candles_1h(self, symbol: str, limit: int = 200) -> pd.DataFrame:
        klines = self.client.get_klines(
            symbol=symbol, interval="1h", limit=limit,
        )
        df = pd.DataFrame(klines, columns=[
            "open_time","open","high","low","close","volume",
            "close_time","quote_vol","trades","taker_buy_base",
            "taker_buy_quote","ignore",
        ])
        for col in ["open","high","low","close","volume"]:
            df[col] = pd.to_numeric(df[col])
        df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
        return df

    def get_symbol_info(self, symbol: str) -> dict:
        try:
            info   = self.client.get_symbol_info(symbol)
            result = {"step_size": 0.001, "tick_size": 0.01, "min_notional": 10.0}
            if info:
                for f in info.get("filters", []):
                    if f["filterType"] == "LOT_SIZE":
                        result["step_size"] = float(f["stepSize"])
                    elif f["filterType"] == "PRICE_FILTER":
                        result["tick_size"] = float(f["tickSize"])
                    elif f["filterType"] in ("MIN_NOTIONAL", "NOTIONAL"):
                        result["min_notional"] = float(f.get("minNotional", 10.0))
            return result
        except Exception as e:
            logger.error(f"get_symbol_info {symbol}: {e}")
            return {"step_size": 0.001, "tick_size": 0.01, "min_notional": 10.0}

    def _round_qty(self, qty: float, step: float) -> float:
        """ปัด qty ตาม step_size เสมอ"""
        if step <= 0:
            return qty
        precision = max(0, -int(math.log10(step))) if step < 1 else 0
        rounded   = round(int(qty / step) * step, precision)
        if rounded <= 0 and qty > 0:
            rounded = round(step, precision)
        return rounded

    def _calc_qty(self, symbol: str, price: float,
                  usdt_amount: float = None) -> float:
        if usdt_amount is None:
            usdt_amount = TRADE_AMOUNT_USDT
        info = self.get_symbol_info(symbol)
        raw  = usdt_amount / price
        return self._round_qty(raw, info["step_size"])

    def buy_limit(self, symbol: str, usdt_amount: float = None,
                  slippage_pct: float = 0.1,
                  timeout_s: int = 30) -> dict | None:
        """
        พยายามซื้อด้วย limit order ก่อน (ต่ำกว่าตลาด slippage_pct%)
        ถ้า timeout → cancel → fallback market order
        ป้องกัน slippage ในช่วง volatile
        """
        import time as _time
        try:
            price       = self.get_price(symbol)
            if price <= 0: return None
            limit_price = round(price * (1 - slippage_pct/100), 8)
            info        = self.get_symbol_info(symbol)
            step        = info["step_size"]
            amount      = usdt_amount or TRADE_AMOUNT_USDT
            qty         = self._round_qty(amount / limit_price, step)

            if qty <= 0:
                return self.buy_market(symbol, amount)

            # format price ตาม tick_size
            tick      = info["tick_size"]
            tick_prec = max(0, -int(math.log10(tick))) if tick < 1 else 0
            lp_str    = f"{limit_price:.{tick_prec}f}"

            logger.info(
                f"  [LIMIT] {symbol} qty={qty} @ ${limit_price:,.4f} "
                f"(market=${price:,.4f})"
            )
            order    = self.client.order_limit_buy(
                symbol=symbol, quantity=qty, price=lp_str
            )
            order_id = order.get("orderId")

            # รอ fill
            start = _time.time()
            while _time.time() - start < timeout_s:
                _time.sleep(2)
                status = self.client.get_order(
                    symbol=symbol, orderId=order_id)
                if status["status"] == "FILLED":
                    fills = status.get("fills", [])
                    if fills:
                        tc = sum(float(f["price"])*float(f["qty"]) for f in fills)
                        tq = sum(float(f["qty"]) for f in fills)
                        entry = tc/tq if tq > 0 else limit_price
                    else:
                        entry = limit_price
                    logger.info(f"  [LIMIT FILLED] {symbol} @ ${entry:,.4f}")
                    return {
                        "symbol":      symbol,
                        "qty":         self._round_qty(qty, step),
                        "entry_price": round(entry, 8),
                        "tp_price":    round(entry*(1+TAKE_PROFIT_PCT/100), 8),
                        "sl_price":    round(entry*(1-STOP_LOSS_PCT/100), 8),
                        "order_id":    order_id,
                    }
                elif status["status"] in ("CANCELED","REJECTED","EXPIRED"):
                    break

            # timeout → cancel
            try:
                self.client.cancel_order(symbol=symbol, orderId=order_id)
            except Exception:
                pass
            logger.warning(f"  [LIMIT TIMEOUT] {symbol} → market order")
            return self.buy_market(symbol, amount)

        except BinanceAPIException as e:
            logger.error(f"buy_limit {symbol}: {e}")
            return self.buy_market(symbol, usdt_amount)
        except Exception as e:
            logger.error(f"buy_limit {symbol} unexpected: {e}")
            return self.buy_market(symbol, usdt_amount)

    def buy_market(self, symbol: str, usdt_amount: float = None) -> dict | None:
        try:
            price = self.get_price(symbol)
            info  = self.get_symbol_info(symbol)
            step  = info["step_size"]
            qty   = self._round_qty(
                (usdt_amount or TRADE_AMOUNT_USDT) / price, step
            )

            if qty <= 0:
                logger.warning(f"buy_market {symbol}: qty={qty} ต่ำเกินไป")
                return None

            logger.info(f"BUY {symbol} qty={qty} @ ~${price:,.4f}")
            order = self.client.order_market_buy(symbol=symbol, quantity=qty)

            fills = order.get("fills", [])
            if fills:
                total_cost = sum(float(f["price"]) * float(f["qty"]) for f in fills)
                total_qty  = sum(float(f["qty"]) for f in fills)
                entry      = total_cost / total_qty if total_qty > 0 else price
                real_qty   = self._round_qty(total_qty, step)
            else:
                entry    = price
                real_qty = qty

            tp = round(entry * (1 + TAKE_PROFIT_PCT / 100), 8)
            sl = round(entry * (1 - STOP_LOSS_PCT   / 100), 8)

            return {
                "symbol":      symbol,
                "qty":         real_qty,
                "entry_price": round(entry, 8),
                "tp_price":    tp,
                "sl_price":    sl,
                "order_id":    order.get("orderId"),
            }

        except BinanceAPIException as e:
            logger.error(f"buy_market {symbol}: {e}")
            return None
        except Exception as e:
            logger.error(f"buy_market {symbol} unexpected: {e}")
            return None

    def sell_market(self, symbol: str, qty: float) -> dict | None:
        try:
            info  = self.get_symbol_info(symbol)
            step  = info["step_size"]

            # ดึง qty จริงจาก Binance เพื่อป้องกัน BNB fee หักแล้ว qty ไม่ตรง
            asset = symbol.replace("USDT", "")
            try:
                bal      = self.client.get_asset_balance(asset=asset)
                real_bal = float(bal["free"]) if bal else qty
                qty      = min(qty, real_bal)
            except Exception:
                pass  # ใช้ qty เดิม

            qty = math.floor(qty / step) * step
            qty = round(qty, 8)
            if qty <= 0:
                logger.warning(f"sell_market {symbol}: qty={qty} too small after floor")
                return None

            order = self.client.order_market_sell(symbol=symbol, quantity=qty)
            logger.info(f"[SELL] {symbol} qty={qty} order={order.get('orderId')}")
            return order

        except BinanceAPIException as e:
            logger.error(f"sell_market {symbol}: {e}")
            return None
        except Exception as e:
            logger.error(f"sell_market {symbol} unexpected: {e}")
            return None

    def get_balance_usdt(self) -> float:
        try:
            bal = self.client.get_asset_balance(asset="USDT")
            return float(bal["free"]) if bal else 0.0
        except Exception as e:
            logger.error(f"get_balance_usdt: {e}")
            return 0.0

    def get_total_equity(self, positions: dict) -> float:
        """คำนวณ portfolio equity = USDT balance + ค่า positions ปัจจุบัน"""
        try:
            usdt = self.get_balance_usdt()
            pos_value = 0.0
            for symbol, pos in positions.items():
                try:
                    price = self.get_price(symbol)
                    pos_value += pos.get("qty", 0) * price
                except Exception:
                    pos_value += pos.get("cost", 0)
            return usdt + pos_value
        except Exception as e:
            logger.error(f"get_total_equity: {e}")
            return 0.0
