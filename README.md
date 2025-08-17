A Discord bot that answers questions from YouTube video transcripts using OpenAI GPT. The bot fetches transcripts, performs semantic search using embeddings, and provides accurate answers in real-time.

Features

Fetch YouTube video transcripts automatically.

Break transcripts into chunks for efficient processing.

Semantic search with FAISS embeddings to find relevant content.

Answers user questions using OpenAI GPT.

Modular Python code with easy-to-add commands.

Optional keep-alive server for 24/7 uptime (Replit + UptimeRobot).

Technologies Used

Python 3.10+

discord.py — Discord bot framework

youtube-transcript-api — Fetch video transcripts

OpenAI GPT API — Natural language processing

Sentence Transformers — Text embeddings

FAISS — Vector similarity search

Flask (optional) — Keep-alive server for cloud deployment

Setup (Windows)

Clone the repository or download the project folder.

Open Command Prompt in the project folder.

Create a virtual environment:

python -m venv venv


Activate the virtual environment:

venv\Scripts\activate


Upgrade pip and install dependencies:

python -m pip install --upgrade pip
pip install discord.py youtube-transcript-api openai sentence-transformers faiss-cpu numpy


Set your API keys (replace with your actual tokens):

set DISCORD_TOKEN=your_discord_bot_token
set OPENAI_API_KEY=your_openai_api_key


Run the bot:

python bot.py

Usage

In your Discord server, type the command:

!ask [YouTube URL] [Your Question]


Example:

!ask https://www.youtube.com/watch?v=dQw4w9WgXcQ What is this video about?


The bot will fetch the transcript, find relevant chunks, ask GPT, and respond in chat.

Optional: 24/7 Uptime (Free)

Deploy on Replit.

Add a small Flask web server (keep_alive.py) to bot.py.

Ping the Replit URL using UptimeRobot every 5 minutes.

This keeps your bot online continuously without keeping your PC running.

Future Enhancements

Add commands like !summary, !keywords, or !multi-video-search.

Cache transcripts to reduce API calls.

Deploy on free cloud platforms (Railway, Render) for permanent uptime.

Add error handling for missing transcripts or invalid URLs.
