"""
api_server.py — Flask API server for trading bot dashboard
Serves state.json, lessons.json, signal.json, and bot logs

Usage:
    pip install flask flask-cors
    python api_server.py

Endpoints:
    GET /api/state       → state.json (positions, stats, trade_history, daily)
    GET /api/lessons     → lessons.json
    GET /api/signal      → signal.json (latest signals per pair)
    GET /api/logs        → last N lines of bot.log
    GET /api/health      → server health check
    GET /api/summary     → aggregated dashboard summary
"""

import json
import os
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

try:
    from config import BTC_GATE_ENABLED, TIME_STOP_ENABLED, TIME_STOP_HOURS
except Exception:
    BTC_GATE_ENABLED, TIME_STOP_ENABLED, TIME_STOP_HOURS = True, True, 140

# ─── Config ───────────────────────────────────────────────────
BASE_DIR     = Path(__file__).parent
STATE_FILE   = BASE_DIR / "state.json"
BACKUP_FILE  = BASE_DIR / "state_backup.json"
LESSONS_FILE = BASE_DIR / "lessons.json"
SIGNAL_FILE  = BASE_DIR / "signal.json"
LOG_FILE     = BASE_DIR / "bot.log"
DEFAULT_LOG_LINES = 200

app = Flask(__name__, static_folder=str(BASE_DIR), static_url_path='')
CORS(app)

@app.route('/')
def index():
    return send_from_directory(BASE_DIR, 'dashboard.html')


# ─── Helpers ──────────────────────────────────────────────────
def _read_json(path: Path, fallback):
    """Read JSON file safely, return fallback on error."""
    for f in [path, BASE_DIR / (path.stem + "_backup.json")]:
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
    return fallback


def _read_log(n: int = DEFAULT_LOG_LINES) -> list[str]:
    """Return last N lines from bot.log."""
    if not LOG_FILE.exists():
        return []
    with LOG_FILE.open(encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    return [l.rstrip() for l in lines[-n:]]


# ─── Routes ───────────────────────────────────────────────────

@app.route("/api/health")
def health():
    """Health check — also returns file freshness."""
    def _mtime(p: Path):
        return datetime.fromtimestamp(p.stat().st_mtime).isoformat() if p.exists() else None

    return jsonify({
        "status": "ok",
        "server_time": datetime.now().isoformat(),
        "files": {
            "state":   _mtime(STATE_FILE),
            "lessons": _mtime(LESSONS_FILE),
            "signal":  _mtime(SIGNAL_FILE),
            "log":     _mtime(LOG_FILE),
        },
        "regime_filters": {
            "btc_gate_enabled":  BTC_GATE_ENABLED,
            "time_stop_enabled": TIME_STOP_ENABLED,
            "time_stop_hours":   TIME_STOP_HOURS,
        },
    })


@app.route("/api/state")
def get_state():
    """Full state.json — positions, trade_history, stats, daily."""
    state = _read_json(STATE_FILE, {
        "positions":     {},
        "trade_history": [],
        "stats": {"total_trades": 0, "wins": 0, "losses": 0, "total_pnl": 0.0},
        "daily": {"date": str(datetime.today().date()), "loss_pct": 0.0},
        "btc_gate_active": False,
    })
    # ค่า default เผื่อ state.json เก่า (รันก่อนมี btc_gate feature) ไม่มี key นี้
    state.setdefault("btc_gate_active", False)
    return jsonify(state)


@app.route("/api/lessons")
def get_lessons():
    """lessons.json — lesson engine records."""
    lessons = _read_json(LESSONS_FILE, [])
    # Optional: filter by pair
    pair = request.args.get("pair")
    if pair:
        lessons = [l for l in lessons if l.get("symbol") == pair.upper()]
    return jsonify(lessons)


@app.route("/api/signal")
def get_signal():
    """signal.json — latest signal per pair from scheduler."""
    signal = _read_json(SIGNAL_FILE, {})
    return jsonify(signal)


@app.route("/api/logs")
def get_logs():
    """Last N lines of bot.log. Query param: ?n=100"""
    try:
        n = int(request.args.get("n", DEFAULT_LOG_LINES))
        n = min(max(n, 10), 1000)  # clamp 10-1000
    except ValueError:
        n = DEFAULT_LOG_LINES

    lines = _read_log(n)
    return jsonify({"lines": lines, "count": len(lines)})


@app.route("/api/summary")
def get_summary():
    """Aggregated summary for dashboard Overview page."""
    state   = _read_json(STATE_FILE, {})
    signal  = _read_json(SIGNAL_FILE, {})
    lessons = _read_json(LESSONS_FILE, [])

    stats   = state.get("stats", {})
    daily   = state.get("daily", {})
    positions = state.get("positions", {})
    history   = state.get("trade_history", [])

    total_trades = stats.get("total_trades", 0)
    wins         = stats.get("wins", 0)
    losses       = stats.get("losses", 0)
    win_rate     = round(wins / total_trades * 100, 1) if total_trades > 0 else 0.0

    # Capital deployed (sum of position values)
    capital_deployed = sum(
        p.get("entry_price", 0) * p.get("quantity", 0)
        for p in positions.values()
    )

    # Latest signals summary
    signals_summary = []
    for pair, data in signal.items():
        if isinstance(data, dict):
            signals_summary.append({
                "pair":       pair,
                "action":     data.get("action", "HOLD"),
                "confidence": data.get("confidence", 0),
                "score":      data.get("score", 0),
                "regime":     data.get("regime", "UNKNOWN"),
            })

    # Time-stop countdown per open position (TS35 = TIME_STOP_HOURS, default 140h)
    positions_summary = []
    for sym, pos in positions.items():
        opened_at = pos.get("opened_at")
        hours_open = None
        time_stop_remaining_h = None
        if opened_at:
            try:
                opened_dt = datetime.fromisoformat(opened_at)
                hours_open = round((datetime.now() - opened_dt).total_seconds() / 3600, 1)
                if TIME_STOP_ENABLED:
                    time_stop_remaining_h = round(TIME_STOP_HOURS - hours_open, 1)
            except Exception:
                pass
        positions_summary.append({
            "symbol":               sym,
            "entry_price":          pos.get("entry_price", 0),
            "tp_price":             pos.get("tp_price", 0),
            "sl_price":             pos.get("sl_price", 0),
            "opened_at":            opened_at,
            "hours_open":           hours_open,
            "time_stop_remaining_h": time_stop_remaining_h,
        })

    return jsonify({
        "stats": {
            "total_trades":     total_trades,
            "wins":             wins,
            "losses":           losses,
            "win_rate":         win_rate,
            "total_pnl":        round(stats.get("total_pnl", 0.0), 2),
        },
        "daily": {
            "date":      daily.get("date"),
            "loss_pct":  round(daily.get("loss_pct", 0.0), 2),
        },
        "open_positions":    len(positions),
        "positions_detail":  positions_summary,
        "capital_deployed":  round(capital_deployed, 2),
        "total_lessons":     len(lessons),
        "signals":           signals_summary,
        "btc_gate_active":   state.get("btc_gate_active", False),
        "regime_filters": {
            "btc_gate_enabled":  BTC_GATE_ENABLED,
            "time_stop_enabled": TIME_STOP_ENABLED,
            "time_stop_hours":   TIME_STOP_HOURS,
        },
    })


@app.route("/api/fear_greed")
def get_fear_greed_api():
    """ดึง Fear & Greed Index จาก alternative.me (ฟรี ไม่ต้อง key)"""
    try:
        import requests as req
        r = req.get("https://api.alternative.me/fng/?limit=1", timeout=5)
        data = r.json()["data"][0]
        val  = int(data["value"])
        lbl  = data["value_classification"]
        return jsonify({"value": val, "label": lbl})
    except Exception as e:
        return jsonify({"value": 50, "label": "Neutral", "error": str(e)})


@app.route("/api/balance")
def get_balance():
    """ดึง USDT balance จาก Binance + คำนวณ portfolio value จริง"""
    try:
        from binance.client import Client
        from config import BINANCE_API_KEY, BINANCE_SECRET_KEY
        client = Client(BINANCE_API_KEY, BINANCE_SECRET_KEY)
        account = client.get_account()
        balances = {b["asset"]: float(b["free"]) + float(b["locked"])
                    for b in account["balances"] if float(b["free"]) + float(b["locked"]) > 0}
        usdt = balances.get("USDT", 0.0)

        # คำนวณมูลค่า open positions
        state = _read_json(STATE_FILE, {})
        positions = state.get("positions", {})
        pos_value = 0.0
        pos_detail = []
        for sym, pos in positions.items():
            try:
                ticker = client.get_symbol_ticker(symbol=sym)
                cur_price = float(ticker["price"])
                qty = pos.get("qty", 0)
                value = cur_price * qty
                entry = pos.get("entry_price", cur_price)
                pnl_pct = (cur_price - entry) / entry * 100 if entry > 0 else 0
                pnl_usdt = (cur_price - entry) * qty
                pos_value += value
                opened_at = pos.get("opened_at")
                hours_open = None
                if opened_at:
                    try:
                        hours_open = round((datetime.now() - datetime.fromisoformat(opened_at)).total_seconds() / 3600, 1)
                    except Exception:
                        pass
                pos_detail.append({
                    "sym": sym, "qty": qty,
                    "entry": entry, "current": cur_price,
                    "value": round(value, 2),
                    "pnl_pct": round(pnl_pct, 2),
                    "pnl_usdt": round(pnl_usdt, 2),
                    "tp": pos.get("tp_price", 0),
                    "sl": pos.get("sl_price", 0),
                    "trailing_active": pos.get("trailing_active", False),
                    "trailing_sl": pos.get("trailing_sl", 0),
                    "opened_at": opened_at,
                    "hours_open": hours_open,
                    "time_stop_hours": TIME_STOP_HOURS if TIME_STOP_ENABLED else None,
                })
            except Exception:
                pass

        portfolio_value = round(usdt + pos_value, 2)
        stats = state.get("stats", {})
        total_pnl = stats.get("total_pnl", 0.0)

        return jsonify({
            "usdt_balance":    round(usdt, 2),
            "positions_value": round(pos_value, 2),
            "portfolio_value": portfolio_value,
            "total_pnl":       round(total_pnl, 2),
            "daily_loss_pct":  state.get("daily", {}).get("loss_pct", 0.0),
            "positions":       pos_detail,
            "stats":           stats,
            "trade_history":   state.get("trade_history", [])[-50:],
            "btc_gate_active": state.get("btc_gate_active", False),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/dashboard_realtime")
def realtime_dashboard():
    return send_from_directory(BASE_DIR, "dashboard_realtime.html")


# ─── Main ─────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.environ.get("DASHBOARD_PORT", 8050))
    print(f"🚀 API Server running at http://localhost:{port}")
    print(f"   state.json:   {'✅' if STATE_FILE.exists() else '⚠️  not found'}")
    print(f"   lessons.json: {'✅' if LESSONS_FILE.exists() else '⚠️  not found'}")
    print(f"   signal.json:  {'✅' if SIGNAL_FILE.exists() else '⚠️  not found'}")
    print(f"   bot.log:      {'✅' if LOG_FILE.exists() else '⚠️  not found'}")
    app.run(host="0.0.0.0", port=port, debug=False)
