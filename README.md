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

```bash
pip install -r requirements.txt
Dependencies (requirements.txt):

ini
Copy
Edit
discord.py==2.6.1
youtube-transcript-api==1.2.2
openai==1.29.0
sentence-transformers==2.2.2
faiss-cpu==1.7.4
numpy==1.25.2
openai-whisper==20230314
yt-dlp==2023.8.8
You’ll also need ffmpeg installed on your system for Whisper + yt-dlp.

⚙️ Setup
Clone this repository:

bash
Copy
Edit
git clone https://github.com/your-username/discord-ai-video-bot.git
cd discord-ai-video-bot
Install dependencies:

bash
Copy
Edit
pip install -r requirements.txt
Create a .env file or edit config section in the script with your tokens:

ini
Copy
Edit
DISCORD_TOKEN=your_discord_bot_token
OPENAI_API_KEY=your_openai_api_key
Run the bot:

bash
Copy
Edit
python bot.py
▶️ Usage
In Discord, type:

text
Copy
Edit
!ask <YouTube link> <your question>
Example:

text
Copy
Edit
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

🧠 Tech Stack
discord.py

YouTube Transcript API

SentenceTransformers

FAISS

OpenAI Whisper

yt-dlp

📜 License
MIT License. Feel free to fork, improve, and share.

pgsql
Copy
Edit
