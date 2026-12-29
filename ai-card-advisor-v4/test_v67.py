import asyncio
from aiohttp import web
from aiohttp.test_utils import TestServer
from app import create_app
async def fake(req):
 w=web.WebSocketResponse();await w.prepare(req);await w.receive_json();await w.send_json({"setupComplete":{}})
 async for m in w:
  t=m.json()["realtimeInput"]["text"]
  reply=t.split("Say exactly: ")[-1].split(" Start in ")[0]
  await w.send_json({"serverContent":{"turnComplete":True,"outputTranscription":{"text":reply},"modelTurn":{"parts":[{"inlineData":{"data":"AAAAAA==","mimeType":"audio/pcm"}}]}}})
 return w
import unittest
class Greeting(unittest.IsolatedAsyncioTestCase):
 async def test_first_name(self):
     a=web.Application();a.router.add_get('/ws',fake)
     async with TestServer(a) as api,TestServer(create_app(api_key='test',upstream_url=str(api.make_url('/ws')))) as server:
      from aiohttp import ClientSession
      async with ClientSession() as client:
       for lang,name in [('English','Richa'),('Hindi','रिचा'),('Marathi','ऋचा'),('Hinglish','Richa'),('English','')]:
        async with client.ws_connect(server.make_url('/ws')) as ws:
         await ws.send_json(dict(type="start",manual_turns=True,demo_consent=True,language=lang,first_name=name))
         events=[]
         while True:
          e=await ws.receive_json(timeout=2);events.append(e)
          if e['type']=='turn_complete':break
         t=next(e['text'] for e in events if e['type']=='transcript')
         self.assertIn("Aster Card Advisor",t)
         assert (name in t and 'first name' not in t) if name else 'first name' in t
         assert next(e['profile'] for e in events if e['type']=='state').get('name','')==name
         await ws.send_json({'type':'stop'})
