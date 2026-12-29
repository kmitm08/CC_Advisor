/* Node VM harness: exercises the real frontend JS with a minimal DOM/audio/socket
   simulation. NOT a Chromium/layout or real microphone test. No external packages. */
const test=require("node:test"), assert=require("node:assert/strict"), vm=require("node:vm");
const fs=require("node:fs"),path=require("node:path"),{execFileSync}=require("node:child_process");
const root=path.resolve(__dirname,".."),html=fs.readFileSync(path.join(root,"public/index.html"),"utf8"),app=fs.readFileSync(path.join(root,"public/app.js"),"utf8");
const py=(code,args=[])=>JSON.parse(execFileSync("python",["-c",code,...args],{cwd:root,encoding:"utf8"}));
const fixture=py("import json; from engine import CATALOGUE, PERSONAS, recommend, REQUIREMENT_LABELS; print(json.dumps({'catalogue':{**CATALOGUE,'requirement_labels':REQUIREMENT_LABELS,'voice_configured':False,'model':'gemini-4-live'},'previews':{k:{'profile':p,'recommendation':recommend(p)} for k,p in PERSONAS.items()}}))");
function harness({voice=false}={}){
 const ids=new Map(),nav=[],panels=[],personas=[],createdSockets=[],createdTracks=[],downloads=[],windowEvents={};
 class Element {
  constructor(tag="div"){this.tagName=tag;this.children=[];this.dataset={};this.style={};this.listeners={};this.value="";this.disabled=false;this.checked=false;this.open=false;this._html="";this.textContent="";this.classes=new Set();
    this.classList={add:(c)=>this.classes.add(c),remove:c=>this.classes.delete(c),toggle:(c,v)=>{const state=v??!this.classes.has(c);state?this.classes.add(c):this.classes.delete(c);return state;},contains:c=>this.classes.has(c)};}
  set innerHTML(v){this._html=String(v);this.children=[];
   for(const match of this._html.matchAll(/<([a-z]+)[^>]*\bid="([^"]+)"[^>]*>/g)){const e=new Element(match[1]);ids.set(match[2],e);if(e.tagName==="select"){const prefix=this._html.slice(match.index);e.value=(prefix.match(/<option value="([^"]*)"/)||[])[1]||"";}}
  }
  get innerHTML(){return this._html;}
  append(...s){this.children.push(...s);}
  prepend(...s){this.children.unshift(...s);}
  replaceChildren(...s){this.children=[...s];this._html="";}
  setAttribute(k,v){this[k]=v;}
  focus(){}
  remove(){}
  querySelectorAll(s){return s==="details[open]"?this.children.filter(e=>e.tagName==="details"&&e.open):[];}
  addEventListener(name,fn){(this.listeners[name]??=[]).push(fn);}
  async fire(name,extra={}){for(const fn of this.listeners[name]||[])await fn({target:this,preventDefault(){},...extra});}
  click(){if(this.tagName==="a")downloads.push({filename:this.download,url:this.href});}
 }
 for(const m of html.matchAll(/<([a-z]+)[^>]*\bid="([^"]+)"[^>]*>/g))ids.set(m[2],new Element(m[1]));
 for(const m of html.matchAll(/data-tab="([^"]+)"/g)){const e=new Element("button");e.dataset.tab=m[1];nav.push(e);panels.push(ids.get(m[1]));}
 for(const m of html.matchAll(/data-persona="([^"]+)"/g)){const e=new Element("button");e.dataset.persona=m[1];personas.push(e);}
 const voicePanel=new Element(),body=new Element("body");
 const doc={getElementById:id=>ids.get(id)||null,createElement:tag=>new Element(tag),body,querySelectorAll:s=>s===".nav-item"?nav:s===".tab-panel"?panels:s==="[data-persona]"?personas:[],querySelector:s=>s===".voice-panel"?voicePanel:null};
 const get=id=>doc.getElementById(id),pick=k=>personas.find(e=>e.dataset.persona===k);
 const fakeFetch=async (url,options={})=>{
   if(url==="/api/catalogue")return {ok:true,json:async()=>({...fixture.catalogue,voice_configured:voice})};
   if(url.startsWith("/api/preview/"))return {ok:true,json:async()=>fixture.previews[url.split("/").pop()]};
   if(url==="/api/demo-followup"){const v=py("import json,sys; from engine import prepare_lead, confirm_lead, PERSONAS, recommend; x=json.loads(sys.argv[1]); p=PERSONAS.get(x.get('persona'),{}); lead=prepare_lead(x['request'],p,recommend(p)); print(json.dumps(confirm_lead(lead,True) if x.get('confirm') else lead))",[options.body]);return {ok:true,json:async()=>v};}
   if(url==="/api/calculate"){const v=py("import json,sys; from engine import calculate_rewards; x=json.loads(sys.argv[1]); print(json.dumps(calculate_rewards(x['card_id'],x['buckets'],x.get('prime'),x.get('qualified_annual_spend'))))",[options.body]);return {ok:true,json:async()=>v};}
   throw Error("Unexpected fetch "+url);
 };
 class AudioContext{
   constructor(){this.state="running";this.currentTime=0;this.audioWorklet={addModule:async()=>{}};this.destination={};}
   async resume(){} async close(){this.state="closed";}
   createMediaStreamSource(){return {connect(){},disconnect(){}};}
   createBuffer(ch,count,rate){const samples=new Float32Array(count);return {getChannelData:()=>samples,duration:count/rate};}
   createBufferSource(){return {connect(){},disconnect(){},start(){},stop(){this.stopped=true;}};}
 }
 class AudioWorkletNode{constructor(){this.port={postMessage:(x)=>{this.lastMessage=x;},onmessage:null};}connect(){}disconnect(){}}
 class WebSocket{static OPEN=1;static CONNECTING=0;constructor(url){this.url=String(url);this.readyState=0;this.sent=[];this.bufferedAmount=0;createdSockets.push(this);}
   open(){this.readyState=1;this.onopen?.();} receive(d){this.onmessage?.({data:JSON.stringify(d)});}
   send(data){this.sent.push(JSON.parse(data));}close(){this.readyState=3;this.onclose?.();}}
 function media(){const track={enabled:true,stopped:false,stop(){this.stopped=true;}};createdTracks.push(track);return {getTracks:()=>[track],getAudioTracks:()=>[track]};}
 const navigator={mediaDevices:{getUserMedia:async()=>media()}};
 class FakeFormData{constructor(form){this.data=form.formData||{};}get(k){return this.data[k]??null;}}
 let storedBlob=null;class URLStub extends URL{static createObjectURL(blob){storedBlob=blob;return "blob:qa";}static revokeObjectURL(){}}
 const window={AudioContext,addEventListener:(n,f)=>{windowEvents[n]=f;}};
 const context=vm.createContext({document:doc,window,location:{href:"https://demo.example/",protocol:"https:"},navigator,AudioContext,AudioWorkletNode,WebSocket,fetch:fakeFetch,FormData:FakeFormData,Blob,URL:URLStub,atob,btoa,performance,Intl,console,setTimeout:()=>0,clearTimeout(){},setInterval:()=>1,clearInterval(){}});
 const run=script=>vm.runInContext(script,context);
 run(app);
 return {context,get,pick,run,createdSockets,createdTracks,downloads,navigator,media,getBlob:()=>storedBlob,ready:async()=>{await new Promise(resolve=>setImmediate(resolve));}};
}
test("catalogue loads all 33 card records and 175 FAQs, official links, source date",async()=>{
 const h=harness();await h.ready();
 assert.equal((h.get("productGrid").innerHTML.match(/class="panel product-card"/g)||[]).length,33);
 assert.match(h.get("productGrid").innerHTML,/https:\/\//);assert.equal(h.get("faqCount").textContent,"175 of 175");
 assert.match(h.get("sourceDate").textContent,/2026-12-16/);
});
test("every sample scenario renders expected recommendation / no verified match and export",async()=>{
 const h=harness();await h.ready();
 for(const [k,title] of [["digital","CASHBACK SBI Card"],["travel","ixigo AU Credit Card"],["budget","Amazon Pay ICICI Bank Credit Card"],["premium","Diners Club Black Metal Edition"],["gap","No verified match"]]){
   await h.pick(k).fire("click");assert.ok(h.get("recommendation").innerHTML.toLowerCase().includes(title.toLowerCase()),k);
 }
 assert.match(h.get("requirementBlock").innerHTML,/Unlimited domestic and international lounge access/);
 assert.equal(h.get("matchBadge").textContent,"No verified match");
 await h.get("downloadBtn").fire("click");const exported=JSON.parse(await h.getBlob().text());
 assert.equal(exported.mode,"sample");assert.equal(exported.recommendation.status,"no_verified_match");assert.equal("messages" in exported,false);
});
test("FAQ search and category filtering render matching results",async()=>{
 const h=harness();await h.ready();h.get("faqSearch").value="lost";await h.get("faqSearch").fire("input");
 assert.notEqual(h.get("faqCount").textContent,"175 of 175");assert.match(h.get("faqList").innerHTML,/lost|stolen/i);
 h.get("faqSearch").value="abcdefghnotfound";await h.get("faqSearch").fire("input");assert.match(h.get("faqList").innerHTML,/No match/);
 h.get("faqSearch").value="";h.get("faqCategory").value=fixture.catalogue.faq[0].group;await h.get("faqCategory").fire("change");
 assert.notEqual(h.get("faqCount").textContent,"175 of 175");
});
test("manual calculator sends eligible amounts to actual backend calculator, renders capped result",async()=>{
 const h=harness();await h.ready();h.get("calcCard").value="sbi_cashback";await h.get("calcCard").fire("change");
 h.get("calcInputs").formData={online:"60000",offline:"20000",waiver:""};
 await h.get("calcInputs").fire("submit");assert.match(h.get("calculatorOutput").innerHTML,/26,400/);assert.match(h.get("calculatorOutput").innerHTML,/reward cap applies/i);
});
test("consent notice and unconfigured API block microphone initialization",async()=>{
 const h=harness();await h.ready();await h.get("startBtn").fire("click");assert.match(h.get("toast").textContent,/acknowledge/i);
 h.get("acknowledge").checked=true;await h.get("startBtn").fire("click");assert.match(h.get("toast").textContent,/not configured/i);assert.equal(h.createdSockets.length,0);
});
test("simulated browser voice controls, transcript, route, audio, UI consent, mute and cleanup",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];assert.match(ws.url,/^wss:/);ws.open();assert.equal(ws.sent[0].demo_consent,true);
 ws.receive({type:"ready",model:"gemini-4-live",max_seconds:360});assert.equal(h.get("muteBtn").disabled,false);
 ws.receive({type:"transcript",who:"agent",text:"Hello, I’m Mira",finished:true});assert.equal(h.get("transcriptCount").textContent,"1 messages");ws.receive({type:"turn_complete"});
 h.get("textInput").value="How is the weather?";await h.get("textForm").fire("submit");assert.equal(ws.sent.at(-1).text,"How is the weather?");
 ws.receive({type:"state",profile:{},routing:{label:"Live information unavailable",sales_paused:false,off_topic_streak:1,guidance:"No live weather feed",redirect_note:"No automatic sales redirect."}});
 assert.equal(h.get("intentBadge").textContent,"Live information unavailable");assert.match(h.get("routingDetails").innerHTML,/Not connected/);
 ws.receive({type:"audio",data:btoa("\0".repeat(480)),mime:"audio/pcm;rate=24000"});assert.match(h.get("voiceHeadline").textContent,/speaking/i);
 ws.receive({type:"interrupted"});ws.receive({type:"turn_complete"});assert.match(h.get("voiceHeadline").textContent,/listening/i);
 await h.get("muteBtn").fire("click");assert.equal(h.createdTracks[0].enabled,false);
 await h.get("muteBtn").fire("click");assert.equal(h.createdTracks[0].enabled,true);
 ws.receive({type:"state",profile:{},pending:{kind:"callback",alias:"Demo",card_name:"CASHBACK SBI Card",preferred_slot:"weekend"},routing:{label:"Application or callback"}});
 await h.get("confirmLead").fire("click");assert.equal(ws.sent.at(-1).approved,true);
 ws.receive({type:"state",profile:{},pending:null,lead:{kind:"callback",alias:"Demo",card_name:"CASHBACK SBI Card"},routing:{label:"Application or callback"}});
 assert.match(h.get("followup").innerHTML,/confirmed/);
 ws.receive({type:"state",profile:{},recommendation:null,routing:{label:"Sales paused",sales_paused:true,off_topic_streak:0}});assert.equal(h.get("matchBadge").textContent,"Sales paused");
 await h.get("endBtn").fire("click");assert.equal(h.createdTracks[0].stopped,true);assert.equal(ws.readyState,3);
});
test("cancel while microphone permission is pending does not start a late WebSocket",async()=>{
 const h=harness({voice:true});await h.ready();let resolve;h.navigator.mediaDevices.getUserMedia=()=>new Promise(r=>{resolve=r;});
 h.get("acknowledge").checked=true;const start=h.get("startBtn").fire("click");await new Promise(r=>setImmediate(r));
 await h.get("endBtn").fire("click");const media=h.media();resolve(media);await start;
 assert.equal(h.createdSockets.length,0);assert.equal(media.getTracks()[0].stopped,true);
});
function pcm(rate){let Processor,posted=[];const context=vm.createContext({sampleRate:rate,AudioWorkletProcessor:class{constructor(){this.port={postMessage:(d)=>posted.push({pcm:new Int16Array(d.pcm),level:d.level})};}},registerProcessor:(name,cls)=>{Processor=cls;}});
 vm.runInContext(fs.readFileSync(path.join(root,"public/pcm-worklet.js"),"utf8"),context);return {p:new Processor(),posted};}
for(const rate of [16000,44100,48000]){
 test("PCM resampler "+rate+" Hz -> 16kHz 40ms signed frames",()=>{
  const {p,posted}=pcm(rate);p.process([[new Float32Array(rate*.04).fill(.5)]],[]);
  assert.equal(posted.length,1);assert.equal(posted[0].pcm.length,640);assert.ok(posted[0].pcm.every(x=>x===16384));assert.equal(posted[0].level,.5);
 });
}
test("PCM clipping, mute and partial-frame discard",()=>{
 const {p,posted}=pcm(16000);p.process([[new Float32Array(320).fill(1)]],[]);
 p.port.onmessage({data:{enabled:false}});p.process([[new Float32Array(640).fill(1)]],[]);assert.equal(posted.length,0);
 p.port.onmessage({data:{enabled:true}});p.process([[new Float32Array(640).fill(-2)]],[]);assert.equal(posted.length,1);assert.ok(posted[0].pcm.every(x=>x===-32768));
});
test("sample gap automatically displays callback form and confirms general callback without Gemini",async()=>{
 const h=harness();await h.ready();await h.pick("gap").fire("click");
 assert.match(h.get("followup").innerHTML,/human specialist/i);
 h.get("acknowledge").checked=true;h.get("leadAlias").value="Sam";h.get("leadSlot").value="weekend";
 await h.get("followupForm").fire("submit");assert.match(h.get("followup").innerHTML,/Review your simulated callback/);assert.match(h.get("followup").innerHTML,/General card/);
 await h.get("confirmLead").fire("click");assert.match(h.get("followup").innerHTML,/Simulated callback confirmed/);
 await h.get("downloadBtn").fire("click");const summary=JSON.parse(await h.getBlob().text());assert.equal(summary.simulated_lead.consent,true);
});
test("sample application review and confirmation uses selected matching card",async()=>{
 const h=harness();await h.ready();await h.pick("digital").fire("click");h.get("acknowledge").checked=true;
 h.get("leadKind").value="application";h.get("leadAlias").value="Sam";await h.get("followupForm").fire("submit");
 assert.match(h.get("followup").innerHTML,/CASHBACK SBI Card/);
 await h.get("confirmLead").fire("click");assert.match(h.get("followup").innerHTML,/Simulated application confirmed/);
});
test("text-only start bypasses microphone and supports live typed input",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;h.navigator.mediaDevices.getUserMedia=()=>{throw Error("No mic");};
 await h.get("textStartBtn").fire("click");const ws=h.createdSockets[0];assert.ok(ws);assert.equal(h.createdTracks.length,0);
 ws.open();ws.receive({type:"ready",model:"gemini-4-live",max_seconds:360});assert.equal(h.get("muteBtn").disabled,true);ws.receive({type:"turn_complete"});
 h.get("textInput").value="What is the annual fee for Diners Black?";await h.get("textForm").fire("submit");assert.match(ws.sent.at(-1).text,/annual fee/);
 await h.get("endBtn").fire("click");assert.equal(ws.readyState,3);
});
test("end immediately with unresolved handoff and restart without refresh",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("textStartBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});
 ws.receive({type:"state",profile:{},handoff:{status:"offered",reason:"product_not_covered",reason_label:"Requested product is not in the catalogue."}});
 assert.match(h.get("followup").innerHTML,/human specialist/i);
 await h.get("endBtn").fire("click");assert.equal(ws.readyState,3);
 assert.equal(h.run("pending===null && handoff===null"),true);
 h.get("acknowledge").checked=true;
 await h.get("textStartBtn").fire("click");assert.equal(h.createdSockets.length,2);
});
test("search cards by issuer or lounge benefits",async()=>{
 const h=harness();await h.ready();h.get("productSearch").value="niyo";await h.get("productSearch").fire("input");
 assert.equal(h.get("productCount").textContent,"2 of 33");assert.match(h.get("productGrid").innerHTML,/FD-backed/);
 h.get("productSearch").value="unlimited";await h.get("productSearch").fire("input");assert.match(h.get("productGrid").innerHTML,/INFINIA/);
});
test("connection loss preserves voice-captured callback details for fallback review",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("textStartBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});
 ws.receive({type:"state",profile:{},pending:{kind:"callback",alias:"Sam",card_id:null,card_name:"General card",preferred_slot:"weekday_afternoon",reason:"unresolved_objection",reason_label:"Unresolved objection"},handoff:{status:"pending",reason:"unresolved_objection"}});
 ws.close();await h.ready();
 assert.equal(h.get("leadAlias").value,"Sam");assert.equal(h.get("leadSlot").value,"weekday_afternoon");
 await h.get("followupForm").fire("submit");assert.match(h.get("followup").innerHTML,/Review your simulated callback/);
 await h.get("confirmLead").fire("click");assert.match(h.get("followup").innerHTML,/Simulated callback confirmed/);
});
test("sample customer can select an alternative eligible card for application",async()=>{
 const h=harness();await h.ready();await h.pick("digital").fire("click");h.get("acknowledge").checked=true;
 h.get("leadKind").value="application";h.get("leadCard").value="hdfc_millennia";h.get("leadAlias").value="Sam";await h.get("followupForm").fire("submit");
 assert.match(h.get("followup").innerHTML,/Millennia Credit Card/);await h.get("confirmLead").fire("click");assert.match(h.get("followup").innerHTML,/Simulated application confirmed/);
});
test("name and income are rendered and captured first name prefills the follow-up",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("textStartBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});
 ws.receive({type:"state",profile:{name:"Sam",income:310000},handoff:{status:"offered",reason:"customer_requested",reason_label:"Customer requested callback."}});
 assert.match(h.get("profileGrid").innerHTML,/First name.*Sam/);assert.match(h.get("profileGrid").innerHTML,/3,10,000/);
 assert.equal(h.get("leadAlias").value,"Sam");
 ws.receive({type:"state",profile:{name:"Sam",income_declined:true}});
 assert.match(h.get("profileGrid").innerHTML,/Not shared/);
});
test("text-only connection proceeds even if browser audio resume never completes",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 h.run("AudioContext.prototype.resume = () => new Promise(() => {})");
 await h.get("textStartBtn").fire("click");assert.ok(h.createdSockets[0]);
});
test("explicit speech turn waits for sustained speech, preserves pauses and blocks echo",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();assert.equal(ws.sent[0].manual_turns,true);ws.receive({type:"ready"});
 const frame=(level)=>h.run("micFrame({level:"+level+",pcm:new ArrayBuffer(1280)})");
 for(let i=0;i<15;i++)frame(.1); // greeting / thinking is still in progress
 assert.equal(ws.sent.filter(m=>m.type==="activity_start").length,0);
 ws.receive({type:"turn_complete"});h.run("micCooldownUntil=0");
 for(let i=0;i<4;i++)frame(.002);
 frame(.12);frame(.12);assert.equal(ws.sent.filter(m=>m.type==="activity_start").length,0);
 frame(.12);assert.equal(ws.sent.filter(m=>m.type==="activity_start").length,1);
 for(let i=0;i<20;i++)frame(.002); // 800 ms pause is not end of turn
 assert.equal(ws.sent.filter(m=>m.type==="activity_end").length,0);
 frame(.12);
 for(let i=0;i<20;i++)frame(.002);
 assert.equal(ws.sent.filter(m=>m.type==="activity_end").length,0);
 frame(.002);assert.equal(ws.sent.filter(m=>m.type==="activity_end").length,1);
 for(let i=0;i<15;i++)frame(.12); // don't send speech or speaker echo while waiting
 assert.equal(ws.sent.filter(m=>m.type==="activity_start").length,1);
});
test("verified text fallback appears exactly once and never switches to browser voice",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 h.run(`let utterances=[];window.SpeechSynthesisUtterance=class {constructor(text){this.text=text}};window.speechSynthesis={cancel(){},getVoices(){return[{name:"Microsoft Ravi",lang:"en-IN",localService:true,voiceURI:"ravi"},{name:"Microsoft Heera",lang:"en-IN",localService:true,voiceURI:"heera"}]},speak(u){utterances.push(u)}}`);
 await h.get("textStartBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});
 ws.receive({type:"verified_reply",text:"May I know your first name?",lang:"en-IN",reason:"authoritative_business_reply"});ws.receive({type:"turn_complete"});
 assert.equal(h.get("transcriptCount").textContent,"1 messages");
 assert.equal(h.run("utterances.length"),0);assert.equal(h.run("messages[0].text"),"May I know your first name?");
 assert.equal(h.run("synthSpeaking"),false);
 assert.match(h.get("voiceHeadline").textContent,/listening/i);
});
test("female fallback refuses an unknown or male browser default",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 h.run(`let utterances=[];window.SpeechSynthesisUtterance=class {constructor(text){this.text=text}};window.speechSynthesis={cancel(){},getVoices(){return[{name:"Microsoft Ravi",lang:"en-IN",localService:true,voiceURI:"ravi"},{name:"Default",lang:"en-IN",localService:true,voiceURI:"default"}]},speak(u){utterances.push(u)}}`);
 await h.get("textStartBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});
 ws.receive({type:"verified_reply",text:"Thanks. Roughly how much do you earn per month after tax?",lang:"en-IN"});ws.receive({type:"turn_complete"});
 assert.equal(h.run("utterances.length"),0);assert.match(h.run("messages[0].text"),/Roughly how much/);
 assert.equal(h.run("synthSpeaking"),false);
});

test("language can change live without starting a second session",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("textStartBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});ws.receive({type:"turn_complete"});
 assert.equal(h.get("language").disabled,false);
 h.get("language").value="Hindi";await h.get("language").fire("change");
 assert.deepEqual(ws.sent.at(-1),{type:"language",language:"Hindi"});
 ws.receive({type:"language_changed",language:"Hindi"});ws.receive({type:"turn_timing",language:"Hindi",mode:"native",provider_ms:800,render_ms:0,first_audio_ms:900});ws.receive({type:"turn_complete"});
 assert.equal(h.createdSockets.length,1);
 assert.match(h.get("voiceDetail").textContent,/Hindi/);
});
test("quiet first answer is captured immediately and idle prompts pause when muted or typing",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});ws.receive({type:"turn_complete"});
 h.run("for(let i=0;i<4;i++)micFrame({level:.012,pcm:new ArrayBuffer(1280)})");
 assert.equal(ws.sent.filter(m=>m.type==="activity_start").length,1);
 h.run("finishMicTurn()");ws.receive({type:"turn_complete"});
 const idle=()=>h.run("listenSince=Date.now()-11000;checkSilence()");
 h.get("textInput").value="Hello";idle();h.get("textInput").value="";
 h.run("muted=true");idle();h.run("muted=false");
 assert.equal(ws.sent.filter(m=>m.type==="idle").length,0);
 idle();idle();assert.equal(ws.sent.filter(m=>m.type==="idle").length,1);
 ws.receive({type:"turn_complete",pause_idle:true});idle();assert.equal(ws.sent.filter(m=>m.type==="idle").length,1);
});
test("Tap to speak bypasses automatic detection and sends quiet audio",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});ws.receive({type:"turn_complete"});
 assert.equal(h.get("turnActionBtn").textContent,"Tap to speak");
 await h.get("turnActionBtn").fire("click");
 h.run("micFrame({level:.001,pcm:new ArrayBuffer(1280)})");
 await h.get("turnActionBtn").fire("click");
 assert.deepEqual(ws.sent.slice(-3).map(x=>x.type),["activity_start","audio","activity_end"]);
});
test("first name is sent with voice and text starts and cleared on ready",async()=>{
 for(const id of ["textStartBtn","startBtn"]){
  const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
  h.get("firstName").value="  रिचा  ";await h.get(id).fire("click");const ws=h.createdSockets[0];ws.open();
  assert.equal(ws.sent[0].first_name,"रिचा");ws.receive({type:"ready"});
  assert.equal(h.get("firstName").value,"");assert.equal(h.get("startName").hidden,true)
 }
});
test("local backup reads verified text once, suppresses echo, and releases the microphone",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;h.get("voiceBackup").checked=true;
 h.run(`let spoken=[];window.SpeechSynthesisUtterance=class {constructor(text){this.text=text}};window.speechSynthesis={cancel(){},getVoices(){return [{name:"Microsoft Ravi",lang:"en-IN",localService:true},{name:"Microsoft Heera",lang:"en-IN",localService:true},{name:"Microsoft Swara",lang:"hi-IN",localService:false}]},speak(u){spoken.push(u)}}`);
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();assert.equal(ws.sent[0].locales.join(),"en-IN");ws.receive({type:"ready"});
 ws.receive({type:"verified_reply",allow_device:true,text:"How old are you?",lang:"en-IN"});ws.receive({type:"turn_complete"});
 assert.equal(h.run("spoken.length"),1);assert.equal(h.run("spoken[0].voice.name"),"Microsoft Heera");
 h.run("for(let i=0;i<5;i++)micFrame({level:.2,pcm:new ArrayBuffer(1280)})");assert.equal(ws.sent.filter(e=>e.type==="activity_start").length,0);
 h.run("spoken[0].onstart();spoken[0].onend()");assert.equal(h.run("synthSpeaking"),false);
 ws.receive({type:"verified_reply",allow_device:true,text:"आपका नाम क्या है?",lang:"hi-IN"});assert.equal(h.run("spoken.length"),1);
});
test("pause suspends input, queues replies, resumes the same call and suppresses idle prompts",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});ws.receive({type:"turn_complete"});
 await h.get("pauseCall").fire("click");assert.equal(h.createdTracks[0].enabled,false);
 h.run("listenSince=Date.now()-15000;checkSilence();for(let i=0;i<6;i++)micFrame({level:.2,pcm:new ArrayBuffer(1280)})");
 assert.equal(ws.sent.length,1);assert.equal(h.get("pauseCall").textContent,"Resume");
 ws.receive({type:"transcript",who:"agent",text:"Hello",finished:true});
 assert.equal(h.run("messages.length"),0);
 await h.get("pauseCall").fire("click");assert.equal(h.createdTracks[0].enabled,true);assert.equal(h.run("messages.length"),1);
 assert.equal(h.createdSockets.length,1);assert.equal(h.get("pauseCall").textContent,"Pause");
});
test("spoken goodbye finishes playback then disconnects without asking for a callback",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});
 ws.receive({type:"transcript",who:"agent",text:"ठीक है, मैं यहीं रुकती हूँ।",finished:true});
 ws.receive({type:"audio",data:"AAAAAA==",mime:"audio/pcm;rate=24000"});
 ws.receive({type:"turn_complete",end_call:true,pause_idle:true});
 assert.equal(h.createdTracks[0].enabled,false);assert.equal(ws.readyState,1);
 h.run("[...nextAudioSources][0].onended()");await h.ready();
 assert.equal(ws.readyState,3);assert.equal(h.createdTracks[0].stopped,true);
 assert.equal(h.run("messages.length"),1);assert.equal(h.get("startBtn").disabled,false);
});

test("Mira 7.1 requests native speech first and replays audio without another provider turn",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();
 assert.equal(ws.sent[0].prefer_native,true);ws.receive({type:"ready"});
 ws.receive({type:"transcript",who:"agent",text:"Hello!",finished:true});
 ws.receive({type:"audio",data:"YABgAA==",mime:"audio/pcm;rate=24000"});
 ws.receive({type:"turn_timing",locale:"en-IN",mode:"native"});
 ws.receive({type:"turn_complete"});
 h.run("[...nextAudioSources][0].onended()");
 const count=ws.sent.length;
 await h.get("replayVoice").fire("click");
 assert.equal(h.run("nextAudioSources.size"),1);
 assert.equal(ws.sent.length,count);
 assert.equal(h.run("playback.frames.length"),1);
 await h.get("endBtn").fire("click");assert.equal(h.run("playback"),null);
});

test("Silent PCM falls back to a local language voice, including voices outside the original list",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;h.get("voiceBackup").checked=true;
 h.run(`let utter=[];window.SpeechSynthesisUtterance=class {constructor(text){this.text=text}};window.speechSynthesis={cancel(){},getVoices(){return [{name:"Remote",lang:"en-IN",localService:false},{name:"Installed A",lang:"en-IN",localService:true},{name:"Installed B",lang:"en-IN",localService:true}]},speak(u){utter.push(u)}}`);
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});
 ws.receive({type:"transcript",who:"agent",text:"Tell me about your travel.",finished:true});
 ws.receive({type:"audio",data:"AAAAAA==",mime:"audio/pcm"});
 ws.receive({type:"turn_timing",mode:"native",locale:"en-IN"});
 ws.receive({type:"turn_complete"});
 assert.equal(h.run("utter[0].voice.name"),"Installed A");
 h.run("utter[0].onerror()");assert.equal(h.run("utter[1].voice.name"),"Installed B");
 h.run("utter[1].onstart();utter[1].onend()");assert.equal(h.run("synthSpeaking"),false);
 assert.equal(h.run("utter.length"),2);
});

test("Text recovery can be read manually without auto-enabling local speech",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;h.get("voiceBackup").checked=false;
 h.run(`let utter=[];window.SpeechSynthesisUtterance=class {constructor(text){this.text=text}};window.speechSynthesis={cancel(){},getVoices(){return [{name:"Samantha",lang:"en-US",localService:true}]},speak(u){utter.push(u)}}`);
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});
 ws.receive({type:"verified_reply",text:"What matters most?",lang:"en-IN",allow_device:false});
 ws.receive({type:"turn_complete"});assert.equal(h.run("utter.length"),0);
 await h.get("replayVoice").fire("click");assert.equal(h.run("utter[0].text"),"What matters most?");
 h.run("utter[0].onend()");
});

test("Verified missing details are visible until completed or explicitly skipped",async()=>{
 const h=harness({voice:true});await h.ready();h.get("acknowledge").checked=true;
 await h.get("startBtn").fire("click");const ws=h.createdSockets[0];ws.open();ws.receive({type:"ready"});
 ws.receive({type:"state",profile:{employment:"student"},pending_fields:["income","age"]});
 assert.match(h.get("pendingFields").textContent,/stipend, age/);
 ws.receive({type:"state",profile:{declined_fields:["age"]},pending_fields:[]});
 assert.equal(h.get("pendingFields").hidden,true);
 assert.match(h.get("profileBadge").textContent,/skips/);
});
