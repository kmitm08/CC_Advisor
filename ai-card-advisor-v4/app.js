const $=id=>document.getElementById(id);
const all=(selector)=>[...document.querySelectorAll(selector)];
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const rupee=n=>n==null?"—":new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:0}).format(n);
const pct=n=>new Intl.NumberFormat("en-IN",{style:"percent",maximumFractionDigits:1}).format(n);
const pretty=s=>String(s??"").replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());
const cats=["online","groceries","dining","travel","other","utility"], catNames={online:"Online",groceries:"Groceries",dining:"Dining",travel:"Travel",other:"Other",utility:"Utility"};
const palette=["#278a81","#6f9cad","#e2a76b","#526d98","#b7c4c7","#ae7ca2"];
let config=null, socket=null, audioCtx=null, stream=null, worklet=null, micNode=null, muted=false, active=false, ready=false, starting=false, startTime=0, endTime=0, timer=null, toastTimer=null, playCursor=0, nextAudioSources=new Set(), lastError="", currentMode="idle", messages=[], currentBubble={customer:null,agent:null}, log=[], profile={}, recommendation=null, calculation=null, routing=null, pending=null, lead=null, leads=[], interruptedCount=0, voiceGeneration=0, sampleGeneration=0, handoff=null, latestAnswer=null, endRequested=false, endingAfterDecision=false, selectedPersona=null, followupDraft=null, fallbackMode=false, submittingFollowup=false;
// Explicit speech turns: 120 ms sustained speech starts a turn, 1 s
// silence ends it. Echo/playback is never fed back as a new user utterance.
let conversationLanguage="Auto", awaitingReply=false, micSpeechActive=false, speechFrames=0, quietFrames=0, turnFrames=0, preRoll=[], noiseFloor=.003, micCooldownUntil=0, synthSpeaking=false, synthGeneration=0;
const wave=$("wave");
for(let i=0;i<41;i++){const bar=document.createElement("i");wave.append(bar);}
function animateWave(level=0, speaking=false){[...wave.children].forEach((bar,i)=>{const shape=Math.exp(-(((i-20)/11)**2));bar.style.height=`${3+shape*(6+(speaking?18:level*28))*(.35+.65*Math.abs(Math.sin(i*1.6+performance.now()/140)))}px`;bar.style.opacity=speaking?".95":".65";});}
animateWave();
function toast(msg){$("toast").textContent=msg;$("toast").classList.remove("hidden");clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").classList.add("hidden"),7000);}
function setTab(tab){all(".nav-item").forEach(b=>{const on=b.dataset.tab===tab;b.classList.toggle("active",on);b.setAttribute("aria-selected",String(on));});all(".tab-panel").forEach(p=>p.classList.toggle("hidden",p.id!==tab));}
all(".nav-item").forEach(b=>b.addEventListener("click",()=>setTab(b.dataset.tab)));
function status(label,headline,detail){$("voiceState").innerHTML="<i></i> "+esc(label);$("voiceHeadline").textContent=headline;$("voiceDetail").textContent=detail;}
let remainingFields=null, playback=null;
const fieldLabels={name:"first name",need:"card preference",employment:"occupation",age:"age",income:"monthly income",lounge_scope:"lounge location",travel_focus:"travel priority"};
function showOutstanding(){
 const label=$("pendingFields");
 label.hidden=!remainingFields?.length||!!routing?.sales_paused||!!pending||!!lead;
 if(!remainingFields)return;
 const names=remainingFields.map(k=>k==="income"&&profile.employment==="student"?"stipend":fieldLabels[k]||pretty(k));
 label.textContent="Still to ask about · "+names.join(", ");
 $("profileBadge").textContent=names.length?"In progress":profile.declined_fields?.length?"Ready with skips":"Profile complete";
}
function beginPlayback(text,locale,native=false){
 playback={text,lang:locale,frames:[],native,audible:false};
 $("replayVoice").classList.add("hidden");
}
function refreshReplay(){
 const b=$("replayVoice");
 b.classList.toggle("hidden",!playback?.text||!ready||closingCall);
 b.disabled=!!(callPaused||micSpeechActive||awaitingReply||synthSpeaking||nextAudioSources.size);
 b.textContent=playback?.audible?"Replay reply":"Read aloud on device";
}
let callPaused=false,closingCall=false,heldEvents=[];
function controls(){refreshReplay();const busy=active||starting;
 $("callPanel").classList.toggle("in-call",busy);
 $("pauseCall").classList.toggle("hidden",!ready||closingCall);
 $("pauseCall").textContent=callPaused?"Resume":"Pause";
 $("pauseCall").setAttribute("aria-pressed",String(callPaused));
 $("muteBtn").classList.toggle("hidden",!stream);
 $("callGuide").textContent=callPaused?"Call paused. Choose Resume to continue or End call to finish.":closingCall?"Ending the call…":"Speak naturally. I’ll detect pauses automatically. Say “I’m done” or “मुझे और मदद नहीं चाहिए” to end.";
 $("voiceBackup").disabled=busy;$("startName").hidden=busy;$("firstName").disabled=busy;$("startBtn").disabled=busy;$("textStartBtn").disabled=busy;$("endBtn").disabled=!busy;$("muteBtn").disabled=!ready||!stream||callPaused||closingCall;$("textInput").disabled=!ready||awaitingReply||callPaused||closingCall;$("sendBtn").disabled=!ready||awaitingReply||callPaused||closingCall;const turnBtn=$("turnActionBtn");if(turnBtn){const playback=nextAudioSources.size>0||synthSpeaking;const show=ready&&!callPaused&&!closingCall&&(playback||micSpeechActive||(!awaitingReply&&stream&&!muted));turnBtn.classList.toggle("hidden",!show);turnBtn.classList.toggle("manual-help",!playback);turnBtn.disabled=!show;turnBtn.textContent=playback?"Interrupt Mira":micSpeechActive?"Finish speaking":"Tap to speak";}$("language").disabled=callPaused||closingCall||starting||awaitingReply||micSpeechActive;all("[data-persona]").forEach(b=>b.disabled=busy);$("acknowledge").disabled=busy;$("muteBtn").textContent=muted?"🔇":"🎙";$("muteBtn").title=muted?"Unmute microphone":"Mute microphone";$("muteBtn").setAttribute("aria-label",$("muteBtn").title);document.querySelector(".voice-panel").classList.toggle("live",ready);}
function timeText(sec){return `${Math.floor(sec/60).toString().padStart(2,"0")}:${(sec%60).toString().padStart(2,"0")}`;}
function elapsed(){return startTime?Math.max(0,Math.floor(((endTime||Date.now())-startTime)/1000)):0;}
let listenSince=0,idlePaused=false,endedAt=0;
function checkSilence(){
 if(callPaused||closingCall||!ready||!stream||muted||micSpeechActive||awaitingReply||nextAudioSources.size||synthSpeaking||pending||idlePaused||$("textInput").value.trim()||socket?.readyState!==WebSocket.OPEN){listenSince=Date.now();return;}
 if(listenSince && Date.now()-listenSince>=10000){
    awaitingReply=true;listenSince=0;socket.send(JSON.stringify({type:"idle"}));controls();
 }
}
function updateTimer(){checkSilence();$("sessionTimer").textContent=timeText(elapsed());renderMetrics();}
function resetData(mode){remainingFields=null;playback=null;listenSince=0;idlePaused=false;noiseFloor=.003;awaitingReply=false;resetSpeechGate();currentMode=mode;messages=[];currentBubble={customer:null,agent:null};log=[];profile={};recommendation=null;calculation=null;routing=null;pending=null;lead=null;leads=[];handoff=null;latestAnswer=null;endRequested=false;endingAfterDecision=false;selectedPersona=null;followupDraft=null;fallbackMode=false;submittingFollowup=false;if($("leadAlias"))$("leadAlias").value="";if($("leadKind"))$("leadKind").value="callback";interruptedCount=0;startTime=0;endTime=0;lastError="";$("sampleNote").classList.toggle("hidden",mode!=="sample");renderAll();renderTranscript();updateTimer();}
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
    el.innerHTML=`<div class="coverage-gap"><h3>No verified match for all confirmed needs</h3><p>We cannot verify every must-have in the current catalogue. That does not mean no suitable card exists elsewhere.</p><ul>${labels.map(v=>`<li>${esc(v)}</li>`).join("")}</ul><p>Mira can arrange a simulated specialist callback without requiring a card selection.</p></div>${options.length?'<p class="compare-title">OPTIONAL ISSUER RESEARCH · NOT RECOMMENDATIONS</p>'+options.map(r=>`<div class="alt-match"><b>${esc(r.card.name)}</b><span>Some benefit requirements remain unverified.</span><a class="source-link" href="${esc(r.card.official_url)}" target="_blank" rel="noopener noreferrer">Official product terms ↗</a></div>`).join(""):""}`;
    return;
  }
  if(!recommendation||recommendation.status==="needs_information"){
    badge.textContent=Object.keys(profile).length?"Collecting details":"Awaiting profile";
    el.innerHTML='<div class="empty-card"><div class="card-placeholder"><span>✳ aster</span><span>REAL CARDS · VERIFIED SOURCES</span></div><h3>Let’s get to know you</h3><p>Tell Mira what benefits matter and where you spend. Share your card preferences and approximate income to find a suitable match.</p></div>'+(calculation?calcResult(calculation):"");return;
  }
  const best=recommendation.cards.find(r=>r.card.id===recommendation.best_id);
  if(!best){badge.textContent="No suitable match";el.innerHTML='<div class="empty-card"><h3>No suitable card identified</h3><p>A new card may not be beneficial. Mira can discuss alternatives.</p></div>';return;}
  const c=best.card,alternatives=recommendation.cards.filter(r=>r.shortlisted&&r.card.id!==c.id).slice(0,3);
  badge.textContent=c.availability==="invitation_only"?"Benefit fit · invitation only":currentMode==="sample"?"Sample match":"Lifestyle match";
  el.innerHTML=`<div class="recommend-top">${cardArt(c)}<div class="recommend-info"><h3>${esc(c.name)}</h3><p>${esc(c.bank)} · ${esc(c.tag)}</p><p class="reward-copy">${esc(c.reward_summary)}</p></div></div><p class="fee-copy">${esc(c.fee_note)}</p><p class="smallprint">${esc(c.eligibility_note)} Not an approval.</p><p class="smallprint">${esc(c.availability_note||"")}</p><div class="source-links">${sourceLinks(c)}</div>${best.requirement_checks?.length?`<div class="requirement-block"><b>Confirmed requirements</b><ul>${best.requirement_checks.map(x=>`<li>✓ ${esc(x.requirement)} · ${esc(x.evidence)}</li>`).join("")}</ul></div>`:""}<p class="compare-title">OTHER POSSIBLE MATCHES</p><div class="mini-compare">${alternatives.map(r=>`<div class="alt-match"><b>${esc(r.card.name)}</b><span>${esc(r.fit)}${r.card.availability==="invitation_only"?" · invitation only":""}</span></div>`).join("")}</div><p class="smallprint">${esc(recommendation.note)}</p>${calculation?'<h4>Latest calculation</h4>'+calcResult(calculation):""}`;
}
function renderProfile(){const fields=[["First name",profile.name||"—"],["Age",profile.age_range?profile.age_range.join("–")+" years (approx.)":profile.age==null?"—":profile.age+" years"],profile.employment==="student"?["Monthly stipend",profile.stipend==="no"?"None":profile.stipend==="declined"?"Not shared":rupee(profile.stipend_amount)]:["Monthly income",profile.income_declined?"Not shared":rupee(profile.income)],["Employment",profile.employment?pretty(profile.employment):"—"],["Preference",profile.preference?pretty(profile.preference):"—"],["Spending focus",profile.focus?.length?profile.focus.map(pretty).join(", "):"—"]];
  $("profileGrid").innerHTML=fields.map(([k,v])=>`<div class="field"><small>${esc(k)}</small><b>${esc(v)}</b></div>`).join("");
  const labels=requirementLabels(profile.requirements);$("requirementBlock").classList.toggle("hidden",!labels.length);
  $("requirementBlock").innerHTML=labels.length?`<b>Non-negotiable requirements</b><ul>${labels.map(v=>`<li>${esc(v)}</li>`).join("")}</ul>`:"";
  const spend=profile.spend||{},known=cats.filter(k=>spend[k]!=null),total=known.reduce((s,k)=>s+spend[k],0);
  $("profileBadge").textContent=["name","employment","age","income","need"].every(k=> (profile.declined_fields||[]).includes(k)||(k==="need"?!!profile.preference:k==="income"?profile.income!=null||profile.income_declined:k==="age"?profile.age!=null||profile.age_range?.length:profile[k]!=null))?"Profile complete":Object.keys(profile).length?"In progress":"Not started";
  showOutstanding();
  $("spendBlock").innerHTML=`<div class="spend-total"><span>Monthly eligible spend ${known.length&&known.length<cats.length?"(partial)":""}</span><b>${known.length?rupee(total):"—"}</b></div>${known.length?'<div class="spend-bar" id="spendBar"></div><div class="spend-legend" id="spendLegend"></div>':""}`;
  if(known.length){for(const k of known){const i=cats.indexOf(k),piece=document.createElement("i");piece.style.width=(total?spend[k]/total*100:0)+"%";piece.style.background=palette[i];$("spendBar").append(piece);const item=document.createElement("span");item.textContent=catNames[k]+" "+rupee(spend[k]);const dot=document.createElement("i");dot.style.background=palette[i];item.prepend(dot);$("spendLegend").append(item);}}
}
function renderFollowup(){
  const panel=$("followupPanel"),el=$("followup");
  panel.classList.toggle("hidden",(!!routing?.sales_paused&&!lead)||!(pending||lead||handoff?.status==="offered"||handoff?.status==="pending"||recommendation?.best_id));
  if(lead&&!pending&&!(handoff?.status==="offered"&&lead.kind!=="callback")){el.innerHTML=(leads.length?leads:[lead]).map(item=>`<div class="followup-summary"><b>✓ Simulated ${esc(item.kind)} confirmed</b><p>${esc(item.name||item.alias)} · ${esc(item.card_name)}${item.preferred_slot?" · "+esc(pretty(item.preferred_slot)):""}</p><p>${esc(item.reason_label||"")} No real bank or executive was contacted.</p></div>`).join("");return;}
  if(pending){
    el.innerHTML=`<b>Review your simulated ${esc(pending.kind)} request</b><p>Name: ${esc(pending.name||pending.alias)} · ${esc(pending.card_name)}</p>${pending.preferred_slot?"<p>Preferred time: "+esc(pretty(pending.preferred_slot))+"</p>":""}<p>${esc(pending.reason_label||"")} Confirm only if these details are correct. No real request will be sent.</p><div class="followup-actions"><button class="primary-btn" id="confirmLead">Confirm simulation</button><button class="secondary-btn" id="declineLead">${endRequested?"Cancel and end":"Cancel"}</button></div>`;
    $("confirmLead")?.addEventListener("click",()=>decide(true));$("declineLead")?.addEventListener("click",()=>decide(false));return;
  }
  const required=handoff&&handoff.status==="offered";
  const priorAlias=followupDraft?.name||followupDraft?.alias||$("leadAlias")?.value||profile.name||"", priorSlot=followupDraft?.preferred_slot||$("leadSlot")?.value||"weekend";
  const best=recommendation?.cards?.find(r=>r.card.id===recommendation.best_id);
  const eligibleChoices=(recommendation?.cards||[]).filter(r=>r.shortlisted&&r.card.availability==="standard"&&r.card.product_type==="credit_card");
  const applicationAllowed=eligibleChoices.length>0&&(ready||currentMode==="sample");
  const priorCard=$("leadCard")?.value||followupDraft?.card_id||best?.card.id||eligibleChoices[0]?.card.id;
  const priorKind=$("leadKind")?.value;
  const kind=required||!applicationAllowed?"callback":priorKind==="application"?"application":"callback";
  el.innerHTML=`<div class="${required?"handoff-required":"handoff-neutral"}"><b>${required?"A human specialist can help":"Interested in a card or need more help?"}</b><p>${required?esc(handoff.reason_label)+" Let's prepare a simulated callback, even if we haven't selected a card.":"Prepare an application request or a specialist callback. No real contact details."}</p></div><form id="followupForm" class="followup-form"><label for="leadKind">Next step</label><select id="leadKind"><option value="callback">Executive callback</option>${applicationAllowed&&!required?'<option value="application">Start simulated application</option>':""}</select>${applicationAllowed&&!required?`<div id="leadCardWrap" class="${kind==="application"?"":"hidden"}"><label for="leadCard">Card for application</label><select id="leadCard">${eligibleChoices.map(r=>`<option value="${esc(r.card.id)}">${esc(r.card.name)}</option>`).join("")}</select></div>`:""}<label for="leadAlias">First name</label><input id="leadAlias" maxlength="40" placeholder="e.g. Sam" required><label for="leadSlot">Preferred callback window</label><select id="leadSlot"><option value="weekday_morning">Weekday morning</option><option value="weekday_afternoon">Weekday afternoon</option><option value="weekday_evening">Weekday evening</option><option value="weekend">Weekend</option></select><div class="followup-actions"><button type="submit" id="prepareLead" class="primary-btn"${submittingFollowup?" disabled":""}>Review request</button>${required||endRequested?'<button type="button" id="skipHandoff" class="secondary-btn">'+(endRequested?"End without callback":"No thanks")+'</button>':""}</div></form>`;
  $("leadKind").value=kind;$("leadAlias").value=priorAlias;$("leadSlot").value=priorSlot;
  if($("leadCard")&&eligibleChoices.some(r=>r.card.id===priorCard))$("leadCard").value=priorCard;
  $("leadKind").addEventListener("change",()=>{$("leadCardWrap")?.classList.toggle("hidden",$("leadKind").value!=="application");});
  $("leadAlias").addEventListener("input",()=>{if(followupDraft){followupDraft.alias=$("leadAlias").value;followupDraft.name=$("leadAlias").value;}});
  $("leadSlot").addEventListener("change",()=>{if(followupDraft)followupDraft.preferred_slot=$("leadSlot").value;});
  $("followupForm")?.addEventListener("submit",async e=>{
    e.preventDefault();if(submittingFollowup)return;
  if(!$("acknowledge").checked){toast("Please acknowledge the privacy notice.");$("acknowledge").focus();return;}
    const alias=$("leadAlias").value.trim(),kind=$("leadKind").value,slot=$("leadSlot").value;
    if(!/^\p{L}[\p{L}\p{M} .'’\-]{0,39}$/u.test(alias)){toast("Enter a first name, not contact details.");return;}
    const args={kind,name:alias,alias,preferred_slot:slot};
    if(kind==="application"){const selected=$("leadCard")?.value||best?.card.id;if(!eligibleChoices.some(r=>r.card.id===selected)){toast("Choose an eligible card for this simulated application.");return;}args.card_id=selected;delete args.preferred_slot;}
    else if(handoff?.card_id)args.card_id=handoff.card_id;
    else if(best&&!required)args.card_id=best.card.id;
    followupDraft=args;
    if(ready&&socket?.readyState===WebSocket.OPEN){submittingFollowup=true;$("prepareLead").disabled=true;socket.send(JSON.stringify({type:"request_followup",request:args}));return;}
    if(starting){toast("Wait until the live session connects, or end it first.");return;}
    submittingFollowup=true;$("prepareLead").disabled=true;
    try{
      const res=await fetch("/api/demo-followup",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({demo_consent:true,persona:selectedPersona,request:args,reason:handoff?.reason})});
      const result=await res.json();if(!res.ok)throw Error(result.message||"Could not prepare request.");
      pending=result;fallbackMode=true;eventLog("manual_followup_prepared",result,"sample");renderAll();
    }catch(err){toast(err.message||"Could not prepare request.");}finally{submittingFollowup=false;if($("prepareLead"))$("prepareLead").disabled=false;}
  });
  $("skipHandoff")?.addEventListener("click",()=>{
    if(handoff)handoff={...handoff,status:"declined"};
    if(ready&&socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify({type:"handoff_decline"}));
    eventLog("callback_declined",{consent:false});
    if(endRequested){endRequested=false;endingAfterDecision=false;cleanup({notify:true});}else renderAll();
  });
}
async function decide(approved){
  if(!pending)return;
  if(socket?.readyState===WebSocket.OPEN&&ready){
    endingAfterDecision=endRequested;
    $("confirmLead").disabled=true;$("declineLead").disabled=true;socket.send(JSON.stringify({type:"decision",approved}));return;
  }
  if(!fallbackMode){toast("Voice session ended. Please prepare the callback again.");pending=null;renderAll();return;}
  if(!approved){pending=null;if(handoff)handoff={...handoff,status:"declined"};eventLog("consent_decision",{status:"declined",consent:false});renderAll();if(endRequested){endRequested=false;return cleanup({notify:true});}return;}
  $("confirmLead").disabled=true;$("declineLead").disabled=true;
  try{
    const res=await fetch("/api/demo-followup",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({demo_consent:true,persona:selectedPersona,request:followupDraft,reason:handoff?.reason,confirm:true})});
    const result=await res.json();if(!res.ok)throw Error(result.message||"Could not confirm request.");
    lead=result;leads.push(result);pending=null;if(handoff)handoff={...handoff,status:"confirmed"};eventLog("consent_decision",result);renderAll();toast("Simulated request confirmed.");
  }catch(err){toast(err.message||"Could not confirm request.");if($("confirmLead"))$("confirmLead").disabled=false;if($("declineLead"))$("declineLead").disabled=false;}
}
function requestEnd(){
  pending=null;handoff=null;followupDraft=null;endRequested=false;endingAfterDecision=false;
  routing={...(routing||{}),sales_paused:true};
  return cleanup({notify:true});
}
function renderMetrics(){const calls=log.filter(e=>e.kind==="tool"),successful=calls.filter(e=>e.ok).length;const cells=[["Session mode",currentMode==="live"?"Live AI":currentMode==="sample"?"Sample":"Idle"],["Voice elapsed",timeText(elapsed())],["Tool calls",`${successful}/${calls.length}`],["Consent outcome",lead?"Confirmed":pending?"Pending":handoff?.status==="declined"?"Declined":handoff?.status==="offered"?"Callback offered":"—"]];$("metrics").innerHTML=cells.map(([l,v])=>`<div class="metric"><span>${esc(l)}</span><b>${esc(v)}</b></div>`).join("");}
function renderLog(){const el=$("toolLog");$("logCount").textContent=log.length+" events";if(!log.length){el.innerHTML='<div class="empty-transcript">Start a conversation or select a sample profile to see events.</div>';return;}
  const open=new Set([...el.querySelectorAll("details[open]")].map(d=>d.dataset.index));el.replaceChildren();
  [...log].reverse().forEach((e,i)=>{const details=document.createElement("details");details.dataset.index=String(log.length-1-i);details.open=open.has(details.dataset.index);const summary=document.createElement("summary");summary.innerHTML=`<span class="${e.ok?"status-ok":"status-error"}">${e.ok?"✓":"!"}</span> <b>${esc(e.name)}</b>`;const meta=document.createElement("small");meta.textContent=new Date(e.time).toLocaleTimeString()+" · "+e.kind+(e.kind==="tool"?" · backend executed":"");const pre=document.createElement("pre");pre.textContent=JSON.stringify(e.result,null,2);details.append(summary,meta,pre);el.append(details);});}
function renderComparison(){const el=$("evalComparison");if(!recommendation?.cards?.length){el.innerHTML='<p class="placeholder">Share preferences or spending to see a shortlist.</p>';return;}
 el.innerHTML=`<table class="comparison-table"><thead><tr><th>Card</th><th>Fit</th><th>Published fees</th><th>Eligibility</th><th>Official page</th></tr></thead><tbody>${recommendation.cards.map(r=>`<tr class="${r.card.id===recommendation.best_id?"best":""}"><td>${esc(r.card.name)}</td><td>${esc(r.shortlisted?r.fit:(r.requirement_checks||[]).filter(x=>x.status!=="matched").map(x=>x.requirement+" ("+x.status+")").join("; ")||"Excluded from shortlist")}</td><td>${esc(r.card.fee_note)}</td><td>${r.eligibility.status==="not_eligible"?"Outside published criteria":"Issuer check required"}</td><td><a class="source-link" href="${esc(r.card.official_url)}" target="_blank" rel="noopener noreferrer">Terms ↗</a></td></tr>`).join("")}</tbody></table><p class="smallprint">${esc(recommendation.note)}</p>${calculation?calcResult(calculation):""}`;}
function renderRouting(){const badge=$("intentBadge"),el=$("routingDetails");if(!routing){badge.textContent="Awaiting input";el.innerHTML='<p class="placeholder">Start a live conversation to observe intent changes.</p>';return;}
 badge.textContent=routing.label;
 el.innerHTML=`<div class="routing-grid"><div class="field"><small>Conversation intent</small><b>${esc(routing.label)}</b></div><div class="field"><small>Sales status</small><b>${routing.sales_paused?"Paused by customer":"Available on request"}</b></div><div class="field"><small>Consecutive off-topic turns</small><b>${routing.off_topic_streak}</b></div><div class="field"><small>Live external data</small><b>Not connected</b></div></div><p class="smallprint">${esc(routing.guidance)}</p><p class="smallprint">${esc(routing.redirect_note)}</p>`;
}
function renderAnswer(){
 const f=latestAnswer?.facts;
 const issuer=latestAnswer?.issuer_notice;
 $("answerPanel").classList.toggle("hidden",!f&&!issuer);
 if(issuer){$("answerFacts").innerHTML=`<b>Issuer information</b><p>${esc(issuer)}</p><a class="source-link" href="${esc(latestAnswer.official_url)}" target="_blank" rel="noopener noreferrer">Official issuer notice ↗</a>`;return;}
 if(!f){$("answerFacts").innerHTML="";return;}
 const details={fees:f.fee_note,rewards:f.reward_summary,eligibility:f.eligibility?.reasons?.join(" "),availability:f.availability_note,application:f.availability_note,forex:(f.features||[]).filter(x=>/forex|foreign.currency/i.test(x)).join(" "),lounge:(f.features||[]).filter(x=>/lounge|priority pass/i.test(x)).join(" "),exceptions:(f.caveats||[]).join(" "),benefits:f.reward_summary};
 $("answerFacts").innerHTML=`<b>${esc(f.name)} · ${esc(pretty(f.topic))}</b><p class="reward-copy">${esc(details[f.topic]||"The exact requested detail is not verified; see the known features below.")}</p><details><summary>Features, fees and important conditions</summary><p>${esc(f.fee_note)}</p><ul class="product-features">${(f.features||[]).map(x=>`<li>${esc(x)}</li>`).join("")}</ul><p>${esc(f.eligibility?.reasons?.join(" "))}</p><p class="smallprint">${esc(f.availability_note)}</p></details><div class="source-links">${(f.sources||[]).map(x=>`<a class="source-link" href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">${esc(x.title)} ↗</a>`).join("")}</div><p class="smallprint">Snapshot · ${esc(f.as_of)}</p>`;
}
function renderAll(){renderAnswer();renderRecommendation();renderProfile();renderFollowup();renderMetrics();renderLog();renderComparison();renderRouting();}
function eventLog(name,result,kind="event",ok=true){log.push({time:Date.now(),name,result,kind,ok});renderLog();renderMetrics();}
function toB64(bytes){let s="";const arr=new Uint8Array(bytes);for(let i=0;i<arr.length;i++)s+=String.fromCharCode(arr[i]);return btoa(s);}
function resetSpeechGate(){micSpeechActive=false;speechFrames=0;quietFrames=0;turnFrames=0;preRoll=[];}
function resumeListening(){
 if(closingCall&&!nextAudioSources.size&&!synthSpeaking){cleanup({notify:true});return;}
 if(callPaused||closingCall||!ready||awaitingReply||nextAudioSources.size||synthSpeaking)return;resetSpeechGate();micCooldownUntil=0;listenSince=Date.now();status("Listening","I'm listening…",conversationLanguage==="Auto"?"Speak naturally or type a question.":"Speak naturally or type a question. · "+conversationLanguage);controls();}
// Only use known, on-device voices. Never let the browser pick its default.
const deviceNames={
 "en-IN":/\b(heera|neerja|veena|raveena|aarti|aditi|samantha|zira|susan|hazel|aria|jenny|karen|moira|tessa|ava|allison|victoria|serena)\b/i,
 "hi-IN":/\b(kalpana|swara|lekha|aditi|madhurima)\b/i,
 "mr-IN":/\b(aarohi|arohi|shruti)\b/i
};
function localVoices(locale,manual=false){
 try{
  if((!manual&&!$("voiceBackup").checked)||!window.SpeechSynthesisUtterance||!locale)return [];
  // Only installed local voices. Prefer Mira's original curated list, then locale.
  const matches=window.speechSynthesis.getVoices().filter(v=>v.localService===true&&v.lang.toLowerCase().split(/[-_]/)[0]===locale.slice(0,2));
  const score=v=>(deviceNames[locale]?.test(v.name)?2:0)+(v.lang.toLowerCase()===locale.toLowerCase()?1:0);
  return matches.sort((a,b)=>score(b)-score(a));
 }catch{return []}
}
function deviceVoice(locale){return localVoices(locale)[0]||null;}
function readVerified(d,manual=false,attempt=0){
 const voice=d.allow_device&&localVoices(d.lang,manual)[attempt];
 if(!voice||!d.text||nextAudioSources.size||synthSpeaking)return false;
 const generation=++synthGeneration, startedAt=endedAt||Date.now();
 let timer,finished=false,started=false;
 function finish(result){
   if(finished||generation!==synthGeneration)return;
   if(callPaused&&result==="timeout"){timer=setTimeout(()=>finish("timeout"),4000);return;}
   finished=true;clearTimeout(timer);synthSpeaking=false;
   if(result==="timeout")window.speechSynthesis.cancel();
   eventLog("device_voice",{result,locale:voice.lang});
   if(result!=="ended"){
     if(!attempt&&!started&&readVerified(d,manual,1))return;
     toast("Audio unavailable. Tap Read aloud on device to try again.");
   }
   resumeListening();controls();
 }
 try{
   const u=new window.SpeechSynthesisUtterance(d.text);
   u.voice=voice;u.lang=voice.lang;u.rate=1.03;
   u.onstart=()=>{
     if(generation!==synthGeneration||finished)return;
     started=true;clearTimeout(timer);timer=setTimeout(()=>finish("timeout"),Math.min(90000,8000+120*d.text.length));
     eventLog("device_audio_start",{locale:voice.lang,ms:Date.now()-startedAt});
   };
   u.onend=()=>finish("ended");u.onerror=()=>finish("error");
   synthSpeaking=true;controls();status("Speaking","Mira is speaking","Using the device backup voice.");
   timer=setTimeout(()=>finish("timeout"),4000);
   window.speechSynthesis.speak(u);return true;
 }catch{finish("error");return synthSpeaking;}
}

function stopAudio(){synthGeneration++;synthSpeaking=false;try{window.speechSynthesis?.cancel();}catch{}for(const source of nextAudioSources){try{source.stop();}catch{}}nextAudioSources.clear();playCursor=audioCtx?.currentTime||0;animateWave();controls();}
function finishMicTurn(){
  if(!micSpeechActive)return;
  endedAt=Date.now();resetSpeechGate();
  if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify({type:"activity_end"}));
  awaitingReply=true;status("Thinking","Mira is finding the right answer…","One moment.");controls();
}
function micFrame(data){
  if(callPaused||closingCall||!ready||muted||socket?.readyState!==WebSocket.OPEN||awaitingReply||nextAudioSources.size||synthSpeaking||Date.now()<micCooldownUntil){return;}
  if(socket.bufferedAmount>250000)return;
  const level=Number(data.level)||0;
  const threshold=Math.max(.006,Math.min(.035,noiseFloor*2.1));
  const voiced=level>=threshold;
  if(!micSpeechActive){
    if(!voiced)noiseFloor=.98*noiseFloor+.02*Math.min(.02,level);
    preRoll.push(data.pcm);if(preRoll.length>8)preRoll.shift();
    speechFrames=voiced?speechFrames+1:Math.max(0,speechFrames-1);
    if(speechFrames>=3){
      micSpeechActive=true;turnFrames=preRoll.length;quietFrames=0;
      socket.send(JSON.stringify({type:"activity_start"}));
      for(const pcm of preRoll)socket.send(JSON.stringify({type:"audio",data:toB64(pcm)}));
      preRoll=[];status("Listening","Go ahead, I'm listening…","I’ll detect when you finish automatically.");controls();
    }
  }else{
    socket.send(JSON.stringify({type:"audio",data:toB64(data.pcm)}));
    turnFrames++;quietFrames=voiced?0:quietFrames+1;
    if(quietFrames>=(turnFrames<52?21:23)||turnFrames>=900)finishMicTurn();
  }
  animateWave(level);
}
function playAudio(b64,mime,remember=true){
 if(!audioCtx||audioCtx.state==="closed"){eventLog("audio_context_unavailable",{});return;}
 if(audioCtx.state!=="running"&&!callPaused){
   const ctx=audioCtx;
   ctx.resume().catch(()=>{if(ctx===audioCtx)toast("Audio paused by browser. Press Enable sound.");});
   $("enableSound").classList.remove("hidden");
   eventLog("audio_context_suspended",{state:ctx.state});
 }
 let data;try{data=atob(b64);}catch{return;}if(data.length<2||data.length%2)return;const rate=Number(/rate=(\d+)/.exec(mime||"")?.[1]||24000);if(rate<8000||rate>96000)return;
  const count=Math.floor(data.length/2),buf=audioCtx.createBuffer(1,count,rate),arr=buf.getChannelData(0);
  for(let i=0;i<count;i++){let v=data.charCodeAt(i*2)|(data.charCodeAt(i*2+1)<<8);if(v>=32768)v-=65536;arr[i]=v/32768;}
  if(remember&&playback){
    playback.frames.push({b64,mime});
    if(!playback.audible)playback.audible=arr.some(v=>Math.abs(v)>.0001);
  }
  const src=audioCtx.createBufferSource();src.buffer=buf;src.connect(audioCtx.destination);
  playCursor=Math.max(audioCtx.currentTime+.035,playCursor);src.start(playCursor);playCursor+=buf.duration;nextAudioSources.add(src);
  status("Speaking","Mira is speaking","Use Interrupt Mira if you need to speak.");animateWave(0,true);
  src.onended=()=>{nextAudioSources.delete(src);src.disconnect();resumeListening();};controls();
}
async function cleanup({notify=false,keepStatus=false}={}){playback=null;if(callPaused&&synthSpeaking){try{window.speechSynthesis?.resume?.();}catch{}}callPaused=false;closingCall=false;heldEvents=[];voiceGeneration++;const old=socket;socket=null;active=false;starting=false;ready=false;muted=false;awaitingReply=false;resetSpeechGate();if(startTime&&!endTime)endTime=Date.now();clearInterval(timer);timer=null;stopAudio();if(worklet){worklet.port.onmessage=null;worklet.disconnect();worklet=null;}if(micNode){micNode.disconnect();micNode=null;}if(stream){stream.getTracks().forEach(t=>t.stop());stream=null;}if(audioCtx){const oldCtx=audioCtx;audioCtx=null;try{oldCtx.close().catch(()=>{});}catch{}}if(old&&old.readyState===WebSocket.OPEN){try{old.send(JSON.stringify({type:"stop"}));old.close();}catch{}}else if(old&&old.readyState===WebSocket.CONNECTING)old.close();if(!fallbackMode&&pending){
 if(pending.kind==="callback"){
   followupDraft={kind:"callback",name:pending.name||pending.alias,alias:pending.name||pending.alias,preferred_slot:pending.preferred_slot,card_id:pending.card_id};
   handoff={status:"offered",reason:pending.reason||"customer_requested",reason_label:pending.reason_label||"Complete your specialist callback after the connection ended.",card_id:pending.card_id};
 }
 pending=null;endRequested=false;endingAfterDecision=false;
}submittingFollowup=false;controls();renderFollowup();updateTimer();if(!keepStatus)status("Ready","Conversation ended","Review your recommendation or start another session.");if(notify)toast("Conversation ended. Your summary is available in Evaluator.");}
async function startVoice(textOnly=false){
  if(active||starting)return;
  const firstName=$("firstName").value.normalize("NFC").trim();
  if(firstName&&!/^\p{L}[\p{L}\p{M} .’'-]{0,39}$/u.test(firstName)){
    $("firstName").setAttribute("aria-invalid","true");$("nameHint").textContent="Please use letters for your first name, or leave it blank.";$("firstName").focus();return;
  }
  if(!$("acknowledge").checked){toast("Please acknowledge the demo notice first.");$("acknowledge").focus();return;}
  if(!config?.voice_configured){toast("Live voice is not configured on this server. Use a sample profile until the API key is set.");return;}
  if(!textOnly&&(!navigator.mediaDevices?.getUserMedia||!window.AudioContext)){toast("Use a supported browser over HTTPS or localhost with microphone access.");return;}
  try{window.speechSynthesis?.getVoices();}catch{}
  sampleGeneration++;const generation=++voiceGeneration;resetData("live");conversationLanguage=$("language").value;starting=true;controls();status("Connecting","Connecting to Gemini…",textOnly?"You can type questions; Mira will respond.":"Allow microphone access when prompted.");
  try{
    let ctx=null;
    if(window.AudioContext){
      try{ctx=new AudioContext();audioCtx=ctx;if(textOnly){ctx.resume().catch(()=>{});}else{await ctx.resume();}}catch(err){if(!textOnly)throw err;}
    }
    if(generation!==voiceGeneration||!starting)return;
    if(!textOnly){
      const micStream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true},video:false});
      if(generation!==voiceGeneration||!starting){micStream.getTracks().forEach(t=>t.stop());return;}
      stream=micStream;await ctx.audioWorklet.addModule("/assets/pcm-worklet.js");
      if(generation!==voiceGeneration||!starting)return;
      micNode=ctx.createMediaStreamSource(micStream);worklet=new AudioWorkletNode(ctx,"pcm-stream",{numberOfInputs:1,numberOfOutputs:1,outputChannelCount:[1]});micNode.connect(worklet);worklet.connect(ctx.destination);
    }
    const url=new URL("/ws",location.href);url.protocol=location.protocol==="https:"?"wss:":"ws:";const ws=new WebSocket(url);socket=ws;
    if(worklet)worklet.port.onmessage=e=>{if(socket===ws)micFrame(e.data);};
    ws.onopen=()=>{if(socket===ws)ws.send(JSON.stringify({type:"start",demo_consent:true,manual_turns:true,prefer_native:true,device_speech:!!$("voiceBackup").checked,locales:Object.keys(deviceNames).filter(k=>deviceVoice(k)),first_name:firstName,language:$("language").value}));};
    ws.onmessage=e=>{if(socket!==ws)return;if(callPaused){heldEvents.push(e);return;}let d;try{d=JSON.parse(e.data);}catch{return;}
      switch(d.type){
        case "ready":$("firstName").value="";starting=false;active=true;ready=true;awaitingReply=true;startTime=Date.now();endTime=0;timer=setInterval(updateTimer,1000);controls();$("callPanel").scrollIntoView?.({block:"nearest"});status("Connected","Mira is joining…",textOnly?"Gemini connected without microphone.":"Please wait for the greeting.");eventLog("live_session_started",{model:d.model,max_seconds:d.max_seconds});break;
        case "transcript":
          if(d.who==="agent")beginPlayback(d.text,"en-IN",true);
          transcript(d.who,d.text,d.finished);break;
        case "verified_reply":beginPlayback(d.text,d.lang);transcript("agent",d.text,true);const backup=readVerified(d);if(!backup)toast("Audio unavailable. Tap Read aloud on device to retry with a local voice.");eventLog("verified_reply",{reason:d.reason,backup});break;
        case "audio":if(endedAt){eventLog("browser_first_audio",{ms:Date.now()-endedAt});endedAt=0;}playAudio(d.data,d.mime);break;
        case "interrupted":stopAudio();interruptedCount++;currentBubble.agent=null;break;
        case "turn_timing":
          if(playback&&d.locale&&!d.mode?.startsWith("device")&&d.mode!=="verified_text")playback.lang=d.locale;
          if(playback?.native&&!playback.audible&&d.mode!=="ignored_empty"){
            eventLog("silent_pcm",{frames:playback.frames.length});
            stopAudio();
            if(!readVerified({...playback,allow_device:true}))toast("Silent audio received. Try Read aloud on device.");
          }
          if(d.timeout&&d.mode==="verified_text")toast("Audio timed out. See the transcript.");conversationLanguage=d.language||conversationLanguage;eventLog("turn_latency",{language:d.language,mode:d.mode,diagnostic:d.diagnostic,timeout:!!d.timeout,provider_ms:d.provider_ms,render_ms:d.render_ms,first_audio_ms:d.first_audio_ms});break;
        case "language_changed":listenSince=Date.now();conversationLanguage=d.language||"Auto";toast("Language: "+conversationLanguage+". Continue speaking; your profile is retained.");break;
        case "idle_cancelled":awaitingReply=false;idlePaused=true;resumeListening();controls();break;
        case "turn_complete":
          if(d.end_call){
            closingCall=true;idlePaused=true;awaitingReply=true;resetSpeechGate();
            stream?.getAudioTracks().forEach(t=>t.enabled=false);
            currentBubble={customer:null,agent:null};pending=null;handoff=null;
            status("Ending","Ending the call…","");controls();resumeListening();break;
          }
          endedAt=0;idlePaused=!!d.pause_idle;awaitingReply=false;currentBubble={customer:null,agent:null};resumeListening();controls();break;
        case "state":remainingFields=d.pending_fields||null;submittingFollowup=false;profile=d.profile||{};recommendation=d.recommendation;calculation=d.calculation;routing=d.routing;pending=d.pending;lead=d.lead||lead;leads=d.leads||leads;handoff=d.handoff;renderAll();if(endingAfterDecision&&!pending){endRequested=false;endingAfterDecision=false;cleanup({notify:true});}break;
        case "tool":if(d.name==="answer_product"&&d.result){latestAnswer=d.result;renderAnswer();}eventLog(d.name,d.result,"tool",d.ok);break;
        case "decision":eventLog("consent_decision",d.result,"event",true);toast(d.result?.consent?"Simulated request confirmed.":"Simulated request cancelled.");break;
        case "notice":submittingFollowup=false;if($("prepareLead"))$("prepareLead").disabled=false;toast(d.message);break;
        case "error":lastError=d.message;eventLog("connection_notice",{message:d.message},"event",false);toast(d.message);break;
      }
    };
    ws.onerror=()=>{if(socket===ws){lastError=lastError||"Unable to connect to the voice service.";toast(lastError);}};
    ws.onclose=()=>{if(socket===ws){const error=lastError;cleanup({keepStatus:!!error});if(error)status("Unavailable","Voice connection unavailable",error);}};
    setTimeout(()=>{if(socket===ws&&starting){lastError="The voice service did not initialize. Check quota, key or connectivity.";toast(lastError);cleanup({keepStatus:true});status("Unavailable","Connection timed out",lastError);}},25000);
  }catch(err){if(generation!==voiceGeneration)return;lastError=err?.name==="NotAllowedError"?"Microphone permission was denied. Allow access in browser settings.":"Unable to initialize microphone or audio. Use Start without microphone to type, or try Chrome or Edge with microphone access.";toast(lastError);await cleanup({keepStatus:true});status("Unavailable","Could not start voice",lastError);}
}
$("firstName").addEventListener("input",()=>{$("firstName").setAttribute("aria-invalid","false");$("nameHint").textContent="Enter it here to skip the name question, or tell Mira when you start.";});
$("language").addEventListener("change",()=>{conversationLanguage=$("language").value;if(ready&&socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify({type:"language",language:conversationLanguage}));});
$("startBtn").addEventListener("click",()=>startVoice(false));$("textStartBtn").addEventListener("click",()=>startVoice(true));$("endBtn").addEventListener("click",requestEnd);$("muteBtn").addEventListener("click",()=>{if(!ready)return;muted=!muted;worklet?.port.postMessage({enabled:!muted});stream?.getAudioTracks().forEach(t=>t.enabled=!muted);if(muted){finishMicTurn();resetSpeechGate();}controls();toast(muted?"Microphone muted.":"Microphone active.");});
$("replayVoice").addEventListener("click",()=>{
 if(!playback?.text||!ready||closingCall||callPaused||awaitingReply||micSpeechActive||synthSpeaking||nextAudioSources.size)return;
 resetSpeechGate();listenSince=Date.now();
 if(playback.audible&&audioCtx&&audioCtx.state!=="closed"){
  audioCtx.resume().catch(()=>toast("Allow audio, then press Enable sound."));
  for(const f of playback.frames)playAudio(f.b64,f.mime,false);
  eventLog("replayed_audio",{frames:playback.frames.length});
 }else if(!readVerified({...playback,allow_device:true},true)){
  toast("No compatible on-device voice. Install a voice for this language or try another browser.");
 }
 controls();
});
$("enableSound")?.addEventListener("click",async()=>{
 if(audioCtx&&!callPaused){await audioCtx.resume();if(audioCtx.state==="running")$("enableSound").classList.add("hidden");}
});
$("pauseCall").addEventListener("click",async()=>{
 if(!ready||closingCall)return;
 const ws=socket;
 if(!callPaused){
   callPaused=true;listenSince=0;
   worklet?.port.postMessage({enabled:false});stream?.getAudioTracks().forEach(t=>t.enabled=false);
   if(synthSpeaking)window.speechSynthesis?.pause?.();
   status("Paused","Call paused","");controls();
   try{await audioCtx?.suspend?.();}catch{stopAudio();}
   return;
 }
 try{await audioCtx?.resume?.();}catch{toast("Playback could not resume. Please check your audio settings.");}
 if(socket!==ws)return;
 callPaused=false;listenSince=Date.now();
 if(synthSpeaking)window.speechSynthesis?.resume?.();
 worklet?.port.postMessage({enabled:!muted});stream?.getAudioTracks().forEach(t=>t.enabled=!muted);
 status("Connected",awaitingReply?"Waiting for Mira…":nextAudioSources.size||synthSpeaking?"Mira is speaking":"I'm listening…","");
 controls();const queued=heldEvents;heldEvents=[];for(const item of queued)ws.onmessage(item);
});
$("turnActionBtn").addEventListener("click",()=>{
 if(callPaused||closingCall)return;
 if(micSpeechActive){finishMicTurn();return;}
 if(nextAudioSources.size||synthSpeaking){stopAudio();interruptedCount++;resumeListening();return;}
 if(ready&&stream&&!muted&&!awaitingReply&&socket?.readyState===WebSocket.OPEN){
   audioCtx?.resume().catch(()=>{});resetSpeechGate();micSpeechActive=true;quietFrames=-50;
   socket.send(JSON.stringify({type:"activity_start"}));status("Listening","Go ahead, I'm listening…","Choose Finish speaking when done.");controls();
 }
});
$("textForm").addEventListener("submit",e=>{e.preventDefault();const text=$("textInput").value.trim();if(text&&ready&&!callPaused&&!closingCall&&!awaitingReply&&!micSpeechActive&&socket?.readyState===WebSocket.OPEN){stopAudio();resetSpeechGate();awaitingReply=true;socket.send(JSON.stringify({type:"text",text}));$("textInput").value="";status("Thinking","Mira is finding the right answer…","One moment.");controls();}});
all("[data-persona]").forEach(b=>b.addEventListener("click",async()=>{if(active||starting)return;const generation=++sampleGeneration;try{const r=await fetch("/api/preview/"+b.dataset.persona);if(!r.ok)throw new Error("Sample failed");const data=await r.json();if(generation!==sampleGeneration||active||starting)return;resetData("sample");selectedPersona=b.dataset.persona;profile=data.profile;recommendation=data.recommendation;if(recommendation.status==="no_verified_match")handoff={status:"offered",reason:"no_verified_match",reason_label:"No featured card satisfies all confirmed requirements."};eventLog("sample_profile_loaded",profile,"sample");eventLog("sample_matching",recommendation,"sample");renderAll();status("Sample mode",recommendation.status==="no_verified_match"?"No verified match":"Sample recommendation ready","Deterministic preview — no voice or AI request.");toast("Sample profile evaluated. Open Evaluator to inspect the matching logic.");}catch{toast("Could not load the sample.");}}));
$("downloadBtn").addEventListener("click",()=>{const result={prototype:"Aster Card Advisor",mode:currentMode,model:config?.model,voice_seconds:elapsed(),interruptions:interruptedCount,profile,recommendation,calculation,routing,handoff,verified_product_answer:latestAnswer,simulated_lead:lead,simulated_leads:leads.length?leads:(lead?[lead]:[]),events:log,notice:"Session-only profile and simulated requests. No real bank action. Raw audio and transcripts not included."};const blob=new Blob([JSON.stringify(result,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="aster-session-summary.json";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);});
function renderFaq(){if(!config)return;const query=$("faqSearch").value.toLowerCase().trim(), group=$("faqCategory").value;
 const rows=config.faq.filter(f=>(!group||f.group===group)&&(!query||[f.question,f.answer,...f.keywords].join(" ").toLowerCase().includes(query)));
 $("faqCount").textContent=rows.length+" of "+config.faq.length;
 $("faqList").innerHTML=rows.map(f=>`<details><summary>${esc(f.question)}</summary><p>${esc(f.answer)}</p>${f.card_id?sourceLinks(config.cards.find(c=>c.id===f.card_id)):f.official_url?`<a class="source-link" href="${esc(f.official_url)}" target="_blank" rel="noopener noreferrer">Official reference ↗</a>`:""}</details>`).join("")||'<p class="smallprint">No match. Try a shorter search or another topic.</p>';
}
function renderCardGrid(){
 if(!config)return;
 const q=$("productSearch").value.trim().toLowerCase(),rows=config.cards.filter(c=>!q||[c.name,c.bank,c.tag,c.reward_summary,c.fee_note,c.eligibility_note,...c.features,...(c.aliases||[])].join(" ").toLowerCase().includes(q));
 $("productCount").textContent=rows.length+" of "+config.cards.length;
 $("productGrid").innerHTML=rows.map(c=>`<article class="panel product-card">${cardArt(c)}<h3>${esc(c.name)}</h3><p class="bank-label">${esc(c.bank)} · ${esc(c.tag)}</p><p class="smallprint">${esc(c.availability_note||"")}</p><p class="reward-copy">${esc(c.reward_summary)}</p><p class="fee-copy">${esc(c.fee_note)}</p><ul class="product-features">${c.features.map(f=>`<li>${esc(f)}</li>`).join("")}</ul><details><summary>Eligibility & important exceptions</summary><p>${esc(c.eligibility_note)}</p><ul class="product-features">${c.caveats.map(f=>`<li>${esc(f)}</li>`).join("")}</ul></details><div class="source-links">${sourceLinks(c)}</div><p class="smallprint">Snapshot · ${esc(config.as_of)}</p></article>` ).join("")||'<p class="smallprint">No cards match this search.</p>';
}
function renderProducts(){if(!config)return;$("sourceDate").textContent="V"+config.version+" · Checked "+config.as_of;renderCardGrid();
 $("faqCategory").innerHTML='<option value="">All topics</option>'+[...new Set(config.faq.map(f=>f.group))].map(g=>`<option>${esc(g)}</option>`).join("");
 renderFaq();
 $("calculatorForm").innerHTML=`<label for="calcCard">Card</label><select id="calcCard">${config.cards.filter(c=>c.calculator).map(c=>`<option value="${esc(c.id)}">${esc(c.name)}</option>`).join("")}</select><form id="calcInputs"></form>`;
 let calcGeneration=0;function fields(){calcGeneration++;const c=config.cards.find(c=>c.id===$("calcCard").value);$("calculatorOutput").innerHTML="";$("calcInputs").innerHTML=Object.entries(c.calculator.buckets).map(([k,b])=>`<label>${esc(b.label)} (₹/month)<input type="number" name="${esc(k)}" min="0" max="10000000" step="0.01" required placeholder="Enter 0 if none"></label>`).join("")+(c.calculator.requires_prime?'<label>Amazon Prime<select name="prime" required><option value="">Choose</option><option value="yes">Yes</option><option value="no">No</option></select></label>':"")+'<label>Confirmed eligible annual waiver spend (optional)<input name="waiver" type="number" min="0" max="120000000" step="0.01" placeholder="Leave blank if unknown"></label><button type="submit" class="primary-btn">Calculate</button>';}
 fields();$("calcCard").addEventListener("change",fields);
 $("calcInputs").addEventListener("submit",async e=>{e.preventDefault();const generation=++calcGeneration,c=config.cards.find(c=>c.id===$("calcCard").value),data=new FormData(e.target),buckets=Object.fromEntries(Object.keys(c.calculator.buckets).map(k=>[k,Number(data.get(k))]));const body={card_id:c.id,buckets};if(c.calculator.requires_prime)body.prime=data.get("prime")==="yes";if(data.get("waiver")!=="")body.qualified_annual_spend=Number(data.get("waiver"));try{const r=await fetch("/api/calculate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});const result=await r.json();if(generation===calcGeneration)$("calculatorOutput").innerHTML=calcResult(result);}catch{if(generation===calcGeneration)$("calculatorOutput").textContent="Calculation unavailable. Please retry."; }});}
$("productSearch").addEventListener("input",renderCardGrid);$("faqSearch").addEventListener("input",renderFaq);$("faqCategory").addEventListener("change",renderFaq);
async function init(){renderAll();controls();try{const r=await fetch("/api/catalogue");if(!r.ok)throw new Error();config=await r.json();$("modelLabel").textContent=config.voice_configured?"Configured · test live":"API key not configured";$("modelDot").classList.toggle("online",config.voice_configured);renderProducts();if(!config.voice_configured)status("Demo ready","Start your conversation","Live voice needs a server API key. Sample profiles work now.");}catch{$("modelLabel").textContent="Backend unavailable";toast("Unable to load the product catalogue.");}}
init();
window.addEventListener("pagehide",()=>{if(socket&&socket.readyState===WebSocket.OPEN)socket.close();stream?.getTracks().forEach(t=>t.stop());});
