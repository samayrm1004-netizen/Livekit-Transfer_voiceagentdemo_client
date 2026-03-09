"""
Phase 3: Standalone Browser Test Harness for the Samay AI Agent.

Mirrors agent.py + config.py exactly:
  - Groq Llama 3.3 LLM (via OpenAI-compatible SDK)
  - Deepgram nova-3 STT (server-side, via REST API)
  - Deepgram TTS (server-side, via REST API)
  - All tools: transfer_call, log_ticket, schedule_callback

No LiveKit, no SIP, no telephony credits needed.

Run:  venv\\Scripts\\python.exe test_server.py
Open: http://localhost:8090
"""

import os
import io
import json
import random
import logging
import urllib.request
import urllib.error
from http.server import HTTPServer, SimpleHTTPRequestHandler
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(".env")

import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test-harness")

# --- Groq Client (OpenAI-compatible SDK pointed at Groq) ---
client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key=os.getenv("GROQ_API_KEY"),
)

MODEL = os.getenv("GROQ_MODEL", config.GROQ_MODEL)
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
STT_MODEL = config.STT_MODEL  # nova-3
STT_LANGUAGE = config.STT_LANGUAGE  # en

# --- Recordings directory ---
RECORDINGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings")
os.makedirs(RECORDINGS_DIR, exist_ok=True)

# Track audio clips per session {session_id: [filepath1, filepath2, ...]}
session_recordings = {}

def save_audio_clip(session_id: str, audio_bytes: bytes, role: str, ext: str = "mp3"):
    """Saves an audio clip and tracks it for the session."""
    import time
    if session_id not in session_recordings:
        session_recordings[session_id] = []
    
    idx = len(session_recordings[session_id])
    timestamp = int(time.time() * 1000)
    filename = f"{session_id}_{idx:03d}_{role}_{timestamp}.{ext}"
    filepath = os.path.join(RECORDINGS_DIR, filename)
    
    with open(filepath, "wb") as f:
        f.write(audio_bytes)
    
    session_recordings[session_id].append(filepath)
    return filepath


# ============================================================================
#  TOOL DEFINITIONS (Exact clone of agent.py's @llm.function_tool decorators)
# ============================================================================
TOOLS = [
    {
        "type": "function",
        "function": {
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
        }
    },
    {
        "type": "function",
        "function": {
            "name": "schedule_callback",
            "description": "Immediately schedule a callback from the CEO for highly frustrated users. Do NOT use this for normal transfers.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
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
    }
]


def handle_tool_call(name, args):
    """Simulate exactly what agent.py would return to the LLM."""

    if name == "log_ticket":
        category = args.get('category')
        description = args.get('description')
        logger.info(f"[TOOL] log_ticket -> Category: {category}, Description: {description}")
        ticket_id = random.randint(1000, 9999)
        return f"Ticket created successfully. Ticket ID is {ticket_id}."

    elif name == "schedule_callback":
        logger.info("[TOOL] schedule_callback -> CEO callback scheduled")
        return "Callback scheduled successfully. Tell the user goodbye."

    elif name == "transfer_call":
        department = args.get("department")
        logger.info(f"[TOOL] transfer_call -> department: {department}")

        destination = None
        if department.lower() == "sales":
            destination = os.getenv("SALES_TRANSFER_NUMBER", config.DEFAULT_TRANSFER_NUMBER)
        elif department.lower() == "tech":
            destination = os.getenv("TECH_TRANSFER_NUMBER", config.DEFAULT_TRANSFER_NUMBER)

        if not destination:
            return "Error: No transfer number configured for that department."

        if "@" not in destination:
            if config.SIP_DOMAIN:
                clean_dest = destination.replace("tel:", "").replace("sip:", "")
                destination = f"sip:{clean_dest}@{config.SIP_DOMAIN}"
            else:
                if not destination.startswith("tel:") and not destination.startswith("sip:"):
                    destination = f"tel:{destination}"
        elif not destination.startswith("sip:"):
            destination = f"sip:{destination}"

        logger.info(f"[TOOL] transfer_call -> Final URI: {destination}")
        return "Transfer initiated successfully."

    return "Unknown tool."


# ============================================================================
#  DEEPGRAM STT (Speech-to-Text) - Mirrors agent.py's deepgram.STT(nova-3)
# ============================================================================
def deepgram_stt(audio_bytes, content_type="audio/webm"):
    """Send audio to Deepgram REST API and get transcription."""
    url = f"https://api.deepgram.com/v1/listen?model={STT_MODEL}&language={STT_LANGUAGE}&smart_format=true"

    req = urllib.request.Request(url, data=audio_bytes, method="POST")
    req.add_header("Authorization", f"Token {DEEPGRAM_API_KEY}")
    req.add_header("Content-Type", content_type)

    try:
        with urllib.request.urlopen(req) as resp:
            result = json.loads(resp.read().decode())
            transcript = result["results"]["channels"][0]["alternatives"][0]["transcript"]
            logger.info(f"[Deepgram STT] Transcribed: {transcript}")
            return transcript
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        logger.error(f"[Deepgram STT] Error {e.code}: {error_body}")
        return ""
    except Exception as e:
        logger.error(f"[Deepgram STT] Exception: {e}")
        return ""


# ============================================================================
#  DEEPGRAM TTS (Text-to-Speech) - Mirrors agent.py's deepgram.TTS
# ============================================================================
def deepgram_tts(text):
    """Send text to Deepgram TTS API and return MP3 audio bytes."""
    tts_model = os.getenv("DEEPGRAM_TTS_MODEL", "aura-asteria-en")
    url = f"https://api.deepgram.com/v1/speak?model={tts_model}"

    payload = json.dumps({"text": text}).encode("utf-8")

    req = urllib.request.Request(url, data=payload, method="POST")
    req.add_header("Authorization", f"Token {DEEPGRAM_API_KEY}")
    req.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(req) as resp:
            audio_bytes = resp.read()
            logger.info(f"[Deepgram TTS] Generated {len(audio_bytes)} bytes of audio")
            return audio_bytes
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        logger.error(f"[Deepgram TTS] Error {e.code}: {error_body}")
        return None
    except Exception as e:
        logger.error(f"[Deepgram TTS] Exception: {e}")
        return None


# ============================================================================
#  CONVERSATION MEMORY
# ============================================================================
conversations = {}


def get_or_create_conversation(session_id):
    if session_id not in conversations:
        conversations[session_id] = [
            {"role": "system", "content": config.SYSTEM_PROMPT}
        ]
    return conversations[session_id]


def chat_with_agent(session_id, user_message):
    """Send user message to Groq LLM, handle tool calls, return final response."""
    messages = get_or_create_conversation(session_id)
    messages.append({"role": "user", "content": user_message})

    tool_events = []
    max_rounds = 5

    for _ in range(max_rounds):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.7,
            max_tokens=300,
        )

        choice = response.choices[0]

        if choice.finish_reason == "tool_calls" or choice.message.tool_calls:
            messages.append(choice.message)

            for tool_call in choice.message.tool_calls:
                fn_name = tool_call.function.name
                fn_args = json.loads(tool_call.function.arguments)
                logger.info(f"LLM triggered tool: {fn_name}({fn_args})")

                result = handle_tool_call(fn_name, fn_args)
                tool_events.append({
                    "tool": fn_name,
                    "args": fn_args,
                    "result": result
                })

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                })
            continue

        assistant_text = choice.message.content or ""
        messages.append({"role": "assistant", "content": assistant_text})
        return {"reply": assistant_text, "tool_events": tool_events}

    return {"reply": "I seem to be having trouble processing that. Could you try again?", "tool_events": tool_events}


# ============================================================================
#  HTTP SERVER
# ============================================================================
class TestHandler(SimpleHTTPRequestHandler):

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self.path = "/test_chat.html"
            return SimpleHTTPRequestHandler.do_GET(self)
        elif self.path == "/health":
            self._json_response({"status": "ok", "model": MODEL, "stt": STT_MODEL})
        elif self.path == "/api/config":
            self._json_response({
                "llm_model": MODEL,
                "stt_model": STT_MODEL,
                "stt_language": STT_LANGUAGE,
                "tts_model": os.getenv("DEEPGRAM_TTS_MODEL", "aura-asteria-en"),
                "system_prompt": config.SYSTEM_PROMPT.strip(),
            })
        elif self.path.startswith("/api/recording"):
            # Download combined recording for a session
            from urllib.parse import urlparse, parse_qs
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            session_id = qs.get("session_id", ["default"])[0]

            clips = session_recordings.get(session_id, [])
            agent_clips = [c for c in clips if c.endswith(".mp3")]

            if not agent_clips:
                self._json_response({"error": "No recording found for this session."}, status=404)
                return

            # Concatenate all agent MP3 clips into one file
            combined = b""
            for clip_path in agent_clips:
                if os.path.exists(clip_path):
                    with open(clip_path, "rb") as f:
                        combined += f.read()

            if not combined:
                self._json_response({"error": "Recording files missing."}, status=404)
                return

            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(len(combined)))
            self.send_header("Content-Disposition", f'attachment; filename="call_{session_id}.mp3"')
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(combined)
        elif self.path.startswith("/api/"):
            self.send_response(404)
            self.end_headers()
        else:
            return SimpleHTTPRequestHandler.do_GET(self)

    def do_POST(self):
        if self.path == "/api/chat":
            data = self._read_json()
            user_msg = data.get("message", "")
            session_id = data.get("session_id", "default")
            generate_audio = data.get("voice_mode", False)

            logger.info(f"[User] {user_msg}")
            result = chat_with_agent(session_id, user_msg)
            logger.info(f"[Agent] {result['reply']}")

            # If voice mode is on, also generate TTS audio
            if generate_audio and result["reply"]:
                audio_bytes = deepgram_tts(result["reply"])
                if audio_bytes:
                    import base64
                    result["audio_b64"] = base64.b64encode(audio_bytes).decode("utf-8")
                    # Save clip to recordings
                    save_audio_clip(session_id, audio_bytes, "agent")

            self._json_response(result)

        elif self.path == "/api/stt":
            # Receive raw audio from browser microphone
            content_length = int(self.headers.get("Content-Length", 0))
            audio_data = self.rfile.read(content_length)
            content_type = self.headers.get("Content-Type", "audio/webm")

            logger.info(f"[STT] Received {len(audio_data)} bytes ({content_type})")
            transcript = deepgram_stt(audio_data, content_type)
            # Save user audio clip
            if audio_data and len(audio_data) > 1000:
                # Try to get session_id from query params or default
                from urllib.parse import urlparse, parse_qs
                parsed = urlparse(self.path)
                qs = parse_qs(parsed.query)
                sid = qs.get("session_id", ["default"])[0]
                save_audio_clip(sid, audio_data, "user", ext="webm")
            self._json_response({"transcript": transcript})

        elif self.path == "/api/tts":
            data = self._read_json()
            text = data.get("text", "")
            audio_bytes = deepgram_tts(text)
            if audio_bytes:
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(audio_bytes)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(audio_bytes)
            else:
                self._json_response({"error": "TTS generation failed"}, status=500)

        elif self.path == "/api/reset":
            data = self._read_json()
            session_id = data.get("session_id", "default")
            if session_id in conversations:
                del conversations[session_id]
            self._json_response({"status": "reset"})

        else:
            self.send_response(404)
            self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def _read_json(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)
        return json.loads(body)

    def _json_response(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    PORT = 8090
    server = HTTPServer(("0.0.0.0", PORT), TestHandler)
    print("")
    print("  Samay AI - Agent Test Harness (Full Voice Pipeline)")
    print("  =====================================================")
    print(f"  Server:  http://localhost:{PORT}")
    print(f"  LLM:     Groq / {MODEL}")
    print(f"  STT:     Deepgram {STT_MODEL}")
    print(f"  TTS:     Deepgram {os.getenv('DEEPGRAM_TTS_MODEL', 'aura-asteria-en')}")
    print(f"  Prompt:  config.py SYSTEM_PROMPT")
    print("")
    print(f"  Open your browser to http://localhost:{PORT}")
    print("  Press Ctrl+C to stop.")
    print("")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()
