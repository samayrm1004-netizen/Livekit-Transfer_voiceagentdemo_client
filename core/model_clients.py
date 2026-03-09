"""
Core HTTP clients for Gemini APIs, ensuring ultra-low latency async operations
instead of relying on heavy orchestrated SDKs.
"""

import os
import ujson as json
import aiohttp
import asyncio
import logging

logger = logging.getLogger("model-clients")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
CONTROLLER_MODEL = "models/gemini-2.0-pro-exp-02-05" # Closest to 3.1 Pro currently via API
SPEAKER_MODEL = "models/gemini-2.5-flash"

async def call_gemini_controller(system_prompt: str, user_query: str) -> dict:
    """
    Calls the Gemini Pro controller model asynchronously.
    Returns parsed JSON.
    """
    url = f"https://generativelanguage.googleapis.com/v1beta/{CONTROLLER_MODEL}:generateContent?key={GEMINI_API_KEY}"
    
    headers = {
        "Content-Type": "application/json"
    }
    
    payload = {
        "system_instruction": {
            "parts": [{"text": system_prompt}]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_query}]
            }
        ],
        "generationConfig": {
            "temperature": 0.2, # Low temp for structured reasoning
            "responseMimeType": "application/json"
        }
    }
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, headers=headers, json=payload) as response:
                if response.status != 200:
                    text = await response.text()
                    logger.error(f"Controller API Error: {response.status} - {text}")
                    return {"tool": "error", "instruction": "Respond apologizing for the error."}
                
                data = await response.json()
                text_result = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "{}")
                return json.loads(text_result)
        except Exception as e:
            logger.error(f"Controller Request Failed: {e}")
            return {"tool": "error", "instruction": "Respond apologizing for the error."}


async def stream_gemini_speaker(system_prompt: str, user_query: str, tool_result: str, instruction: str):
    """
    Streams tokens asynchronously from Gemini Flash.
    Yields chunks of text as they arrive.
    """
    url = f"https://generativelanguage.googleapis.com/v1beta/{SPEAKER_MODEL}:streamGenerateContent?alt=sse&key={GEMINI_API_KEY}"
    
    full_prompt = f"User Question:\n{user_query}\n\nTool Result:\n{tool_result}\n\nInstruction:\n{instruction}"

    payload = {
        "system_instruction": {
            "parts": [{"text": system_prompt}]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": full_prompt}]
            }
        ],
         "generationConfig": {
            "temperature": 0.7, # Higher temp for natural conversation
        }
    }
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, headers={"Content-Type": "application/json"}, json=payload) as response:
                if response.status != 200:
                    logger.error(f"Speaker API Error: {response.status}")
                    yield "I'm having a little trouble right now, sorry."
                    return
                
                # Streaming SSE parser
                async for line in response.content:
                    line = line.decode('utf-8').strip()
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            # Gemini SSE chunks are JSON parsing
                            chunk = json.loads(data_str)
                            text_part = chunk.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                            if text_part:
                                yield text_part
                        except json.JSONDecodeError:
                            pass
        except asyncio.CancelledError:
            logger.info("Speaker generation cancelled.")
        except Exception as e:
             logger.error(f"Speaker stream exception: {e}")
