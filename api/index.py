from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
import edge_tts

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

def format_rate(rate_val):
    if not rate_val:
        return "+0%"
    s = str(rate_val).strip()
    if s.endswith("%"):
        return s if s.startswith(("+", "-")) else f"+{s}"
    try:
        pct = int(round((float(s) - 1.0) * 100))
        return f"{pct:+d}%"
    except ValueError:
        return "+0%"

async def generate_audio(text: str, voice: str, rate: str):
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    audio_chunks = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
    return bytes(audio_chunks)

@app.api_route("/", methods=["GET", "POST"])
@app.api_route("/tts", methods=["GET", "POST"])
@app.api_route("/api/index", methods=["GET", "POST"])
async def tts_endpoint(request: Request):
    text = ""
    voice = "hi-IN-SwaraNeural"
    rate = "+0%"

    if request.method == "POST":
        try:
            data = await request.json()
            text = data.get("text") or data.get("input") or ""
            voice = data.get("voice") or voice
            rate = format_rate(data.get("rate") or data.get("speed"))
        except Exception:
            pass

    if not text:
        params = request.query_params
        text = params.get("text") or params.get("input") or ""
        voice = params.get("voice") or voice
        rate = format_rate(params.get("rate") or params.get("speed"))

    if not text.strip():
        return {"status": "online", "engine": "SwarPath Edge-TTS Proxy"}

    audio_bytes = await generate_audio(text.strip(), voice, rate)
    return Response(content=audio_bytes, media_type="audio/mpeg")
