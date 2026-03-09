# Scratchpad & Controller Service Architecture

This document describes the critical reasoning piece of the ultra-low latency architecture: The Controller Service and its internal "Scratchpad".

## The Core Problem
In a generic voice agent, you typically rely on a single, powerful LLM to process tools, reason about user queries, and format conversational text simultaneously. This introduces high latency, often up to 2-3 seconds, because the primary LLM cannot begin streaming conversational text to Text-to-Speech (TTS) until all its reasoning paths, API tool lookups, and context formatting are entirely finished.

## The Dual-Model Solution (The Controller & Speaker)
To create ultra-low latency, the system has been decoupled into **two independent LLMs**.

### 1. The Controller Service (Gemini Pro) -> `controller_service.py`
The Controller is the "brain." It does not care about speaking like a human, pacing, or conversational syntax. It cares exclusively about logic.
When the user speaks:
1. The **Controller** receives the query instantly.
2. It uses a **"Scratchpad"** (invisible logic processing) to decide whether to call a tool or to just respond naturally.
3. The Controller outputs a raw JSON block containing *only* two things: "what tool to run" and "what instruction to give the Speaker."

### 2. The Speaker Service (Gemini Flash) -> `speaker_service.py`
The Speaker is the "mouth." It does not think about complex logic. It only cares about conversational fluidity.
1. The Speaker receives the output instruction from the Controller (and any Tool Results). 
2. Because no logic is required, it immediately begins **streaming** English text down to the TTS engine.

---

## How the Scratchpad Works
Within `controller_service.py`, the system prompt trains Gemini Pro to reason using a specific format *before* it generates its JSON.

**The prompt logic looks like this:**
> Use this scratchpad format for your internal reasoning (this is hidden from the user):
> Thought: <your thought process>
> Action: <tool_name or 'none'>
> Action Input: <JSON representation of tool arguments>

Because the Controller is asked to output JSON at the very end of its generation, anything it places in the "Thought" process is essentially discarded by the downstream API clients. The Speaker never sees it, and the User never hears it. 

### Example Flow

**User states**: "Could you transfer me to the tech team?"

**Controller Model (Hidden Execution)**:
```text
Thought: The user is explicitly asking to be transferred to the tech team. I have a tool called 'transfer_call' that handles this. I need to set the department argument to 'tech'.
Action: transfer_call
Action Input: {"department": "tech"}

{
  "tool": "transfer_call",
  "input": {"department": "tech"},
  "instruction": "Acknowledge the user and tell them you are transferring them to the Technical Support Team now."
}
```

The system throws away the text and only parses the JSON block at the bottom. The `tool_service.py` executes the transfer tool, grabbing the result string.

**Speaker Model (Streaming Execution)**:
The Speaker receives this prompt instantly:
```text
User Question: Could you transfer me to the tech team?
Tool Result: Transfer to tech initiated successfully.
Instruction: Acknowledge the user and tell them you are transferring them to the Technical Support Team now.
```
The Speaker begins streaming text to the TTS engine within milliseconds: *"Absolutely, let me get a technical support specialist on the line for you right away..."*

### The Result
Because Gemini Pro does not need to generate the lengthy paragraph of "Absolutely, let me get a technical support specialist...", the time to first byte (TTFB) is drastically reduced. The Speaker model handles the heavy lifting of language generation instantly.
