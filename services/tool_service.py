from fastapi import APIRouter
from pydantic import BaseModel
import sys
import os
import logging

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tool_configs.tool_registry import execute_tool

router = APIRouter()
logger = logging.getLogger("tool-service")

class ToolRequest(BaseModel):
    tool_name: str
    tool_args: dict

@router.post("/tool/execute")
async def process_tool(req: ToolRequest):
    """
    Executes a given tool with provided arguments and returns the result string.
    """
    logger.info(f"Tool service executing: {req.tool_name}")
    
    if not req.tool_name or req.tool_name.lower() == "none":
        return {"result": "No tool executed."}
        
    try:
        result_text = await execute_tool(req.tool_name, req.tool_args)
        logger.info(f"Tool output: {result_text}")
        return {"result": result_text}
    except Exception as e:
        logger.error(f"Tool execution failed: {e}")
        return {"result": f"Execution failed: {e}"}
