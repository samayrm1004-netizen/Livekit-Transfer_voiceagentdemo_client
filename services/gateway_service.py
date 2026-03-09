from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import sys
import os
import logging
import base64
import asyncio

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.orchestrator import orchestrate_voice_response
from services.tts_stream_service import generate_tts_audio

app = FastAPI(title="Sam.Ai Microservice Gateway")
logger = logging.getLogger("gateway")

class VoiceRequest(BaseModel):
    query: str

@app.post("/voice-agent")
async def voice_agent(req: VoiceRequest):
    """
    Main entry point for incoming requests. 
    Triggers orchestration, chunks text to sentences, and returns a stream of audio blobs via SSE.
    """
    if not req.query:
        raise HTTPException(status_code=400, detail="Missing query")

    logger.info(f"[Gateway] Request received: {req.query}")

    async def generate_audio_stream():
        """Generator that yields base64 encoded audio blobs sentence by sentence."""
        async for text_sentence in orchestrate_voice_response(req.query):
            if text_sentence:
                # Fire the TTS chunk request
                audio_bytes = await generate_tts_audio(text_sentence)
                if audio_bytes:
                    chunk_b64 = base64.b64encode(audio_bytes).decode("utf-8")
                    
                    # Yield as Server-Sent Event (SSE)
                    yield f"data: {chunk_b64}\n\n"

    return StreamingResponse(generate_audio_stream(), media_type="text/event-stream")
