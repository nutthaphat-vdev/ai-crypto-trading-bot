"""
bot_gui.py — AI Trading Bot GUI Controller
รันไฟล์นี้ไฟล์เดียว ไม่ต้อง setup อะไรเพิ่ม

Usage:
    python bot_gui.py
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
import subprocess
import threading
import os
import sys
import time
from pathlib import Path

# ─── Paths ────────────────────────────────────────────────────
# รองรับทั้ง .py และ PyInstaller .exe
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent

# หา python.exe จริงๆ (ไม่ใช่ตัว .exe ของเรา)
def _find_python() -> str:
    """หา python executable ที่ใช้งานได้จริง"""
    if not getattr(sys, "frozen", False):
        return sys.executable  # ถ้ารันเป็น .py ใช้ตัวนี้ได้เลย

    # frozen (.exe) — หา python.exe ใน PATH
    import shutil
    for candidate in ["python", "python3", "python.exe"]:
        found = shutil.which(candidate)
        if found:
            return found

    # fallback: หาจาก registry หรือ common paths
    common = [
        r"C:\Users\User\AppData\Local\Programs\Python\Python312\python.exe",
        r"C:\Python312\python.exe",
        r"C:\Python311\python.exe",
        r"C:\Python310\python.exe",
    ]
    for p in common:
        if Path(p).exists():
            return p

    return "python"  # หวังว่า PATH จะมี
ENV_FILE  = BASE_DIR / ".env"
BOT_LOG   = BASE_DIR / "bot_pro.log"
BOT_SCRIPT = BASE_DIR / "bot.py"
PYTHON    = _find_python()

# ─── Colors ───────────────────────────────────────────────────
BG       = "#0d0d0f"
SURFACE  = "#18181b"
BORDER   = "#27272a"
TEXT     = "#e4e4e7"
MUTED    = "#71717a"
GREEN    = "#22c55e"
RED      = "#ef4444"
YELLOW   = "#eab308"
BLUE     = "#3b82f6"
GREEN_DIM = "#14532d"
RED_DIM   = "#7f1d1d"

# ─── Env helpers ──────────────────────────────────────────────
def read_env() -> dict:
    env = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    return env

def write_env_key(key: str, value: str):
    if not ENV_FILE.exists():
        ENV_FILE.write_text(f"{key}={value}\n", encoding="utf-8")
        return
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    found = False
    for i, line in enumerate(lines):
        if line.strip().startswith(f"{key}=") or line.strip().startswith(f"{key} ="):
            lines[i] = f"{key}={value}"
            found = True
            break
    if not found:
        lines.append(f"{key}={value}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")

def is_paper_trade() -> bool:
    return read_env().get("PAPER_TRADE", "False").lower() == "true"

# ─── Main App ─────────────────────────────────────────────────
class BotGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.bot_proc: subprocess.Popen | None = None
        self._log_offset = 0
        self._running = True

        self._build_ui()
        self._start_log_watcher()
        self._start_status_watcher()

    # ── UI Build ──────────────────────────────────────────────
    def _build_ui(self):
        r = self.root
        r.title("AI Trading Bot")
        r.configure(bg=BG)
        r.geometry("820x600")
        r.minsize(700, 500)
        r.resizable(True, True)

        # ── Header ────────────────────────────────────────────
        hdr = tk.Frame(r, bg=SURFACE, pady=12)
        hdr.pack(fill="x")

        tk.Label(hdr, text="⬡ AI Trading Bot",
                 bg=SURFACE, fg=TEXT,
                 font=("Consolas", 15, "bold")).pack(side="left", padx=20)

        self.status_dot = tk.Label(hdr, text="●", fg=RED, bg=SURFACE,
                                   font=("Consolas", 14))
        self.status_dot.pack(side="left")
        self.status_lbl = tk.Label(hdr, text="Stopped",
                                   fg=MUTED, bg=SURFACE,
                                   font=("Consolas", 11))
        self.status_lbl.pack(side="left", padx=6)

        # clock
        self.clock_lbl = tk.Label(hdr, text="", fg=MUTED, bg=SURFACE,
                                  font=("Consolas", 10))
        self.clock_lbl.pack(side="right", padx=20)
        self._tick_clock()

        # ── Control Bar ───────────────────────────────────────
        ctrl = tk.Frame(r, bg=BG, pady=10, padx=20)
        ctrl.pack(fill="x")

        # Start/Stop button
        self.btn_startstop = tk.Button(
            ctrl, text="▶  Start Bot", width=14,
            bg=GREEN_DIM, fg=GREEN, activebackground=GREEN_DIM,
            activeforeground=GREEN, relief="flat", bd=0,
            font=("Consolas", 11, "bold"), cursor="hand2",
            command=self._toggle_bot
        )
        self.btn_startstop.pack(side="left", padx=(0, 10))

        # Paper Trade toggle
        self.paper_var = tk.BooleanVar(value=is_paper_trade())
        paper_frame = tk.Frame(ctrl, bg=BG)
        paper_frame.pack(side="left", padx=10)

        tk.Label(paper_frame, text="Paper Trade",
                 fg=MUTED, bg=BG,
                 font=("Consolas", 10)).pack(side="left", padx=(0, 6))

        self.paper_toggle = tk.Checkbutton(
            paper_frame,
            variable=self.paper_var,
            bg=BG, activebackground=BG,
            fg=YELLOW, selectcolor=BG,
            font=("Consolas", 10),
            command=self._on_paper_toggle,
            cursor="hand2"
        )
        self.paper_toggle.pack(side="left")

        self.paper_lbl = tk.Label(
            paper_frame,
            text="ON" if self.paper_var.get() else "OFF",
            fg=YELLOW if self.paper_var.get() else MUTED,
            bg=BG, font=("Consolas", 10, "bold")
        )
        self.paper_lbl.pack(side="left", padx=4)

        # Dashboard button
        self.btn_dashboard = tk.Button(
            ctrl, text="📊 Dashboard", width=12,
            bg="#1e3a5f", fg=BLUE, activebackground="#1e3a5f",
            activeforeground=BLUE, relief="flat", bd=0,
            font=("Consolas", 10), cursor="hand2",
            command=self._toggle_dashboard
        )
        self.btn_dashboard.pack(side="left", padx=10)
        self.dash_proc: subprocess.Popen | None = None

        # Clear log button
        tk.Button(
            ctrl, text="Clear Log", width=9,
            bg=BORDER, fg=MUTED, activebackground=BORDER,
            relief="flat", bd=0,
            font=("Consolas", 10), cursor="hand2",
            command=self._clear_log
        ).pack(side="right")

        # Log filter
        filter_frame = tk.Frame(ctrl, bg=BG)
        filter_frame.pack(side="right", padx=10)
        tk.Label(filter_frame, text="Filter:", fg=MUTED, bg=BG,
                 font=("Consolas", 10)).pack(side="left")
        self.filter_var = tk.StringVar(value="ALL")
        for opt in ["ALL", "BUY", "SELL", "WARN", "ERROR"]:
            tk.Radiobutton(
                filter_frame, text=opt, variable=self.filter_var,
                value=opt, bg=BG, fg=MUTED,
                selectcolor=BG, activebackground=BG,
                font=("Consolas", 9), cursor="hand2",
                command=self._refilter_log
            ).pack(side="left", padx=2)

        # ── Stats Bar ─────────────────────────────────────────
        stats_frame = tk.Frame(r, bg=SURFACE, pady=6, padx=20)
        stats_frame.pack(fill="x")

        self.stat_labels = {}
        for key, label in [("positions", "Positions"), ("pnl", "Total PnL"),
                            ("wr", "Win Rate"), ("dd", "Max DD")]:
            f = tk.Frame(stats_frame, bg=SURFACE, padx=12)
            f.pack(side="left")
            tk.Label(f, text=label, fg=MUTED, bg=SURFACE,
                     font=("Consolas", 9)).pack()
            lbl = tk.Label(f, text="—", fg=TEXT, bg=SURFACE,
                           font=("Consolas", 11, "bold"))
            lbl.pack()
            self.stat_labels[key] = lbl

        # ── Log View ──────────────────────────────────────────
        log_frame = tk.Frame(r, bg=BG)
        log_frame.pack(fill="both", expand=True, padx=16, pady=(8, 16))

        tk.Label(log_frame, text="LIVE LOG", fg=MUTED, bg=BG,
                 font=("Consolas", 9)).pack(anchor="w", pady=(0, 4))

        self.log_text = tk.Text(
            log_frame, bg=SURFACE, fg=TEXT,
            font=("Consolas", 10), relief="flat",
            bd=0, state="disabled",
            wrap="none",
            insertbackground=TEXT,
        )
        self.log_text.pack(fill="both", expand=True)

        # Color tags
        self.log_text.tag_config("buy",   foreground=GREEN)
        self.log_text.tag_config("sell",  foreground=RED)
        self.log_text.tag_config("warn",  foreground=YELLOW)
        self.log_text.tag_config("error", foreground=RED)
        self.log_text.tag_config("info",  foreground=TEXT)
        self.log_text.tag_config("muted", foreground=MUTED)

        # scrollbar
        sb = tk.Scrollbar(log_frame, command=self.log_text.yview, bg=BORDER)
        sb.pack(side="right", fill="y")
        self.log_text.config(yscrollcommand=sb.set)

        self._all_log_lines: list[tuple[str, str]] = []  # (tag, line)

    # ── Bot Control ───────────────────────────────────────────
    def _toggle_bot(self):
        if self.bot_proc and self.bot_proc.poll() is None:
            self._stop_bot()
        else:
            self._start_bot()

    def _start_bot(self):
        if self.bot_proc and self.bot_proc.poll() is None:
            return
        self._log_append("info", f"[GUI] Python: {PYTHON}\n")
        self._log_append("info", f"[GUI] Starting bot → {BOT_SCRIPT}\n")
        try:
            self.bot_proc = subprocess.Popen(
                [PYTHON, str(BOT_SCRIPT)],
                cwd=str(BASE_DIR),
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            self._set_status(True)
        except Exception as e:
            self._log_append("error", f"[GUI] Start failed: {e}\n")

    def _stop_bot(self):
        if not self.bot_proc:
            return
        self._log_append("warn", "[GUI] Stopping bot...\n")
        try:
            self.bot_proc.terminate()
            self.bot_proc.wait(timeout=8)
        except Exception:
            try: self.bot_proc.kill()
            except Exception: pass
        self.bot_proc = None
        self._set_status(False)

    def _set_status(self, running: bool):
        if running:
            self.status_dot.config(fg=GREEN)
            self.status_lbl.config(text="Running", fg=GREEN)
            self.btn_startstop.config(text="⏹  Stop Bot",
                                      bg=RED_DIM, fg=RED,
                                      activeforeground=RED)
        else:
            self.status_dot.config(fg=RED)
            self.status_lbl.config(text="Stopped", fg=MUTED)
            self.btn_startstop.config(text="▶  Start Bot",
                                      bg=GREEN_DIM, fg=GREEN,
                                      activeforeground=GREEN)

    # ── Paper Trade Toggle ────────────────────────────────────
    # ── Dashboard ─────────────────────────────────────────────
    def _toggle_dashboard(self):
        """รัน api_server.py แล้วเปิด dashboard.html ใน browser"""
        api_script = BASE_DIR / "api_server.py"
        dashboard  = BASE_DIR / "dashboard.html"

        if not api_script.exists():
            self._log_append("error", "[GUI] api_server.py not found\n")
            return
        if not dashboard.exists():
            self._log_append("error", "[GUI] dashboard.html not found\n")
            return

        # ถ้า api_server ยังไม่รัน → รันก่อน
        if not self.dash_proc or self.dash_proc.poll() is not None:
            self._log_append("info", "[GUI] Starting api_server.py...\n")
            try:
                self.dash_proc = subprocess.Popen(
                    [PYTHON, str(api_script)],
                    cwd=str(BASE_DIR),
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
            except Exception as e:
                self._log_append("error", f"[GUI] api_server start failed: {e}\n")
                return

        # รอ 1.5s ให้ Flask พร้อม แล้วเปิด browser
        def open_after_delay():
            import time, webbrowser
            time.sleep(1.5)
            webbrowser.open("http://localhost:8050/dashboard_realtime")
            self.root.after(0, self._log_append, "info",
                            f"[GUI] Dashboard opened → {dashboard.name}\n")
            self.root.after(0, self.btn_dashboard.config,
                            {"text": "📊 Dashboard ●", "fg": GREEN})

        threading.Thread(target=open_after_delay, daemon=True).start()

    def _on_paper_toggle(self):
        val = self.paper_var.get()
        write_env_key("PAPER_TRADE", "True" if val else "False")
        self.paper_lbl.config(
            text="ON" if val else "OFF",
            fg=YELLOW if val else MUTED
        )
        mode = "PAPER MODE" if val else "LIVE MODE"
        self._log_append("warn", f"[GUI] Switched to {mode} — restart bot to apply\n")

    # ── Log Watcher ───────────────────────────────────────────
    def _start_log_watcher(self):
        def watch():
            self._log_offset = 0
            while self._running:
                try:
                    if BOT_LOG.exists():
                        with BOT_LOG.open("r", encoding="utf-8", errors="replace") as f:
                            f.seek(self._log_offset)
                            new = f.read()
                            if new:
                                self._log_offset = f.tell()
                                for line in new.splitlines(keepends=True):
                                    tag = self._classify(line)
                                    self.root.after(0, self._log_append, tag, line)
                except Exception:
                    pass
                time.sleep(0.25)  # 250ms poll — low latency

        t = threading.Thread(target=watch, daemon=True)
        t.start()

    def _classify(self, line: str) -> str:
        u = line.upper()
        if "ERROR" in u:              return "error"
        if "[BUY]"  in u or "FILLED" in u or "PAPER] BUY" in u: return "buy"
        if "[SELL]" in u or "SL HIT" in u or "TP HIT" in u or "PAPER] SELL" in u: return "sell"
        if "WARN"   in u or "SKIP"   in u: return "warn"
        if any(x in u for x in ["INFO]", "SCAN", "F&G", "REGIME", "STATS", "PORTFOLIO"]): return "info"
        return "muted"

    def _log_append(self, tag: str, line: str):
        f = self.filter_var.get()
        self._all_log_lines.append((tag, line))
        if len(self._all_log_lines) > 2000:
            self._all_log_lines = self._all_log_lines[-1500:]

        if f != "ALL":
            if f == "BUY"   and tag != "buy":   return
            if f == "SELL"  and tag != "sell":  return
            if f == "WARN"  and tag != "warn":  return
            if f == "ERROR" and tag != "error": return

        self.log_text.config(state="normal")
        self.log_text.insert("end", line, tag)
        # keep last 500 lines visible
        lines = int(self.log_text.index("end-1c").split(".")[0])
        if lines > 500:
            self.log_text.delete("1.0", f"{lines-400}.0")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def _refilter_log(self):
        f = self.filter_var.get()
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        for tag, line in self._all_log_lines[-400:]:
            if f == "ALL" or (
                f == "BUY"   and tag == "buy"   or
                f == "SELL"  and tag == "sell"  or
                f == "WARN"  and tag == "warn"  or
                f == "ERROR" and tag == "error"
            ):
                self.log_text.insert("end", line, tag)
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def _clear_log(self):
        self._all_log_lines.clear()
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.config(state="disabled")

    # ── Status Watcher ────────────────────────────────────────
    def _start_status_watcher(self):
        def watch():
            while self._running:
                running = self.bot_proc and self.bot_proc.poll() is None
                self.root.after(0, self._set_status, bool(running))
                # parse state.json for stats
                try:
                    import json
                    state_file = BASE_DIR / "state.json"
                    if state_file.exists():
                        s = json.loads(state_file.read_text(encoding="utf-8"))
                        stats = s.get("stats", {})
                        pos   = s.get("positions", {})
                        total = stats.get("total_trades", 0)
                        wins  = stats.get("wins", 0)
                        wr    = f"{wins/total*100:.1f}%" if total > 0 else "—"
                        pnl   = stats.get("total_pnl", 0)
                        pnl_s = f"${pnl:+,.0f}"
                        self.root.after(0, self._update_stats,
                                        str(len(pos)), pnl_s, wr, "—")
                except Exception:
                    pass
                time.sleep(5)

        t = threading.Thread(target=watch, daemon=True)
        t.start()

    def _update_stats(self, pos, pnl, wr, dd):
        self.stat_labels["positions"].config(text=pos)
        self.stat_labels["pnl"].config(
            text=pnl,
            fg=GREEN if pnl.startswith("$+") else RED if pnl.startswith("$-") else TEXT
        )
        self.stat_labels["wr"].config(text=wr)
        self.stat_labels["dd"].config(text=dd)

    # ── Clock ────────────────────────────────────────────────
    def _tick_clock(self):
        from datetime import datetime
        self.clock_lbl.config(
            text=datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
        )
        self.root.after(1000, self._tick_clock)

    # ── Cleanup ───────────────────────────────────────────────
    def on_close(self):
        self._running = False
        if self.bot_proc and self.bot_proc.poll() is None:
            try: self.bot_proc.terminate()
            except Exception: pass
        # ลบ lock file
        try: (BASE_DIR / ".gui.lock").unlink(missing_ok=True)
        except Exception: pass
        self.root.destroy()


# ─── Single Instance Lock ─────────────────────────────────────
def _ensure_single_instance():
    """ป้องกันเปิด 2 window พร้อมกัน — ใช้ lock file + PID"""
    lock_file = BASE_DIR / ".gui.lock"
    my_pid = os.getpid()

    # ถ้ามี lock file อยู่ — เช็คว่า process นั้นยังรันอยู่ไหม
    if lock_file.exists():
        try:
            old_pid = int(lock_file.read_text().strip())
            # เช็คว่า PID นั้นยังมีชีวิตอยู่ไหม
            import ctypes
            handle = ctypes.windll.kernel32.OpenProcess(0x0400, False, old_pid)
            if handle:
                ctypes.windll.kernel32.CloseHandle(handle)
                # process ยังอยู่ — แจ้ง user
                import tkinter.messagebox as mb
                root = tk.Tk(); root.withdraw()
                mb.showwarning("Already Running", "AI Trading Bot กำลังเปิดอยู่แล้ว")
                root.destroy()
                sys.exit(0)
        except Exception:
            pass  # PID อ่านไม่ได้หรือ process ตายแล้ว — เปิดใหม่ได้

    # เขียน PID ของเรา
    lock_file.write_text(str(my_pid))
    return lock_file


# ─── Entry Point ──────────────────────────────────────────────
if __name__ == "__main__":
    _lock = _ensure_single_instance()
    root = tk.Tk()
    app  = BotGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()
