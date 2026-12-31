@echo off
echo Starting Giveaway Bot...
python -m pip install -r requirements.txt
if not exist .env (
    copy .env.example .env
    echo.
    echo ========================================
    echo IMPORTANT: Edit .env file with your BOT_TOKEN!
    echo ========================================
    echo.
    pause
)
python bot.py
pause