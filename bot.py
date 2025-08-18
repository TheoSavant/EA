# Required libraries:
# pip install discord.py youtube-transcript-api openai sentence-transformers faiss-cpu numpy openai-whisper yt-dlp

import discord
from discord.ext import commands
from youtube_transcript_api import YouTubeTranscriptApi
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
import openai
import whisper
import tempfile
import os
from urllib.parse import urlparse, parse_qs
import subprocess

# --- CONFIG ---
DISCORD_TOKEN = ""
OPENAI_API_KEY = ""
openai.api_key = OPENAI_API_KEY

# --- Intents ---
intents = discord.Intents.default()
intents.message_content = True

# --- Initialize ---
print("Starting bot...")
bot = commands.Bot(command_prefix="!", intents=intents)
model = SentenceTransformer('all-MiniLM-L6-v2')

# Load Whisper model once
print("Loading Whisper model...")
whisper_model = whisper.load_model("base")

# --- Ready Event ---
@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user}")

# --- Helper Functions ---
def chunk_text(text, chunk_size=500):
    words = text.split()
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
    print(f"Text split into {len(chunks)} chunks.")
    return chunks

def build_faiss_index(chunks):
    print("Encoding chunks into embeddings...")
    embeddings = [model.encode(chunk) for chunk in chunks]
    index = faiss.IndexFlatL2(embeddings[0].shape[0])
    index.add(np.array(embeddings).astype('float32'))
    print(f"FAISS index built with {len(chunks)} vectors.")
    return index, embeddings

def get_relevant_chunks(index, embeddings, chunks, question, top_k=3):
    print("Encoding query and searching index...")
    query_vec = model.encode(question).astype('float32')
    D, I = index.search(np.array([query_vec]), k=top_k)
    selected = [chunks[i] for i in I[0]]
    print(f"Top {top_k} chunks retrieved.")
    return selected

def ask_openai(question, context):
    print("Sending query to OpenAI...")
    prompt = f"Answer the question based only on the following transcript:\n\n{context}\n\nQuestion: {question}"
    try:
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[
                {"role":"system","content":"You answer questions based on transcript text."},
                {"role":"user","content":prompt}
            ]
        )
        answer = response.choices[0].message.content
        print("Received response from OpenAI.")
        return answer
    except Exception as e:
        print(f"OpenAI request failed: {e}")
        return "Error contacting OpenAI."

def clean_youtube_url(url):
    """Return a sanitized YouTube URL suitable for downloads."""
    parsed = urlparse(url)
    if "youtu.be" in parsed.netloc:
        video_id = parsed.path.lstrip("/")
    else:  # youtube.com
        qs = parse_qs(parsed.query)
        video_id = qs.get("v", [None])[0]
    if not video_id:
        raise ValueError("Could not extract video ID from URL")
    return f"https://www.youtube.com/watch?v={video_id}"

def transcribe_with_whisper(video_url):
    clean_url = clean_youtube_url(video_url)
    print(f"Downloading video for Whisper transcription: {clean_url}")

    with tempfile.TemporaryDirectory() as tmpdir:
        audio_path = os.path.join(tmpdir, "audio.mp3")
        # Use yt-dlp to download audio
        subprocess.run([
            "yt-dlp", "-x", "--audio-format", "mp3",
            "-o", audio_path, clean_url
        ], check=True)
        print(f"Downloaded audio to {audio_path}")

        result = whisper_model.transcribe(audio_path)
        transcript_text = result["text"]
        print(f"Whisper transcription complete: {len(transcript_text)} characters")
        return transcript_text

# --- Discord Bot Command ---
@bot.command()
async def ask(ctx, url: str, *, question: str):
    await ctx.send(f"Processing your question: '{question}' ...")
    print(f"Received question: {question} for URL: {url}")

    transcript_text = None

    # --- Try YouTube transcript first ---
    try:
        video_id = clean_youtube_url(url).split("v=")[1]
        transcripts = YouTubeTranscriptApi.list_transcripts(video_id)
        available_langs = list(transcripts._manually_created_transcripts.keys()) + \
                          list(transcripts._generated_transcripts.keys())
        print(f"Available transcript languages: {available_langs}")
        await ctx.send(f"Available transcript languages: {available_langs}")

        # English manual first
        for lang_code in available_langs:
            if lang_code.lower().startswith("en"):
                try:
                    t = transcripts.find_transcript([lang_code])
                    td = t.fetch()
                    if td:
                        transcript_text = " ".join([x['text'] for x in td])
                        print(f"Using English transcript: {lang_code}")
                        break
                except: continue

        # Fallback to auto-generated
        if not transcript_text:
            for lang_code, t in transcripts._generated_transcripts.items():
                try:
                    td = t.fetch()
                    if td:
                        transcript_text = " ".join([x['text'] for x in td])
                        print(f"Using auto-generated transcript: {lang_code}")
                        break
                except: continue

    except Exception as e:
        print(f"No YouTube transcript: {e}")

    # --- If still no transcript, use Whisper ---
    if not transcript_text:
        await ctx.send("No YouTube transcript available, using Whisper for transcription. This may take a moment...")
        try:
            transcript_text = transcribe_with_whisper(url)
        except Exception as e:
            await ctx.send(f"Whisper transcription failed: {e}")
            return

    # --- Chunk & build index ---
    chunks = chunk_text(transcript_text)
    index, embeddings = build_faiss_index(chunks)

    # --- Get relevant chunks ---
    relevant_chunks = get_relevant_chunks(index, embeddings, chunks, question)
    context = "\n".join(relevant_chunks)

    # --- Ask AI ---
    answer = ask_openai(question, context)
    await ctx.send(f"**Answer:** {answer}")

# --- Run Bot ---
bot.run(DISCORD_TOKEN)
