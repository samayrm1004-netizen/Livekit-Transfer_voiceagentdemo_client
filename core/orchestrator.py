import os
import sys
import logging
import asyncio

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.model_clients import call_gemini_controller, stream_gemini_speaker
from tool_configs.tool_registry import execute_tool
from core.streaming_utils import SentenceChunker
from services.controller_service import CONTROLLER_SYSTEM_PROMPT
from services.speaker_service import SPEAKER_SYSTEM_PROMPT

logger = logging.getLogger("orchestrator")

async def orchestrate_voice_response(user_query: str):
    """
    Main orchestration loop mapping queries to the dual-model pipeline.
    Yields chunks of generated TTS text sentences one by one as they stream out of the Speaker model.
    """
    
    # 1. Controller Reasoning Phase
    logger.info("PHASE 1: Controller Reasoning")
    plan = await call_gemini_controller(CONTROLLER_SYSTEM_PROMPT, user_query)
    
    tool_name = plan.get("tool", "none")
    tool_args = plan.get("input", {})
    speaker_instruction = plan.get("instruction", "Respond naturally.")
    
    # 2. Tool Execution Phase
    tool_result = ""
    if tool_name and tool_name.lower() != "none" and tool_name != "error":
        logger.info(f"PHASE 2: Tool Execution -> {tool_name}")
        tool_result = await execute_tool(tool_name, tool_args)
    else:
        logger.info("PHASE 2: Skipping Tool Execution (Not requested)")
        
    # 3. Speaker Streaming & TTS Sentenizing
    logger.info("PHASE 3: Speaker Generation & Token Streaming")
    chunker = SentenceChunker()
    
    async for raw_token in stream_gemini_speaker(
        system_prompt=SPEAKER_SYSTEM_PROMPT,
        user_query=user_query,
        tool_result=tool_result,
        instruction=speaker_instruction
    ):
        sentence = chunker.process_token(raw_token)
        if sentence:
            logger.info(f"[Speaker Yielding Sentence Batch] -> {sentence}")
            yield sentence
            
    # Yield any remaining tokens stuck in the buffer at the end of the stream
    final_sentence = chunker.flush()
    if final_sentence:
        logger.info(f"[Speaker Yielding Final Batch] -> {final_sentence}")
        yield final_sentence
