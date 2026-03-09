from fastapi import APIRouter
from pydantic import BaseModel
import sys
import os
import json
import logging
import urllib.request
import urllib.error

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.streaming_utils import SentenceChunker

router = APIRouter()
logger = logging.getLogger("tts-service")

DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
TTS_MODEL = os.getenv("DEEPGRAM_TTS_MODEL", "aura-asteria-en")

class SentenceRequest(BaseModel):
    sentence: str

async def generate_tts_audio(text: str) -> bytes:
    """Send a single sentence to Deepgram TTS and return MP3 audio bytes."""
    url = f"https://api.deepgram.com/v1/speak?model={TTS_MODEL}"
    payload = json.dumps({"text": text}).encode("utf-8")

    req = urllib.request.Request(url, data=payload, method="POST")
    req.add_header("Authorization", f"Token {DEEPGRAM_API_KEY}")
    req.add_header("Content-Type", "application/json")

    try:
        # In a high-scale production system, this would be aiohttp
        # Using urllib here for simplicity mirroring the test_server design
        with urllib.request.urlopen(req) as resp:
            audio_bytes = resp.read()
            logger.info(f"[TTS] Generated {len(audio_bytes)} bytes for: '{text[:20]}...'")
            return audio_bytes
    except Exception as e:
        logger.error(f"[TTS] Exception: {e}")
        return b""

@router.post("/tts/generate_sentence")
async def generate_sentence_audio(req: SentenceRequest):
    """
    Receives a batched sentence string, makes the TTS call,
    and returns the binary audio directly.
    """
    if not req.sentence or not req.sentence.strip():
        return {"error": "Empty sentence"}
        
    audio = await generate_tts_audio(req.sentence)
    if not audio:
        return {"error": "TTS failed"}
        
    import base64
    return {"audio_b64": base64.b64encode(audio).decode("utf-8")}
