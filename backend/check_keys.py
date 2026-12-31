"""Run after adding your keys: python check_keys.py  (uses a few paise of Sarvam credit)."""
import asyncio
import base64
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))
from app import ai  # noqa: E402


async def main():
    if ai.llm_enabled():
        try:
            data, _ = await ai.ask('Reply with JSON {"hello": "a short greeting in Telugu"}', "hi")
            print("Gemini OK:", data.get("hello"))
        except ai.AIError as e:
            print(e)
    else:
        print("Gemini: no GEMINI_API_KEY set")
    if ai.speech_enabled():
        try:
            audio = await ai.text_to_speech("నేను పన్నెండు డబ్బాలు అమ్మాను", "te")
            print("Sarvam voice output OK")
            print("Sarvam listening OK:", await ai.speech_to_text(base64.b64decode(audio), "audio/wav", "te"))
        except ai.AIError as e:
            print(e)
    else:
        print("Sarvam: no SARVAM_API_KEY set")


asyncio.run(main())
