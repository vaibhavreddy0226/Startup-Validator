"""Gemini (the agents) and Sarvam (speech)."""
import asyncio
import json
import os
import re

import httpx

LANG_CODES = {"en": "en-IN", "hi": "hi-IN", "te": "te-IN"}
DEFAULT_MODEL = "gemini-3.5-flash-lite"
BACKUP_MODEL = "gemini-3.8-flash"
RETRY_WAITS = [float(x) for x in os.getenv("PAKKA_RETRY_WAITS", "4,15,30").split(",")]


class AIError(Exception):
    pass


def llm_enabled() -> bool:
    return bool(os.getenv("GEMINI_API_KEY"))


def speech_enabled() -> bool:
    return bool(os.getenv("SARVAM_API_KEY"))


_gate = None


def _semaphore():
    """Free keys allow few calls per minute, so agents queue instead of failing."""
    global _gate
    loop = asyncio.get_running_loop()
    if _gate is None or _gate[0] is not loop:
        _gate = (loop, asyncio.Semaphore(int(os.getenv("PAKKA_PARALLEL", "3"))))
    return _gate[1]


def extract_json(text: str) -> dict:
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object")
    decoder = json.JSONDecoder(strict=False)
    try:
        data, _ = decoder.raw_decode(text[start:])
    except json.JSONDecodeError:
        # The commonest slip is a comma before } or ]. Text inside quotes is left alone.
        fixed = re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])', lambda m: m.group(1) or "", text[start:])
        data, _ = decoder.raw_decode(fixed)
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return data


async def _call(model, system, user, grounded):
    base = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com")
    config = {} if grounded else {"responseMimeType": "application/json"}
    if model.startswith("gemini-3.8"):
        config["thinkingConfig"] = {"thinkingLevel": "low"}
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": config}
    if grounded:
        body["tools"] = [{"google_search": {}}]
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(f"{base}/v1beta/models/{model}:generateContent", json=body,
                              headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    r.raise_for_status()
    candidate = r.json()["candidates"][0]
    text = "".join(p.get("text", "") for p in candidate["content"]["parts"] if not p.get("thought"))
    sources = []
    for chunk in candidate.get("groundingMetadata", {}).get("groundingChunks", []):
        web = chunk.get("web") or {}
        if str(web.get("uri", "")).startswith("https://"):
            sources.append({"title": str(web.get("title", ""))[:120], "url": web["uri"]})
    return extract_json(text), sources[:6]


async def ask(system: str, user: str, grounded: bool = False):
    """Returns (data, web_sources). Waits out rate limits and switches model when one is slow or broken."""
    chosen = os.getenv("GEMINI_MODEL") or DEFAULT_MODEL
    models = [chosen, BACKUP_MODEL if chosen != BACKUP_MODEL else DEFAULT_MODEL]
    problems, overloaded, repair = [], set(), ""
    async with _semaphore():
        for attempt, wait in enumerate([0, *RETRY_WAITS]):
            await asyncio.sleep(wait)
            usable = [m for m in models if m not in overloaded] or models
            model = usable[attempt % len(usable)]
            try:
                return await _call(model, system + repair, user, grounded)
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code
                problems.append(f"{model}: HTTP {code}")
                if code in (429, 503):
                    overloaded.add(model)
                if code in (400, 401, 403):
                    break
            except (httpx.HTTPError, KeyError, IndexError, TypeError, AttributeError, ValueError) as exc:
                problems.append(f"{model}: {type(exc).__name__}")
                if isinstance(exc, ValueError):
                    repair = ("\n\nYour last reply was not valid JSON. Reply with one complete JSON object only. "
                              "Keep it short. Do not put double quotes inside text values.")
    raise AIError("Gemini failed: " + " | ".join(problems[-4:]))


def _sarvam_headers():
    return {"api-subscription-key": os.environ["SARVAM_API_KEY"]}


async def speech_to_text(audio: bytes, content_type: str, lang: str) -> str:
    ext = "mp4" if "mp4" in content_type else "ogg" if "ogg" in content_type else "wav" if "wav" in content_type else "webm"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post("https://api.sarvam.ai/speech-to-text", headers=_sarvam_headers(),
                                  files={"file": (f"answer.{ext}", audio, content_type.split(";")[0])},
                                  data={"model": "saaras:v3", "mode": "transcribe", "language_code": LANG_CODES[lang]})
        r.raise_for_status()
        return str(r.json()["transcript"])
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise AIError(f"Speech-to-text failed: {type(exc).__name__}") from exc


async def text_to_speech(text: str, lang: str) -> str:
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post("https://api.sarvam.ai/text-to-speech", headers=_sarvam_headers(),
                                  json={"text": text[:2500], "target_language_code": LANG_CODES[lang], "model": "bulbul:v3"})
        r.raise_for_status()
        return r.json()["audios"][0]
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        raise AIError(f"Text-to-speech failed: {type(exc).__name__}") from exc