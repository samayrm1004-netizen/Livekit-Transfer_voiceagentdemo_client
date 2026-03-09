"""
Standalone Test Server for the Ultra-Low Latency Microservice Architecture.
Run: venv\Scripts\python.exe test_microservice_server.py
"""
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import os
import sys
import logging

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from services.gateway_service import app as gateway_app
from services.controller_service import router as controller_router
from services.speaker_service import router as speaker_router
from services.tool_service import router as tool_router
from services.tts_stream_service import router as tts_router

logging.basicConfig(level=logging.INFO)

# We mount the gateway endpoints directly to this main app for testing
app = gateway_app 

# Optionally mount the individual microservice routers if you want to test them directly
app.include_router(controller_router, prefix="/api/internal")
app.include_router(speaker_router, prefix="/api/internal")
app.include_router(tool_router, prefix="/api/internal")
app.include_router(tts_router, prefix="/api/internal")


HTML_CONTENT = """
<!DOCTYPE html>
<html>
<head>
    <title>Sam.Ai Ultra-Low Latency UI</title>
    <style>
        body { font-family: sans-serif; max-width: 600px; margin: 40px auto; background: #111; color: #fff;}
        #chat { height: 400px; overflow-y: scroll; border: 1px solid #333; padding: 10px; margin-bottom: 20px; background: #222; }
        .msg { margin: 10px 0; padding: 10px; border-radius: 5px; }
        .user { background: #0056b3; text-align: right; }
        .ai { background: #333; text-align: left;}
        input { width: 75%; padding: 10px; }
        button { width: 20%; padding: 10px; cursor: pointer; }
    </style>
</head>
<body>
    <h2>Sam.Ai (Microservice Architecture Test)</h2>
    <div id="chat"></div>
    <div style="display: flex; gap: 10px;">
        <input type="text" id="query" placeholder="Ask Lyria something..." onkeypress="if(event.key === 'Enter') sendQuery()">
        <button onclick="sendQuery()">Send</button>
    </div>

    <script>
        const chat = document.getElementById('chat');
        const queryInput = document.getElementById('query');
        let audioQueue = [];
        let isPlaying = false;

        function addMessage(text, role) {
            const div = document.createElement('div');
            div.className = 'msg ' + role;
            div.innerText = text;
            chat.appendChild(div);
            chat.scrollTop = chat.scrollHeight;
        }

        async function playNextAudio() {
            if (audioQueue.length === 0) {
                isPlaying = false;
                return;
            }
            isPlaying = true;
            const b64 = audioQueue.shift();
            const audio = new Audio("data:audio/mpeg;base64," + b64);
            audio.onended = playNextAudio;
            await audio.play();
        }

        async function sendQuery() {
            const text = queryInput.value.trim();
            if(!text) return;
            
            addMessage(text, 'user');
            queryInput.value = '';
            
            addMessage("Thinking & Streaming...", "ai");
            const responseDiv = chat.lastChild;

            try {
                const response = await fetch('/voice-agent', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({query: text})
                });

                const reader = response.body.getReader();
                const decoder = new TextDecoder();
                
                responseDiv.innerText = "Listening to audio stream...";

                while (true) {
                    const {done, value} = await reader.read();
                    if (done) break;
                    
                    const chunkText = decoder.decode(value);
                    const lines = chunkText.split('\\n');
                    
                    for(let line of lines) {
                        if (line.startsWith("data: ")) {
                            const b64Audio = line.substring(6);
                            audioQueue.push(b64Audio);
                            if(!isPlaying) playNextAudio();
                        }
                    }
                }
            } catch (e) {
                responseDiv.innerText = "Error connecting to microservice.";
            }
        }
    </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def get_ui():
    return HTML_CONTENT

if __name__ == "__main__":
    print("\nStarting Sam.Ai Microservice Testing Server...")
    print("------------------------------------------------")
    print("Gateways & Services booted:")
    print(" - Gateway Orchestrator -> /voice-agent")
    print(" - Gemini Pro Controller -> /api/internal/controller")
    print(" - Gemini Flash Speaker -> /api/internal/speaker/stream")
    print(" - Deepgram TTS Sentences -> /api/internal/tts/generate_sentence")
    print("")
    print("Access the UI at: http://localhost:8095")
    
    uvicorn.run(app, host="0.0.0.0", port=8095)
