"""OPTIONAL real provider smoke. Uses your own GEMINI_API_KEY set locally.
Consumes actual Live API quota. No customer data, no API key printed.
Run from repository root: python tests/live_provider_smoke.py
"""
import asyncio
import os
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aiohttp.test_utils import TestClient, TestServer
from app import create_app

async def smoke():
    if not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit("Set GEMINI_API_KEY privately in your local environment first; do not put it in code or chat.")
    async with TestClient(TestServer(create_app())) as client:
        ws=await client.ws_connect("/ws")
        try:
            started=time.monotonic()
            await ws.send_json({"type":"start","demo_consent":True,"manual_turns":True,"language":"English"})
            async def turn(text=None):
                if text is not None:await ws.send_json({"type":"text","text":text})
                audio=0;spoken=[];tools=[];state=None;first_audio=None;start=time.monotonic()
                async with asyncio.timeout(70):
                    while True:
                        e=await ws.receive_json()
                        if e["type"]=="error":raise RuntimeError(e["message"])
                        if e["type"]=="ready":print("Live setup accepted:",e["model"])
                        if e["type"]=="audio":
                            audio+=1
                            if first_audio is None:first_audio=time.monotonic()-start
                        if (e["type"]=="transcript" and e.get("who")=="agent") or e["type"]=="verified_reply":spoken.append(e["text"])
                        if e["type"]=="tool":tools.append((e["name"],e["result"].get("status"),e["ok"]))
                        if e["type"]=="state":state=e
                        if e["type"]=="turn_complete":break
                print("Spoken:", "".join(spoken)[:500])
                print("Audio chunks:",audio,"first-audio delay (s):",round(first_audio,2) if first_audio is not None else None)
                print("Tools:",tools)
                return bool(spoken),state
            audio,_=await turn()
            assert audio,"No verified opening reply received"
            audio,state=await turn("What is the actual weather in Mumbai right now? Just tell me whether you have live weather information.")
            assert audio and state and state.get("routing",{}).get("intent")=="current_information","Expected a spoken current-information route"
            audio,state=await turn("My name is Sam, I am salaried, earn 3.1 lakh per month after tax, and am 35 years old. I want a credit card. Unlimited international airport lounge access AND hotel loyalty status are definitely essential and non-negotiable. Check your catalogue and do not recommend a card unless both are confirmed.")
            assert audio and state and (state.get("recommendation") or {}).get("status")=="recommended","Expected a verified benefit-fit premium match"
            audio,state=await turn("My hard requirements have changed. I need unlimited global lounge access, lifetime free, and hotel loyalty; all three are essential.")
            assert audio and state and (state.get("recommendation") or {}).get("status")=="no_verified_match"
            assert state.get("handoff",{}).get("status")=="offered","Expected callback offer"
            audio,state=await turn("Yes please arrange a specialist callback. My first name is Sam, weekend. No card has been selected.")
            assert state and state.get("pending",{}).get("kind")=="callback","Expected a pending callback"
            await ws.send_json({"type":"decision","approved":True})
            async with asyncio.timeout(25):
                while True:
                    e=await ws.receive_json()
                    if e["type"]=="state" and e.get("lead"):break
            assert e["lead"]["status"]=="confirmed_simulation"
            print(f"Real provider smoke passed in {time.monotonic()-started:.1f}s. Native audio may use a verified browser speech fallback; still test microphone, browser playback, languages and UI separately.")
        finally:
            if not ws.closed:
                await ws.send_json({"type":"stop"});await ws.close()

if __name__=="__main__":asyncio.run(smoke())
