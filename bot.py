# Required libraries:
# pip install discord.py youtube-transcript-api openai sentence-transformers faiss-cpu numpy

import discord
from discord.ext import commands
from youtube_transcript_api import YouTubeTranscriptApi
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
import openai

# --- CONFIG ---
DISCORD_TOKEN = "TOKEN"
OPENAI_API_KEY = "API"
openai.api_key = OPENAI_API_KEY

# --- Initialize ---
bot = commands.Bot(command_prefix="!")
model = SentenceTransformer('all-MiniLM-L6-v2')

# --- Helper functions ---
def chunk_text(text, chunk_size=500):
    words = text.split()
    chunks = []
    for i in range(0, len(words), chunk_size):
        chunks.append(" ".join(words[i:i+chunk_size]))
    return chunks

def build_faiss_index(chunks):
    embeddings = [model.encode(chunk) for chunk in chunks]
    index = faiss.IndexFlatL2(embeddings[0].shape[0])
    index.add(np.array(embeddings).astype('float32'))
    return index, embeddings

def get_relevant_chunks(index, embeddings, chunks, question, top_k=3):
    query_vec = model.encode(question).astype('float32')
    D, I = index.search(np.array([query_vec]), k=top_k)
    return [chunks[i] for i in I[0]]

def ask_openai(question, context):
    prompt = f"Answer the question based only on the following transcript:\n\n{context}\n\nQuestion: {question}"
    response = openai.ChatCompletion.create(
        model="gpt-4o-mini",
        messages=[
            {"role":"system","content":"You answer questions based on transcript text."},
            {"role":"user","content":prompt}
        ]
    )
    return response.choices[0].message.content
 
# --- Discord Bot Command ---
@bot.command()
async def ask(ctx, url: str, *, question: str):
    await ctx.send(f"Processing your question: '{question}' ...")
    
    # Extract video ID
    if "watch?v=" in url:
        video_id = url.split("watch?v=")[1]
    elif "youtu.be/" in url:
        video_id = url.split("youtu.be/")[1]
    else:
        await ctx.send("Invalid YouTube URL")
        return
    
    # Get transcript
    try:
        transcript_data = YouTubeTranscriptApi.get_transcript(video_id)
        transcript_text = " ".join([t['text'] for t in transcript_data])
    except Exception as e:
        await ctx.send(f"Error fetching transcript: {e}")
        return
    
    # Chunk & build index
    chunks = chunk_text(transcript_text)
    index, embeddings = build_faiss_index(chunks)
    
    # Get relevant chunks
    relevant_chunks = get_relevant_chunks(index, embeddings, chunks, question)
    context = "\n".join(relevant_chunks)
    
    # Ask AI
    answer = ask_openai(question, context)
    
    await ctx.send(f"**Answer:** {answer}")

# --- Run Bot ---
bot.run(DISCORD_TOKEN)
