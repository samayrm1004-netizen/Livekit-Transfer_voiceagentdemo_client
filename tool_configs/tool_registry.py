"""
Tool registry defining the available tools for the Controller model.
Contains both the JSON schema representations and the python execution lambdas.
"""
import os
import random
import logging

logger = logging.getLogger("tool-registry")

# Shared definition of available tools for Gemini Pro
TOOLS_SCHEMA = [
    {
        "name": "log_ticket",
        "description": "Log a detailed ticket for a user issue you cannot solve.",
        "parameters": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": "The type of issue (e.g., 'login_error', 'payment_failed')"
                },
                "description": {
                    "type": "string",
                    "description": "A short summary of the user's problem."
                }
            },
            "required": ["category", "description"]
        }
    },
    {
        "name": "schedule_callback",
        "description": "Immediately schedule a callback from the CEO for highly frustrated users. Do NOT use this for normal transfers.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "transfer_call",
        "description": "Transfer the call to a specific department (sales or tech).",
        "parameters": {
            "type": "object",
            "properties": {
                "department": {
                    "type": "string",
                    "description": "The department to transfer to. MUST be exactly 'sales' or 'tech'."
                }
            },
            "required": ["department"]
        }
    }
]

async def execute_tool(tool_name: str, tool_args: dict) -> str:
    """Execute a tool dynamically based on its name and arguments."""
    logger.info(f"Executing tool: {tool_name} with args: {tool_args}")
    
    if tool_name == "log_ticket":
        category = tool_args.get("category", "general")
        description = tool_args.get("description", "No description provided.")
        ticket_id = random.randint(1000, 9999)
        return f"Ticket created successfully. Ticket ID is {ticket_id}."

    elif tool_name == "schedule_callback":
        return "Callback scheduled successfully. Tell the user goodbye."

    elif tool_name == "transfer_call":
        department = tool_args.get("department", "unknown")
        # In the microservice, we will just return the intent to transfer, 
        # actual SIP logic would be handled by the frontend/gateway communicating with LiveKit.
        return f"Transfer to {department} initiated successfully."

    return f"Error: Tool {tool_name} not recognized."
