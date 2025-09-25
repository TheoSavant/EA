🎙️ Discord AI Video Q&A Bot

This is a Discord bot that can:
- Fetch and process **YouTube transcripts**.
- Fall back to **OpenAI Whisper** for transcription when transcripts aren’t available.
- Use **FAISS + Sentence Transformers** to chunk, embed, and search transcript text.
- Query **OpenAI GPT models** to answer user questions based only on the video content.

---

## 🚀 Features
- `!ask <YouTube URL> <question>` → Bot will fetch transcript, process it, and return an AI-generated answer.
- Automatically falls back to Whisper if no transcript exists.
- Uses FAISS for fast similarity search.
- Embedding model: `all-MiniLM-L6-v2`.

---

## 🛠️ Requirements

Python 3.9+ recommended.  
Install dependencies via:

⚙️ Setup
Clone this repository:

git clone https://github.com/TheoSavant/Ea.git

cd Ea

Install dependencies:

run the setup.bat
  or 
use 'pip install -r requirements.txt'


Create a .env file or edit config section in the script with your tokens:
or you can just hardcode them in.
  DISCORD_TOKEN=your_discord_bot_token
  OPENAI_API_KEY=your_openai_api_key

Run the bot:

python bot.py

if doesnt work use run.bat 

▶️ Usage
In Discord, type:

!ask <YouTube link> <your question>

Example:
!ask https://www.youtube.com/watch?v=dQw4w9WgXcQ What is the main idea of this video?


The bot will:

Fetch transcript (if available).

Otherwise transcribe audio with Whisper.

Search relevant transcript chunks.

Query GPT with context.

Reply with an answer.

⚠️ Notes
First transcription with Whisper may take a while (depends on video length + hardware).

Ensure you have at least a few GB of free disk space since yt-dlp + Whisper create temp audio files.

If you want GPU acceleration for Whisper, install faiss-gpu and torch with CUDA.


📜 License
MIT License. Feel free to fork, improve, and share.
