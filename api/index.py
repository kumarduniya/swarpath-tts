import asyncio

import edge_tts
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

ATTEMPTS = 3          # fail hone par itni baar koshish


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
    if not audio_chunks:
        raise RuntimeError("Khali audio mila")
    return bytes(audio_chunks)


async def generate_with_retry(text: str, voice: str, rate: str):
    last_error = None
    limit = 4 + len(text) / 100  # chhoti line ke liye kam intezaar, lambi ke liye zyada
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return await asyncio.wait_for(generate_audio(text, voice, rate), limit)
        except Exception as error:
            last_error = error
            # Yeh line Vercel Logs mein dikhegi
            print(f"TTS attempt {attempt} failed: {type(error).__name__}: {error} (chars={len(text)})", flush=True)
            if attempt < ATTEMPTS:
                await asyncio.sleep(0.5 * attempt)
    raise last_error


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
        return {"status": "online", "engine": "SwarPath Edge-TTS Proxy", "version": 3}

    try:
        audio_bytes = await generate_with_retry(text.strip(), voice, rate)
    except Exception as error:
        return JSONResponse({"error": f"{type(error).__name__}: {error}"}, status_code=502)
    return Response(content=audio_bytes, media_type="audio/mpeg")
