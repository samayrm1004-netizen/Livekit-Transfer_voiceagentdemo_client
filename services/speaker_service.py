from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import sys
import os
import logging

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.model_clients import stream_gemini_speaker
import config

router = APIRouter()
logger = logging.getLogger("speaker-service")

class SpeakerRequest(BaseModel):
    query: str
    tool_result: str
    instruction: str

SPEAKER_SYSTEM_PROMPT = f"""
You are Lyria, the outbound and inbound voice agent for Sam.Ai.
{config.SYSTEM_PROMPT}

Your goal is to stream tokens immediately. You MUST obey the Instruction provided to you by your internal controller reasoning model. 
Incorporate any provided Tool Results naturally into your conversation. 
Do not output markdown, as you are a voice model. Output natural spoken text.
"""

@router.post("/speaker/stream")
async def process_speaker(req: SpeakerRequest):
    """
    Streams the response back from the Gemini Flash model based on the instructions.
    """
    logger.info(f"Speaker generating response for: {req.query}")
    
    async def token_generator():
        async for chunk in stream_gemini_speaker(
            system_prompt=SPEAKER_SYSTEM_PROMPT,
            user_query=req.query,
            tool_result=req.tool_result,
            instruction=req.instruction
        ):
            yield chunk

    return StreamingResponse(token_generator(), media_type="text/plain")
