@echo off
REM Setup and run your Discord AI Bot on Windows

Move to the script's directory 
cd /d "%~dp0"

Create virtual environment if it doesn't exist
if not exist venv (
    echo [*] Creating virtual environment...
    python -m venv venv
)

Activate virtual environment
echo [*] Activating virtual environment...
call venv\Scripts\activate

 Upgrade pip, setuptools, wheel
echo [*] Upgrading pip, setuptools, and wheel...
pip install --upgrade pip setuptools wheel

 Install requirements.txt
if exist requirements.txt (
    echo [*] Installing dependencies from requirements.txt...
    pip install -r requirements.txt
) else (
    echo [!] No requirements.txt found! Skipping dependency installation.
)

 Run the bot
echo [*] Starting bot...
python bot.py
