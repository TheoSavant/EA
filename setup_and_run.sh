#!/bin/bash
# Setup and run your Discord AI Bot on Linux (Kali)

# Exit on error
set -e

# Step 1: Make sure we're in the project directory
cd "$(dirname "$0")"

# Step 2: Create virtual environment if not exists
if [ ! -d "venv" ]; then
    echo "[*] Creating virtual environment..."
    python3 -m venv venv
fi

# Step 3: Activate virtual environment
echo "[*] Activating venv..."
source venv/bin/activate

# Step 4: Upgrade pip
echo "[*] Upgrading pip..."
pip install --upgrade pip

# Step 5: Install dependencies
echo "[*] Installing dependencies..."
pip install discord.py youtube-transcript-api openai sentence-transformers faiss-cpu numpy

# Step 6: Run the bot
echo "[*] Starting bot..."
python bot.py
