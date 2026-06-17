@echo off
echo ===== Installing dependencies =====
python -m pip install feedparser anthropic pandas numpy python-dotenv python-binance flask flask-cors

echo.
echo ===== Starting bot =====
cd /d "C:\Users\User\OneDrive\Documents\Claude\Projects\Quant Co-work"
python bot.py
pause
