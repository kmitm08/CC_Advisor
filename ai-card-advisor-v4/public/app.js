const $=id=>document.getElementById(id);
const all=(selector)=>[...document.querySelectorAll(selector)];
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const rupee=n=>n==null?"—":new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:0}).format(n);
const pct=n=>new Intl.NumberFormat("en-IN",{style:"percent",maximumFractionDigits:1}).format(n);
const pretty=s=>String(s??"").replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());
const cats=["online","groceries","dining","travel","other","utility"], catNames={online:"Online",groceries:"Groceries",dining:"Dining",travel:"Travel",other:"Other",utility:"Utility"};
const palette=["#278a81","#6f9cad","#e2a76b","#526d98","#b7c4c7","#ae7ca2"];
let config=null, socket=null, audioCtx=null, stream=null, worklet=null, micNode=null, muted=false, active=false, ready=false, starting=false, startTime=0, endTime=0, timer=null, toastTimer=null, playCursor=0, nextAudioSources=new Set(), lastError="", currentMode="idle", messages=[], currentBubble={customer:null,agent:null}, log=[], profile={}, recommendation=null, calculation=null, routing=null, pending=null, lead=null, interruptedCount=0, voiceGeneration=0, sampleGeneration=0;
const wave=$("wave");
for(let i=0;i<41;i++){const bar=document.createElement("i");wave.append(bar);}
function animateWave(level=0, speaking=false){[...wave.children].forEach((bar,i)=>{const shape=Math.exp(-(((i-20)/11)**2));bar.style.height=`${3+shape*(6+(speaking?18:level*28))*(.35+.65*Math.abs(Math.sin(i*1.6+performance.now()/140)))}px`;bar.style.opacity=speaking?".95":".65";});}
animateWave();
function toast(msg){$("toast").textContent=msg;$("toast").classList.remove("hidden");clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").classList.add("hidden"),7000);}
function setTab(tab){all(".nav-item").forEach(b=>{const on=b.dataset.tab===tab;b.classList.toggle("active",on);b.setAttribute("aria-selected",String(on));});all(".tab-panel").forEach(p=>p.classList.toggle("hidden",p.id!==tab));}
all(".nav-item").forEach(b=>b.addEventListener("click",()=>setTab(b.dataset.tab)));
function status(label,headline,detail){$("voiceState").innerHTML="<i></i> "+esc(label);$("voiceHeadline").textContent=headline;$("voiceDetail").textContent=detail;}
function controls(){const busy=active||starting;$("startBtn").disabled=busy;$("endBtn").disabled=!busy;$("muteBtn").disabled=!ready;$("textInput").disabled=!ready;$("sendBtn").disabled=!ready;$("language").disabled=busy;all("[data-persona]").forEach(b=>b.disabled=busy);$("acknowledge").disabled=busy;$("muteBtn").textContent=muted?"🔇":"🎙";$("muteBtn").title=muted?"Unmute microphone":"Mute microphone";$("muteBtn").setAttribute("aria-label",$("muteBtn").title);document.querySelector(".voice-panel").classList.toggle("live",ready);}
function timeText(sec){return `${Math.floor(sec/60).toString().padStart(2,"0")}:${(sec%60).toString().padStart(2,"0")}`;}
function elapsed(){return startTime?Math.max(0,Math.floor(((endTime||Date.now())-startTime)/1000)):0;}
function updateTimer(){$("sessionTimer").textContent=timeText(elapsed());renderMetrics();}
function resetData(mode){currentMode=mode;messages=[];currentBubble={customer:null,agent:null};log=[];profile={};recommendation=null;calculation=null;routing=null;pending=null;lead=null;interruptedCount=0;startTime=0;endTime=0;lastError="";$("sampleNote").classList.toggle("hidden",mode!=="sample");renderAll();renderTranscript();updateTimer();}
function renderTranscript(){const box=$("transcript");box.replaceChildren();if(!messages.length){box.innerHTML='<div class="empty-transcript"><span>···</span><p>Your conversation will appear here.</p></div>';}else for(const m of messages){const item=document.createElement("div");item.className="message "+m.who;const name=document.createElement("small");name.textContent=m.who==="customer"?"You":"Mira · AI";const bubble=document.createElement("div");bubble.className="bubble";bubble.textContent=m.text;item.append(name,bubble);box.append(item);}box.scrollTop=box.scrollHeight;$("transcriptCount").textContent=messages.length+" messages";}
function transcript(who,text,finished){if(!text)return;const prev=currentBubble[who];if(prev!=null&&messages[prev])messages[prev].text+=text;else{currentBubble[who]=messages.length;messages.push({who,text});}if(finished)currentBubble[who]=null;renderTranscript();}
function cardArt(card){return `<div class="card-art ${esc(card.theme)}"><span class="card-brand">${esc(card.bank)}</span><span class="chip"></span><span class="art-number">ILLUSTRATIVE CARD</span><span class="art-name">${esc(card.name)}</span></div>`;}
function metricCell(label,value){return `<div class="metric-cell"><span>${esc(label)}</span><b>${esc(value)}</b></div>`;}
function sourceLinks(c){return c.sources.map(s=>`<a class="source-link" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)} ↗</a>`).join("");}
function calcResult(x){if(!x)return "";if(x.status!=="calculated")return `<p class="smallprint">${esc(x.note||x.message||"Enter the required qualifying amounts.")}</p>`;
 return `<div class="calc-result"><b>Illustrative annual reward: ${esc(x.annual_reward.toLocaleString("en-IN"))} ${esc(x.unit)}</b><div class="metric-grid">${metricCell("Monthly reward",x.monthly_reward.toLocaleString("en-IN"))}${metricCell("Joining fee before tax",rupee(x.joining_fee))}${metricCell("Renewal fee before tax",rupee(x.renewal_fee))}${metricCell("First-year net equivalent*",rupee(x.first_year_net_before_tax))}</div><p class="smallprint">${x.reward_cap_hit?"A reward cap applies. ":""}${esc(x.note)} *Reward units and cash are not always interchangeable.</p><a class="source-link" href="${esc(x.official_url)}" target="_blank" rel="noopener noreferrer">Official terms ↗</a></div>`;}
function requirementLabels(req={}){const labels=(req.must_have||[]).map(k=>config?.requirement_labels?.[k]||pretty(k));
  if(req.max_joining_fee!=null)labels.push("Joining fee ≤ "+rupee(req.max_joining_fee)+" before taxes");
  if(req.max_annual_fee!=null)labels.push("Annual fee ≤ "+rupee(req.max_annual_fee)+" before taxes");
  if(req.issuer)labels.push("Only "+req.issuer);
  if(req.product_id)labels.push("Only "+(config?.cards?.find(c=>c.id===req.product_id)?.name||pretty(req.product_id)));
  return labels;
}
function renderRecommendation(){const el=$("recommendation"),badge=$("matchBadge");
  if(routing?.sales_paused){badge.textContent="Sales paused";el.innerHTML='<div class="empty-card"><h3>No sales recommendation</h3><p>Mira will respect your choice. You can continue chatting or ask about a card whenever you wish.</p></div>';return;}
  if(recommendation?.status==="no_verified_match"){
    badge.textContent="No verified match";
    const labels=requirementLabels(recommendation.requirements), options=(recommendation.unverified_research_ids||[]).map(id=>recommendation.cards.find(r=>r.card.id===id)).filter(Boolean);
    el.innerHTML=`<div class="coverage-gap"><h3>No verified match for all confirmed needs</h3><p>We cannot verify every must-have in the current catalogue. That does not mean no suitable card exists elsewhere.</p><ul>${labels.map(v=>`<li>${esc(v)}</li>`).join("")}</ul><p>No alternative is represented as suitable unless all confirmed requirements can be verified.</p></div>${options.length?'<p class="compare-title">OPTIONAL ISSUER RESEARCH · NOT RECOMMENDATIONS</p>'+options.map(r=>`<div class="alt-match"><b>${esc(r.card.name)}</b><span>Some benefit requirements remain unverified.</span><a class="source-link" href="${esc(r.card.official_url)}" target="_blank" rel="noopener noreferrer">Official product terms ↗</a></div>`).join(""):""}`;
    return;
  }
  if(!recommendation||recommendation.status==="needs_information"){
    badge.textContent=Object.keys(profile).length?"Collecting details":"Awaiting profile";
    el.innerHTML='<div class="empty-card"><div class="card-placeholder"><span>✳ aster</span><span>REAL CARDS · 11 BANKS</span></div><h3>Let’s get to know you</h3><p>Tell Mira what benefits matter and where you spend. No personal information needed.</p></div>'+(calculation?calcResult(calculation):"");return;
  }
  const best=recommendation.cards.find(r=>r.card.id===recommendation.best_id);
  if(!best){badge.textContent="No suitable match";el.innerHTML='<div class="empty-card"><h3>No suitable card identified</h3><p>A new card may not be beneficial. Mira can discuss alternatives.</p></div>';return;}
  const c=best.card,alternatives=recommendation.cards.filter(r=>r.shortlisted&&r.card.id!==c.id).slice(0,3);
  badge.textContent=currentMode==="sample"?"Sample match":"Lifestyle match";
  el.innerHTML=`<div class="recommend-top">${cardArt(c)}<div class="recommend-info"><h3>${esc(c.name)}</h3><p>${esc(c.bank)} · ${esc(c.tag)}</p><p class="reward-copy">${esc(c.reward_summary)}</p></div></div><p class="fee-copy">${esc(c.fee_note)}</p><p class="smallprint">${esc(c.eligibility_note)} Not an approval.</p><div class="source-links">${sourceLinks(c)}</div>${best.requirement_checks?.length?`<div class="requirement-block"><b>Confirmed requirements</b><ul>${best.requirement_checks.map(x=>`<li>✓ ${esc(x.requirement)} · ${esc(x.evidence)}</li>`).join("")}</ul></div>`:""}<p class="compare-title">OTHER POSSIBLE MATCHES</p><div class="mini-compare">${alternatives.map(r=>`<div class="alt-match"><b>${esc(r.card.name)}</b><span>${esc(r.fit)}</span></div>`).join("")}</div><p class="smallprint">${esc(recommendation.note)}</p>${calculation?'<h4>Latest calculation</h4>'+calcResult(calculation):""}`;
}
function renderProfile(){const fields=[["Age",profile.age==null?"—":profile.age+" years"],["Monthly income",rupee(profile.income)],["Employment",profile.employment?pretty(profile.employment):"—"],["Preference",profile.preference?pretty(profile.preference):"—"]];
  $("profileGrid").innerHTML=fields.map(([k,v])=>`<div class="field"><small>${esc(k)}</small><b>${esc(v)}</b></div>`).join("");
  const labels=requirementLabels(profile.requirements);$("requirementBlock").classList.toggle("hidden",!labels.length);
  $("requirementBlock").innerHTML=labels.length?`<b>Non-negotiable requirements</b><ul>${labels.map(v=>`<li>${esc(v)}</li>`).join("")}</ul>`:"";
  const spend=profile.spend||{},known=cats.filter(k=>spend[k]!=null),total=known.reduce((s,k)=>s+spend[k],0);
  $("profileBadge").textContent=known.length===cats.length&&profile.age!=null&&profile.income!=null&&profile.preference?"Profile complete":Object.keys(profile).length?"In progress":"Not started";
  $("spendBlock").innerHTML=`<div class="spend-total"><span>Monthly eligible spend ${known.length&&known.length<cats.length?"(partial)":""}</span><b>${known.length?rupee(total):"—"}</b></div>${known.length?'<div class="spend-bar" id="spendBar"></div><div class="spend-legend" id="spendLegend"></div>':""}`;
  if(known.length){for(const k of known){const i=cats.indexOf(k),piece=document.createElement("i");piece.style.width=(total?spend[k]/total*100:0)+"%";piece.style.background=palette[i];$("spendBar").append(piece);const item=document.createElement("span");item.textContent=catNames[k]+" "+rupee(spend[k]);const dot=document.createElement("i");dot.style.background=palette[i];item.prepend(dot);$("spendLegend").append(item);}}
}
function renderFollowup(){const panel=$("followupPanel"),el=$("followup");panel.classList.toggle("hidden",!pending&&!lead);
  if(lead){el.innerHTML=`<div class="followup-summary"><b>✓ Simulated ${esc(lead.kind)} confirmed</b><p>${esc(lead.alias)} · ${esc(lead.card_name)}${lead.preferred_slot?" · "+esc(pretty(lead.preferred_slot)):""}</p><p>Explicit consent recorded. No real bank request was sent.</p></div>`;return;}
  if(pending){el.innerHTML=`<b>Review your simulated ${esc(pending.kind)} request</b><p>Alias: ${esc(pending.alias)} · Card: ${esc(pending.card_name)}</p>${pending.preferred_slot?"<p>Preferred time: "+esc(pretty(pending.preferred_slot))+"</p>":""}<p>Confirm only if these fictional details are correct.</p><div class="followup-actions"><button class="primary-btn" id="confirmLead" ${ready?"":"disabled"}>Confirm simulation</button><button class="secondary-btn" id="declineLead" ${ready?"":"disabled"}>Cancel</button></div>`;
    $("confirmLead")?.addEventListener("click",()=>decide(true));$("declineLead")?.addEventListener("click",()=>decide(false));}
}
function decide(approved){if(socket?.readyState===WebSocket.OPEN&&ready){$("confirmLead").disabled=true;$("declineLead").disabled=true;socket.send(JSON.stringify({type:"decision",approved}));}}
function renderMetrics(){const calls=log.filter(e=>e.kind==="tool"),successful=calls.filter(e=>e.ok).length;const cells=[["Session mode",currentMode==="live"?"Live AI":currentMode==="sample"?"Sample":"Idle"],["Voice elapsed",timeText(elapsed())],["Tool calls",`${successful}/${calls.length}`],["Consent outcome",lead?"Confirmed":pending?"Pending":"—"]];$("metrics").innerHTML=cells.map(([l,v])=>`<div class="metric"><span>${esc(l)}</span><b>${esc(v)}</b></div>`).join("");}
function renderLog(){const el=$("toolLog");$("logCount").textContent=log.length+" events";if(!log.length){el.innerHTML='<div class="empty-transcript">Start a conversation or select a sample profile to see events.</div>';return;}
  const open=new Set([...el.querySelectorAll("details[open]")].map(d=>d.dataset.index));el.replaceChildren();
  [...log].reverse().forEach((e,i)=>{const details=document.createElement("details");details.dataset.index=String(log.length-1-i);details.open=open.has(details.dataset.index);const summary=document.createElement("summary");summary.innerHTML=`<span class="${e.ok?"status-ok":"status-error"}">${e.ok?"✓":"!"}</span> <b>${esc(e.name)}</b>`;const meta=document.createElement("small");meta.textContent=new Date(e.time).toLocaleTimeString()+" · "+e.kind+(e.kind==="tool"?" · backend executed":"");const pre=document.createElement("pre");pre.textContent=JSON.stringify(e.result,null,2);details.append(summary,meta,pre);el.append(details);});}
function renderComparison(){const el=$("evalComparison");if(!recommendation?.cards?.length){el.innerHTML='<p class="placeholder">Share preferences or spending to see a shortlist.</p>';return;}
 el.innerHTML=`<table class="comparison-table"><thead><tr><th>Card</th><th>Fit</th><th>Published fees</th><th>Eligibility</th><th>Official page</th></tr></thead><tbody>${recommendation.cards.map(r=>`<tr class="${r.card.id===recommendation.best_id?"best":""}"><td>${esc(r.card.name)}</td><td>${esc(r.shortlisted?r.fit:(r.requirement_checks||[]).filter(x=>x.status!=="matched").map(x=>x.requirement+" ("+x.status+")").join("; ")||"Excluded from shortlist")}</td><td>${esc(r.card.fee_note)}</td><td>${r.eligibility.status==="not_eligible"?"Outside published criteria":"Issuer check required"}</td><td><a class="source-link" href="${esc(r.card.official_url)}" target="_blank" rel="noopener noreferrer">Terms ↗</a></td></tr>`).join("")}</tbody></table><p class="smallprint">${esc(recommendation.note)}</p>${calculation?calcResult(calculation):""}`;}
function renderRouting(){const badge=$("intentBadge"),el=$("routingDetails");if(!routing){badge.textContent="Awaiting input";el.innerHTML='<p class="placeholder">Start a live conversation to observe intent changes.</p>';return;}
 badge.textContent=routing.label;
 el.innerHTML=`<div class="routing-grid"><div class="field"><small>Conversation intent</small><b>${esc(routing.label)}</b></div><div class="field"><small>Sales status</small><b>${routing.sales_paused?"Paused by customer":"Available on request"}</b></div><div class="field"><small>Consecutive off-topic turns</small><b>${routing.off_topic_streak}</b></div><div class="field"><small>Live external data</small><b>Not connected</b></div></div><p class="smallprint">${esc(routing.guidance)}</p><p class="smallprint">${esc(routing.redirect_note)}</p>`;
}
function renderAll(){renderRecommendation();renderProfile();renderFollowup();renderMetrics();renderLog();renderComparison();renderRouting();}
function eventLog(name,result,kind="event",ok=true){log.push({time:Date.now(),name,result,kind,ok});renderLog();renderMetrics();}
function toB64(bytes){let s="";const arr=new Uint8Array(bytes);for(let i=0;i<arr.length;i++)s+=String.fromCharCode(arr[i]);return btoa(s);}
function stopAudio(){for(const source of nextAudioSources){try{source.stop();}catch{}}nextAudioSources.clear();playCursor=audioCtx?.currentTime||0;animateWave();}
function playAudio(b64,mime){if(!audioCtx||audioCtx.state==="closed")return;let data;try{data=atob(b64);}catch{return;}if(data.length<2||data.length%2)return;const rate=Number(/rate=(\d+)/.exec(mime||"")?.[1]||24000);if(rate<8000||rate>96000)return;
  const count=Math.floor(data.length/2),buf=audioCtx.createBuffer(1,count,rate),arr=buf.getChannelData(0);
  for(let i=0;i<count;i++){let v=data.charCodeAt(i*2)|(data.charCodeAt(i*2+1)<<8);if(v>=32768)v-=65536;arr[i]=v/32768;}
  const src=audioCtx.createBufferSource();src.buffer=buf;src.connect(audioCtx.destination);
  playCursor=Math.max(audioCtx.currentTime+.035,playCursor);src.start(playCursor);playCursor+=buf.duration;nextAudioSources.add(src);
  status("Speaking","Mira is speaking","You can interrupt at any time.");animateWave(0,true);
  src.onended=()=>{nextAudioSources.delete(src);src.disconnect();if(!nextAudioSources.size&&ready)status("Listening","I'm listening…","Speak naturally or type a question.");};
}
async function cleanup({notify=false,keepStatus=false}={}){voiceGeneration++;const old=socket;socket=null;active=false;starting=false;ready=false;muted=false;if(startTime&&!endTime)endTime=Date.now();clearInterval(timer);timer=null;stopAudio();if(worklet){worklet.port.onmessage=null;worklet.disconnect();worklet=null;}if(micNode){micNode.disconnect();micNode=null;}if(stream){stream.getTracks().forEach(t=>t.stop());stream=null;}if(audioCtx){const oldCtx=audioCtx;audioCtx=null;try{await oldCtx.close();}catch{}}if(old&&old.readyState===WebSocket.OPEN){try{old.send(JSON.stringify({type:"stop"}));old.close();}catch{}}else if(old&&old.readyState===WebSocket.CONNECTING)old.close();pending=null;controls();renderFollowup();updateTimer();if(!keepStatus)status("Ready","Conversation ended","Review your recommendation or start another session.");if(notify)toast("Conversation ended. Your summary is available in Evaluator.");}
async function startVoice(){
  if(active||starting)return;
  if(!$("acknowledge").checked){toast("Please acknowledge the demo notice first.");$("acknowledge").focus();return;}
  if(!config?.voice_configured){toast("Live voice is not configured on this server. Use a sample profile until the API key is set.");return;}
  if(!navigator.mediaDevices?.getUserMedia||!window.AudioContext){toast("Use a supported browser over HTTPS or localhost with microphone access.");return;}
  sampleGeneration++;const generation=++voiceGeneration;resetData("live");starting=true;controls();status("Connecting","Connecting to Gemini…","Allow microphone access when prompted.");
  try{
    const ctx=new AudioContext();audioCtx=ctx;await ctx.resume();
    if(generation!==voiceGeneration||!starting)return;
    const micStream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true},video:false});
    if(generation!==voiceGeneration||!starting){micStream.getTracks().forEach(t=>t.stop());return;}
    stream=micStream;await ctx.audioWorklet.addModule("/assets/pcm-worklet.js");
    if(generation!==voiceGeneration||!starting)return;
    micNode=ctx.createMediaStreamSource(micStream);worklet=new AudioWorkletNode(ctx,"pcm-stream",{numberOfInputs:1,numberOfOutputs:1,outputChannelCount:[1]});micNode.connect(worklet);worklet.connect(ctx.destination);
    const url=new URL("/ws",location.href);url.protocol=location.protocol==="https:"?"wss:":"ws:";const ws=new WebSocket(url);socket=ws;
    worklet.port.onmessage=e=>{if(socket!==ws||!ready||muted||ws.readyState!==WebSocket.OPEN)return;if(ws.bufferedAmount>250000)return;ws.send(JSON.stringify({type:"audio",data:toB64(e.data.pcm)}));if(!nextAudioSources.size)animateWave(e.data.level);};
    ws.onopen=()=>{if(socket===ws)ws.send(JSON.stringify({type:"start",demo_consent:true,language:$("language").value}));};
    ws.onmessage=e=>{if(socket!==ws)return;let d;try{d=JSON.parse(e.data);}catch{return;}
      switch(d.type){
        case "ready":starting=false;active=true;ready=true;startTime=Date.now();endTime=0;timer=setInterval(updateTimer,1000);controls();status("Listening","I'm listening…","Live Gemini audio connected.");eventLog("live_session_started",{model:d.model,max_seconds:d.max_seconds});break;
        case "transcript":transcript(d.who,d.text,d.finished);break;
        case "audio":playAudio(d.data,d.mime);break;
        case "interrupted":stopAudio();interruptedCount++;currentBubble.agent=null;status("Listening","I'm listening…","Mira's playback was interrupted.");break;
        case "turn_complete":currentBubble={customer:null,agent:null};if(!nextAudioSources.size&&ready)status("Listening","I'm listening…","Speak naturally or type a question.");break;
        case "state":profile=d.profile||{};recommendation=d.recommendation;calculation=d.calculation;routing=d.routing;pending=d.pending;lead=d.lead;renderAll();break;
        case "tool":eventLog(d.name,d.result,"tool",d.ok);break;
        case "decision":eventLog("consent_decision",d.result,"event",true);toast(d.result?.consent?"Simulated request confirmed.":"Simulated request cancelled.");break;
        case "notice":toast(d.message);break;
        case "error":lastError=d.message;eventLog("connection_notice",{message:d.message},"event",false);toast(d.message);break;
      }
    };
    ws.onerror=()=>{if(socket===ws){lastError=lastError||"Unable to connect to the voice service.";toast(lastError);}};
    ws.onclose=()=>{if(socket===ws){const error=lastError;cleanup({keepStatus:!!error});if(error)status("Unavailable","Voice connection unavailable",error);}};
    setTimeout(()=>{if(socket===ws&&starting){lastError="The voice service did not initialize. Check quota, key or connectivity.";toast(lastError);cleanup({keepStatus:true});status("Unavailable","Connection timed out",lastError);}},25000);
  }catch(err){if(generation!==voiceGeneration)return;lastError=err?.name==="NotAllowedError"?"Microphone permission was denied. Allow access in browser settings.":"Unable to initialize microphone or audio. Try Chrome or Edge over HTTPS.";toast(lastError);await cleanup({keepStatus:true});status("Unavailable","Could not start voice",lastError);}
}
$("startBtn").addEventListener("click",startVoice);$("endBtn").addEventListener("click",()=>cleanup({notify:true}));$("muteBtn").addEventListener("click",()=>{if(!ready)return;muted=!muted;worklet?.port.postMessage({enabled:!muted});stream?.getAudioTracks().forEach(t=>t.enabled=!muted);if(muted&&socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify({type:"audio_end"}));controls();toast(muted?"Microphone muted.":"Microphone active.");});
$("textForm").addEventListener("submit",e=>{e.preventDefault();const text=$("textInput").value.trim();if(text&&ready&&socket?.readyState===WebSocket.OPEN){socket.send(JSON.stringify({type:"text",text}));$("textInput").value="";}});
all("[data-persona]").forEach(b=>b.addEventListener("click",async()=>{if(active||starting)return;const generation=++sampleGeneration;try{const r=await fetch("/api/preview/"+b.dataset.persona);if(!r.ok)throw new Error("Sample failed");const data=await r.json();if(generation!==sampleGeneration||active||starting)return;resetData("sample");profile=data.profile;recommendation=data.recommendation;eventLog("sample_profile_loaded",profile,"sample");eventLog("sample_matching",recommendation,"sample");renderAll();status("Sample mode",recommendation.status==="no_verified_match"?"No verified match":"Sample recommendation ready","Deterministic preview — no voice or AI request.");toast("Sample profile evaluated. Open Evaluator to inspect the matching logic.");}catch{toast("Could not load the sample.");}}));
$("downloadBtn").addEventListener("click",()=>{const result={prototype:"Aster Card Advisor",mode:currentMode,model:config?.model,voice_seconds:elapsed(),interruptions:interruptedCount,profile,recommendation,calculation,routing,simulated_lead:lead,events:log,notice:"Session-only fictional data and simulated requests. No real bank action. Raw audio and transcripts not included."};const blob=new Blob([JSON.stringify(result,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="aster-session-summary.json";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);});
function renderFaq(){if(!config)return;const query=$("faqSearch").value.toLowerCase().trim(), group=$("faqCategory").value;
 const rows=config.faq.filter(f=>(!group||f.group===group)&&(!query||[f.question,f.answer,...f.keywords].join(" ").toLowerCase().includes(query)));
 $("faqCount").textContent=rows.length+" of "+config.faq.length;
 $("faqList").innerHTML=rows.map(f=>`<details><summary>${esc(f.question)}</summary><p>${esc(f.answer)}</p>${f.card_id?sourceLinks(config.cards.find(c=>c.id===f.card_id)):""}</details>`).join("")||'<p class="smallprint">No match. Try a shorter search or another topic.</p>';
}
function renderProducts(){if(!config)return;$("sourceDate").textContent="Checked "+config.as_of;
 $("productGrid").innerHTML=config.cards.map(c=>`<article class="panel product-card">${cardArt(c)}<h3>${esc(c.name)}</h3><p class="bank-label">${esc(c.bank)} · ${esc(c.tag)}</p><p class="reward-copy">${esc(c.reward_summary)}</p><p class="fee-copy">${esc(c.fee_note)}</p><ul class="product-features">${c.features.map(f=>`<li>${esc(f)}</li>`).join("")}</ul><details><summary>Eligibility & important exceptions</summary><p>${esc(c.eligibility_note)}</p><ul class="product-features">${c.caveats.map(f=>`<li>${esc(f)}</li>`).join("")}</ul></details><div class="source-links">${sourceLinks(c)}</div><p class="smallprint">Snapshot · ${esc(config.as_of)}</p></article>`).join("");
 $("faqCategory").innerHTML='<option value="">All topics</option>'+[...new Set(config.faq.map(f=>f.group))].map(g=>`<option>${esc(g)}</option>`).join("");
 renderFaq();
 $("calculatorForm").innerHTML=`<label for="calcCard">Card</label><select id="calcCard">${config.cards.filter(c=>c.calculator).map(c=>`<option value="${esc(c.id)}">${esc(c.name)}</option>`).join("")}</select><form id="calcInputs"></form>`;
 let calcGeneration=0;function fields(){calcGeneration++;const c=config.cards.find(c=>c.id===$("calcCard").value);$("calculatorOutput").innerHTML="";$("calcInputs").innerHTML=Object.entries(c.calculator.buckets).map(([k,b])=>`<label>${esc(b.label)} (₹/month)<input type="number" name="${esc(k)}" min="0" max="10000000" step="0.01" required placeholder="Enter 0 if none"></label>`).join("")+(c.calculator.requires_prime?'<label>Amazon Prime<select name="prime" required><option value="">Choose</option><option value="yes">Yes</option><option value="no">No</option></select></label>':"")+'<label>Confirmed eligible annual waiver spend (optional)<input name="waiver" type="number" min="0" max="120000000" step="0.01" placeholder="Leave blank if unknown"></label><button type="submit" class="primary-btn">Calculate</button>';}
 fields();$("calcCard").addEventListener("change",fields);
 $("calcInputs").addEventListener("submit",async e=>{e.preventDefault();const generation=++calcGeneration,c=config.cards.find(c=>c.id===$("calcCard").value),data=new FormData(e.target),buckets=Object.fromEntries(Object.keys(c.calculator.buckets).map(k=>[k,Number(data.get(k))]));const body={card_id:c.id,buckets};if(c.calculator.requires_prime)body.prime=data.get("prime")==="yes";if(data.get("waiver")!=="")body.qualified_annual_spend=Number(data.get("waiver"));try{const r=await fetch("/api/calculate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});const result=await r.json();if(generation===calcGeneration)$("calculatorOutput").innerHTML=calcResult(result);}catch{if(generation===calcGeneration)$("calculatorOutput").textContent="Calculation unavailable. Please retry."; }});}
$("faqSearch").addEventListener("input",renderFaq);$("faqCategory").addEventListener("change",renderFaq);
async function init(){renderAll();controls();try{const r=await fetch("/api/catalogue");if(!r.ok)throw new Error();config=await r.json();$("modelLabel").textContent=config.voice_configured?"Configured · test live":"API key not configured";$("modelDot").classList.toggle("online",config.voice_configured);renderProducts();if(!config.voice_configured)status("Demo ready","Start your conversation","Live voice needs a server API key. Sample profiles work now.");}catch{$("modelLabel").textContent="Backend unavailable";toast("Unable to load the product catalogue.");}}
init();
window.addEventListener("pagehide",()=>{if(socket&&socket.readyState===WebSocket.OPEN)socket.close();stream?.getTracks().forEach(t=>t.stop());});
