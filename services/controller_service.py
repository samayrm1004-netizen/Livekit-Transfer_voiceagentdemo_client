from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import sys
import os
import json
import logging

# Add root to pythonpath
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.model_clients import call_gemini_controller
from tool_configs.tool_registry import TOOLS_SCHEMA
import config

router = APIRouter()
logger = logging.getLogger("controller-service")

class ControllerRequest(BaseModel):
    query: str

CONTROLLER_SYSTEM_PROMPT = f"""
You are the internal Reasoning Controller for an AI Voice Agent named Lyria.
You NEVER speak directly to the user. You orchestrate tools and provide instructions to the Speaker model.

AVAILABLE TOOLS:
{json.dumps(TOOLS_SCHEMA, indent=2)}

Use this scratchpad format for your internal reasoning (this is hidden from the user):
Thought: <your thought process>
Action: <tool_name or 'none' if no tool needed>
Action Input: <JSON representation of tool arguments, e.g. {{"department": "sales"}}>

Once your reasoning is complete, youMUST output a strict raw JSON object (not inside markdown blocks) that follows your scratchpad.
The JSON must have the following format:
{{
  "tool": "<tool_name or 'none'>",
  "input": <tool arguments dictionary or {{}}>,
  "instruction": "<exact instructions on what the Speaker model should say based on the system persona>"
}}

Original Persona Context:
{config.SYSTEM_PROMPT}

If the user is saying hello, output tool: 'none' and instruction: 'Greet the user enthusiastically as Lyria, ask their name'.
If the user wants tech support, output tool: 'transfer_call', input: {{"department": "tech"}}, instruction: 'Tell the user you are transferring them to Tech.'
"""

@router.post("/controller")
async def process_controller(req: ControllerRequest):
    """
    Calls the Gemini Pro controller. Returns JSON indicating tool and instruction.
    """
    logger.info(f"Controller processing: {req.query}")
    
    try:
        result = await call_gemini_controller(CONTROLLER_SYSTEM_PROMPT, req.query)
        logger.info(f"Controller Decision: {result}")
        return result
    except Exception as e:
        logger.error(f"Controller error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
