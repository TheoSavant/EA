@echo off
REM --- Change to your project directory ---
cd /d C:\Users\User\Downloads\EA

color 6 

REM --- Activate your virtual environment ---
call venv\Scripts\activate.bat

REM --- Run the bot ---
python bot.py

REM --- Keep window open ---
pause

