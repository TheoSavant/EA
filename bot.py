import os
import re
import json
import asyncio
import logging
import concurrent.futures
import tempfile
import subprocess
import random
from itertools import cycle
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timedelta
from pathlib import Path
import discord
from discord.ext import commands
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi
from pydub import AudioSegment
from sentence_transformers import SentenceTransformer
import openai
import whisper
import faiss
from supabase import create_client
from tenacity import retry, stop_after_attempt, wait_exponential
import numpy as np
import torch

# ---------------- CONFIG ----------------
DISCORD_TOKEN = "INSERT TOKEN"
OPENAI_API_KEYS = [
    "API KEY",
    "API KEY 2?",
    # Add more keys here
]
SUPABASE_URL = "URL"
SUPABASE_KEY = "KEY"
FFMPEG_PATH = os.getenv("FFMPEG_PATH", "ffmpeg")

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
executor = concurrent.futures.ThreadPoolExecutor(max_workers=4)
key_cycle = cycle([k for k in OPENAI_API_KEYS if k])

CACHE_TTL_DAYS = 7  # Supabase cache expiry
AudioSegment.converter = FFMPEG_PATH
embedding_model = SentenceTransformer("all-MiniLM-L6-v2", device=DEVICE)
whisper_models = {}

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logging.info(f"Using device: {DEVICE}")

# ---------------- Discord ----------------
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ---------------- Helpers ----------------
def get_whisper_model_for_length(seconds: float):
    if seconds < 600: size = "tiny"
    elif seconds < 1800: size = "small"
    else: size = "medium"
    if size not in whisper_models:
        logging.info(f"Loading Whisper model '{size}' for {seconds:.2f}s audio")
        whisper_models[size] = whisper.load_model(size, device=DEVICE)
    return whisper_models[size]

def chunk_text(text, size=None):
    words = text.split()
    if size is None:  # dynamic sizing
        size = max(200, min(800, len(words)//max(1,len(words)//500)))
    return [" ".join(words[i:i+size]) for i in range(0, len(words), size)]

def clean_youtube_url(url):
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    video_id, start_time = None, 0
    if "youtu.be" in parsed.netloc:
        video_id = parsed.path.lstrip("/")
    elif "youtube.com" in parsed.netloc:
        if parsed.path == "/watch":
            video_id = query.get("v", [None])[0]
        elif parsed.path.startswith(("/embed/", "/shorts/")):
            parts = parsed.path.split("/")
            if len(parts) > 2: 
                video_id = parts[2]
    if not video_id:
        raise ValueError(f"Cannot parse video ID from URL: {url}")
    if "t" in query:
        m = re.match(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", query["t"][0])
        if m: 
            start_time = int(m.group(1) or 0)*3600 + int(m.group(2) or 0)*60 + int(m.group(3) or 0)
    elif "start" in query: 
        start_time = int(query["start"][0])
    return f"https://www.youtube.com/watch?v={video_id}", start_time

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=2, max=20))
def get_video_metadata(url):
    ydl_opts = {"skip_download": True, "quiet": True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
    return {k: info.get(k) for k in ["title","description","tags","uploader","upload_date","thumbnail","id","url","duration","like_count","view_count"]}

def build_metadata_text(meta):
    return "\n".join([f"{k.capitalize()}: {v}" for k, v in meta.items() if v is not None])

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=2, max=20))
def fetch_transcript(video_id):
    return YouTubeTranscriptApi.get_transcript(video_id, languages=["en"])

# ---------------- yt-dlp ----------------
async def ensure_yt_dlp_updated():
    def _update():
        try:
            logging.info("Updating yt-dlp...")
            subprocess.run([os.sys.executable, "-m", "pip", "install", "-U", "yt-dlp"], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            return True
        except Exception as e:
            logging.warning(f"yt-dlp upgrade failed: {e}")
            return False
    return await asyncio.to_thread(_update)

async def periodic_yt_dlp_update(interval_hours=24):
    while True:
        await ensure_yt_dlp_updated()
        await asyncio.sleep(interval_hours*3600)

# ---------------- Audio ----------------
async def download_audio(url, out_path, max_attempts=3):
    base_format = "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best"
    strategies = [
        ["yt-dlp", "-f", base_format, "-x", "--audio-format", "mp3", "--no-playlist", "-o", out_path, url],
        ["yt-dlp", "--user-agent",
         "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
         "-f", base_format, "-x", "--audio-format", "mp3", "--no-playlist", "-o", out_path, url]
    ]
    last_error = None
    for attempt in range(1, max_attempts+1):
        for strat_idx, cmd in enumerate(strategies, start=1):
            logging.info(f"yt-dlp attempt {attempt} strat {strat_idx}")
            try:
                proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                stdout, stderr = await proc.communicate()
                if proc.returncode == 0:
                    return out_path.replace("%(ext)s", "mp3")
                last_error = stderr.decode(errors="ignore")
            except Exception as e:
                last_error = str(e)
        await asyncio.sleep(min(30, 2**attempt) * random.uniform(0.5, 1.5))
    raise RuntimeError(f"yt-dlp failed: {last_error}")

# ---------------- Transcribe & Index ----------------
async def transcribe_and_index(file_path, preface=None, ctx=None):
    audio = AudioSegment.from_file(file_path)
    total_sec = len(audio)/1000
    model = get_whisper_model_for_length(total_sec)

    # Dynamic chunk sizing
    chunk_ms = max(60000, min(180000, int(len(audio)/5)))  # divide audio into ~5 chunks max

    chunks, index = [], None
    if preface:
        vec = embedding_model.encode([preface], convert_to_numpy=True).astype("float32")
        index = faiss.IndexFlatL2(vec.shape[1]); index.add(vec); chunks.append(preface)

    tmp_files = []
    base = Path(file_path).stem
    for i in range(0, len(audio), chunk_ms):
        chunk = audio[i:i+chunk_ms]
        tmp_file = f"{base}_chunk{i}.mp3"
        chunk.export(tmp_file, "mp3")
        tmp_files.append(tmp_file)

    async def transcribe_chunk(path): 
        return model.transcribe(path)["text"]

    # Parallel batch processing
    batch_size = min(5, len(tmp_files))
    for i in range(0, len(tmp_files), batch_size):
        batch = tmp_files[i:i+batch_size]
        results = await asyncio.gather(*(transcribe_chunk(f) for f in batch))
        for text in results:
            chunks.append(text)
            vec = embedding_model.encode([text], convert_to_numpy=True).astype("float32")
            if index is None or index.d != vec.shape[1]:
                index = faiss.IndexFlatL2(vec.shape[1])
            index.add(vec)
        if ctx: 
            await ctx.send(f"🎙 Progress: {min(i+batch_size,len(tmp_files))}/{len(tmp_files)} chunks")

    for f in tmp_files:
        try: os.remove(f)
        except: pass

    return index, chunks

# ---------------- FAISS & OpenAI ----------------
def get_relevant(chunks, index, question, top_k=5):
    if not chunks or index is None: 
        return []
    vec = embedding_model.encode(question, convert_to_numpy=True).astype("float32")
    k = min(top_k, len(chunks))
    try:
        D, I = index.search(np.array([vec]), k=k)
    except Exception as e:
        logging.warning(f"FAISS search failed: {e}")
        return []
    ids = []
    for idx in I[0]:
        if isinstance(idx, (int, np.integer)) and idx != -1 and 0 <= int(idx) < len(chunks):
            ids.append(int(idx))
    return [chunks[i] for i in ids]

async def gpt_answer(prompt, context):
    tried, last_exc = set(), None
    for _ in range(max(1, len(OPENAI_API_KEYS))):
        key = next(key_cycle)
        if key in tried: continue
        tried.add(key)
        openai.api_key = key
        try:
            resp = await openai.ChatCompletion.acreate(
                model="gpt-4o-mini",
                messages=[{"role":"system","content":"Answer using ONLY context."},
                          {"role":"user","content":f"Context:\n{context}\n\nQuestion:\n{prompt}"}],
                max_tokens=600)
            return resp.choices[0].message["content"]
        except Exception as e: 
            last_exc = e
    raise RuntimeError(f"All OpenAI keys failed: {last_exc}")

async def send_long(ctx, text):
    for i in range(0, len(text), 2000):
        await ctx.send(text[i:i+2000])
        await asyncio.sleep(0.2)

# ---------------- Supabase Cache ----------------
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

async def save_cache(video_id, chunks, index, metadata):
    try:
        supabase.table("video_metadata").upsert({
            "video_id": video_id,
            "metadata": metadata,
            "created_at": datetime.utcnow().isoformat()
        }).execute()
        records = []
        for i, chunk in enumerate(chunks):
            vec = None
            try:
                if index is not None and hasattr(index, "ntotal") and i < index.ntotal:
                    vec = index.reconstruct(i).tolist()
            except Exception as e:
                logging.warning(f"FAISS reconstruct failed for chunk {i}: {e}")
            records.append({
                "video_id": video_id,
                "chunk_id": i,
                "text": chunk,
                "vector": vec,
                "created_at": datetime.utcnow().isoformat()
            })
        supabase.table("video_chunks").upsert(records).execute()
    except Exception as e:
        logging.warning(f"Supabase save_cache error: {e}")

async def load_cache(video_id):
    try:
        meta_resp = supabase.table("video_metadata").select("*").eq("video_id", video_id).execute()
        if not meta_resp.data: return None
        metadata = meta_resp.data[0]["metadata"]
        chunk_resp = supabase.table("video_chunks").select("*").eq("video_id", video_id).order("chunk_id").execute()
        chunks, index = [], None
        if chunk_resp.data:
            dim = len(chunk_resp.data[0]["vector"]) if chunk_resp.data[0]["vector"] else 384
            index = faiss.IndexFlatL2(dim)
            for c in chunk_resp.data:
                chunks.append(c["text"])
                if c["vector"]: 
                    index.add(np.array([c["vector"]], dtype="float32"))
        return {"chunks":chunks,"index":index,"metadata":metadata}
    except Exception as e:
        logging.warning(f"Supabase load_cache error: {e}")
        return None

async def prune_cache():
    expiry = datetime.utcnow() - timedelta(days=CACHE_TTL_DAYS)
    try:
        supabase.table("video_chunks").delete().lt("created_at", expiry.isoformat()).execute()
        supabase.table("video_metadata").delete().lt("created_at", expiry.isoformat()).execute()
    except Exception as e:
        logging.warning(f"Supabase prune_cache error: {e}")

async def periodic_prune():
    while True:
        await prune_cache()
        await asyncio.sleep(3600)

# ---------------- Bot Events ----------------
@bot.event
async def on_ready():
    logging.info(f"Logged in as {bot.user}")
    bot.loop.create_task(periodic_prune())
    bot.loop.create_task(periodic_yt_dlp_update())

# ---------------- Ask Command ----------------
@bot.command()
async def ask(ctx, url: str, *, question: str):
    async def task():
        await ctx.send(f"🔎 Processing question: {question}")
        try:
            canonical_url, start_sec = clean_youtube_url(url)

            # robustly extract video id
            parsed = urlparse(canonical_url)
            query = parse_qs(parsed.query)
            video_id = query.get("v", [None])[0]
            if not video_id:
                path_parts = [p for p in parsed.path.split("/") if p]
                if path_parts: 
                    video_id = path_parts[-1]
            if not video_id:
                raise ValueError(f"Could not extract video id from URL: {canonical_url}")

            loaded = await load_cache(video_id)
            if loaded:
                chunks, index, meta = loaded["chunks"], loaded["index"], loaded["metadata"]
            else:
                try: meta = get_video_metadata(canonical_url)
                except: meta = {"id": video_id,"url":canonical_url}
                meta_text = build_metadata_text(meta)
                try:
                    transcript_text = " ".join([x["text"] for x in fetch_transcript(video_id)])
                except: 
                    transcript_text = None

                if transcript_text:
                    full_text = meta_text + "\n\nTranscript:\n" + transcript_text
                    chunks = chunk_text(full_text)
                    vecs = embedding_model.encode(chunks, convert_to_numpy=True).astype("float32")
                    index = faiss.IndexFlatL2(vecs.shape[1]); index.add(vecs)
                else:
                    await ctx.send("🎙 Using Whisper for transcription...")
                    with tempfile.TemporaryDirectory() as tmpdir:
                        pattern = os.path.join(tmpdir, "audio.%(ext)s")
                        audio_file = await download_audio(canonical_url, pattern)
                        index, chunks = await transcribe_and_index(audio_file, preface=meta_text, ctx=ctx)

                await save_cache(video_id, chunks, index, meta)

            relevant = get_relevant(chunks, index, question)
            if not relevant:
                await ctx.send("⚠️ Could not find relevant info. Try again later or ask differently.")
                return

            context_text = "\n\n---\n\n".join(relevant)
            answer = await gpt_answer(question, context_text)
            await send_long(ctx, f"✅ **Answer:** {answer}")

        except Exception as e:
            logging.error(f"Ask command failed: {e}", exc_info=True)
            await ctx.send(f"⚠️ Failed: {e}")

    asyncio.create_task(task())

# ---------------- Run Bot ----------------
if __name__ == "__main__":
    try: asyncio.get_event_loop().run_until_complete(ensure_yt_dlp_updated())
    except Exception as e: logging.warning(f"Startup yt-dlp update failed: {e}")
    bot.run(DISCORD_TOKEN)
