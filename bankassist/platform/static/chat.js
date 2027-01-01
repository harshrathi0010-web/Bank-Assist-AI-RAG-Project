'use strict';

// Only the opaque conversation ID survives a reload. Free text stays on this page.
let conversation;
const messages=new Map();
function forgetChat(){
  sessionStorage.removeItem('ba-chat');
  messages.clear();
  conversation=null;
}
function reference(){
  return {session_id:conversation.session_id,version:conversation.version};
}
async function openConversation(reset=false){
  const id=sessionStorage.getItem('ba-chat');
  if(id&&!reset){
    try{
      conversation=await api('chat/'+encodeURIComponent(id));
    }catch(e){
      if(e.status!==404)throw e;
      forgetChat();toast('Previous chat expired. A new chat is ready.');
    }
  }
  if(!conversation||reset){
    const fresh=await api('chat/sessions',{language});
    forgetChat();
    conversation=fresh;
    sessionStorage.setItem('ba-chat',fresh.session_id);
  }
  language=conversation.language;
  drawConversation();
}
const chatButton=(action,label,primary=false)=>`<button data-chat="${action}" ${primary?'class="primary"':''}>${label}</button>`;
function introduction(){
  return `<div class="chat-start"><img src="/assets/art.svg" alt="">
    <div class="eyebrow">${icon('star')}BankAssist AI</div>
    <h2>What happened?</h2>
    <p>Type a fictional issue in your own words, or choose an example to edit.</p>
    <div class="starter-grid">
      ${['ATM se paise nahi nikle lekin paise kat gaye','UPI transfer to a friend not received','UPI payment debited at a shop but no confirmation','My card was declined at a shop','How do I change my KYC address?',"I don't recognise a transaction"].map((s,i)=>`<button data-chat="sample">
      <span>${icon(['bank','send','check','card','book','shield'][i])}</span>${s}</button>`).join('')}
    </div><small class="chat-limits">I can help with ATM, UPI, declined cards and KYC address changes. Other issues may need a person.</small></div>`;
}
function sourceDetails(reply){
  const c=reply.citation;
  const method={qwen:'Local Qwen wording',template:'Guide wording',template_fallback:'Guide fallback',busy_fallback:'Guide fallback'};
  const sources={lite:'Local hybrid search',e5:'E5 hybrid search',rerank:'E5 + reranking'};
  return `<details class="chat-source"><summary>${icon('book')}${escapeText(c.id)} · ${escapeText(c.title)}</summary>
    <small>Fictional customer guide · ${escapeText(c.edition)} · Revision ${c.revision}</small>
    <blockquote>${escapeText(c.excerpt)}</blockquote>
    <small>${sources[reply.retrieval]} · ${method[reply.method]}</small></details>`;
}
const checkLabels={
  en:['Why does this fit?','Choose a fictional bank for a source check. This won’t open a complaint.',
    'What you can check','No matching source could be verified. You can still raise a complaint for human review.',
    'Training example only. This app cannot check your account.'],
  hi:['यह मामला कैसे मेल खाता है?','स्रोत जाँचने के लिए एक काल्पनिक बैंक चुनें। इससे शिकायत दर्ज नहीं होगी।',
    'आप क्या जाँच सकते हैं','इस मामले के लिए स्रोत की पुष्टि नहीं हुई। आप जाँच के लिए शिकायत दर्ज कर सकते हैं।',
    'यह केवल अभ्यास है। यह ऐप आपका खाता नहीं देख सकता।'],
  hinglish:['Yeh case kaise match hota hai?','Source check karne ke liye ek fictional bank chunein. Isse complaint file nahi hogi.',
    'Aap kya check kar sakte hain','Is case ke liye source verify nahi hua. Aap human review ke liye complaint raise kar sakte hain.',
    'Sirf training ke liye. Yeh app aapka account check nahi kar sakta.']
};
function sourceCheck(){
  const [title,note]=checkLabels[conversation.language];
  return `<section class="source-check" aria-label="Reviewed source">
    <strong>${title}</strong><small>${note}</small>
    <div class="actions">${Object.entries(trainingBanks).map(([k,v])=>
      `<button data-chat="source" data-bank="${k}">${escapeText(v)}</button>`).join('')}</div>
    <div id="chatEvidence" aria-live="polite" tabindex="-1"></div></section>`;
}
let sourceTimer;
function clearSource(){
  clearTimeout(sourceTimer);
  const panel=$('chatEvidence');
  if(panel)panel.replaceChildren();
  document.querySelectorAll('[data-chat=source]').forEach(b=>b.removeAttribute('aria-pressed'));
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)clearSource();});
window.addEventListener('pagehide',clearSource);
async function checkSource(btn){
  const panel=$('chatEvidence');
  const bank=btn.dataset.bank;
  const request={...reference(),training_bank:bank};
  clearSource();
  btn.setAttribute('aria-pressed','true');
  panel.textContent='Checking the reviewed source…';
  let result;
  try{
    result=await api('chat/source',request);
  }catch(error){
    if(panel.isConnected)clearSource();
    if(error.status===404||error.status===409)await openConversation();
    throw error;
  }
  if(!panel.isConnected||document.hidden||btn.getAttribute('aria-pressed')!=='true')return;
  const [, ,next,unavailable,note]=checkLabels[conversation.language];
  const c=result.citation;
  if(result.status==='cited'&&c){
    panel.innerHTML=`<div class="source-card">
      <strong>${icon('book')}${escapeText(trainingBanks[bank])} · Reviewed example</strong>
      <p>${escapeText(result.message)}</p>
      <small>${escapeText(c.edition)} · Row ${escapeText(c.row)} · p. ${escapeText(c.page)} · Scope p. ${escapeText(c.scope_page)}</small>
      <strong>${next}</strong><p>${escapeText(result.follow_up)}</p><small>${note}</small></div>`;
  }else panel.textContent=unavailable;
  panel.focus({preventScroll:true});
  const log=$('history');
  if(panel.offsetHeight+125<log.clientHeight)log.scrollTop=log.scrollHeight;
  else panel.scrollIntoView({block:'nearest'});
  sourceTimer=setTimeout(clearSource,60000);
}
function summaryFacts(){
  return `<dl class="chat-facts">${conversation.facts.map(v=>`<dt>${escapeText(v.label)}</dt><dd>${escapeText(v.value)}</dd>`).join('')}</dl>`;
}
function turnView(turn,last){
  const reply=turn.reply;
  const text=turn.selection||messages.get(turn.version);
  return `${text?`<div class="bubble mine">${escapeText(text)}</div>`:''}
    <div class="bubble bot ${reply.route==='urgent'?'warning':''}"><b>${icon(reply.route==='urgent'?'shield':'star')}BankAssist</b>
    <div>${escapeText(reply.message)}</div>
    ${reply.citation?sourceDetails(reply):''}
    ${last&&reply.route==='guide'&&conversation.can_select_bank?sourceCheck():''}
    ${last&&reply.route==='confirm'?summaryFacts():''}
    ${reply.route==='urgent'?'<strong>Do not wait for a training ticket. This app cannot contact a bank.</strong>':''}</div>`;
}
function turnActions(last){
  if(!last)return '';
  if(conversation.ticket)return `<button data-ticket="${conversation.ticket}" class="primary">View complaint ${conversation.ticket} ${icon('next')}</button>`;
  if(last.choices){
    return `<div class="actions replies">${last.choices.map(v=>`<button data-chat="choice" data-value="${v.value}">${escapeText(v.label)}</button>`).join('')}
      ${last.field==='incident'?'<input aria-label="Training incident date" type="date" id="chatDate" min="2026-01-01" max="2026-12-21"><button data-chat="date">Use date</button>':''}</div>`;
  }
  if(last.route==='guide'&&conversation.helpful===null){
    return `<div class="actions replies"><strong>Did this help?</strong>${chatButton('yes','Yes, resolved')}${chatButton('no','I need more help')}${chatButton('handoff','Raise complaint')}</div>`;
  }
  const resolved=last.route==='guide'&&conversation.helpful===true;
  return `<div class="actions replies">
    ${resolved?'<strong>Thanks for letting us know.</strong>':chatButton('handoff',last.route==='urgent'?'Open training case':'Raise complaint',true)}
    ${chatButton('new','Start another chat')}</div>`;
}
function drawConversation(){
  clearSource();
  const turns=conversation.turns;
  const last=turns.at(-1)?.reply;
  const done=conversation.ticket||['urgent','refer','guide'].includes(last?.route);
  const initial=!turns.length;
  shell(`<div class="chat-header"><div><h1>Support chat</h1>
    <p>Training only · 21 December 2026</p></div>
    <div class="actions"><select id="chatLanguage" aria-label="Conversation language" ${initial?'':'disabled'}>${options(languages,language)}</select>
      ${chatButton('new',icon('plus')+'New chat')}</div></div>
    <section class="card thread">
      <div class="transcript" id="history" aria-live="polite" role="log" aria-label="Conversation">
        ${initial?introduction():turns.map((v,i)=>turnView(v,i===turns.length-1)).join('')}
        ${turnActions(last)}
      </div>
      <div class="composer">
        ${done?'':`<form id="conversationForm"><input id="messageBox" name="message" maxlength="500" autocomplete="off" placeholder="${initial?'Describe your issue…':'Type a reply…'}" required aria-label="Message">
        <button class="primary" aria-label="Send message">${icon('send')}</button></form>`}
        <div id="chatStatus" role="status">${done?'Your chat stays separate from your complaint history.':'Keep personal details, PINs, passwords and OTPs out of chat.'}</div>
      </div>
    </section>`);
  const log=$('history');
  if(!initial)log.scrollTop=log.scrollHeight;
  const source=log.querySelector('.chat-source');
  if(source)source.ontoggle=()=>{if(source.open)source.scrollIntoView({block:'nearest'});};
  $('chatLanguage').onchange=e=>run(async()=>{language=e.target.value;await openConversation(true);});
}
async function submitMessage(text,choice){
  if(!choice&&!text?.trim())return;
  const data={...reference(),...(choice?{choice}:{text})};
  const status=$('chatStatus');
  const box=$('messageBox');
  if(box)box.disabled=true;
  status.textContent=choice==='confirm'?'Checking the training guide…':'Checking your message…';
  try{
    const result=await api('chat/messages',data);
    if(result.blocked){
      status.textContent=result.blocked;status.classList.add('chat-warning');
      if(box)box.value='';
      return;
    }
    if(text&&result.turns.at(-1).reply.route!=='urgent')messages.set(result.version,text);
    for(const key of messages.keys())if(key<result.turns[0].version)messages.delete(key);
    conversation=result;
    drawConversation();
    if(innerWidth>780)$('messageBox')?.focus();
  }catch(e){
    status.textContent='Check the connection or start a new chat.';
    if(e.status===409||e.status===404)await openConversation();
    throw e;
  }finally{if(box)box.disabled=false;}
}
function reviewComplaint(){
  const values=conversation.preview;
  const title=user.issues[values.issue][1];
  openDialog('Review your complaint',`<p>Only these details go into the fictional complaint. Your chat messages stay out of the ticket.</p>
    <h3 class="handoff-title">${escapeText(title)}</h3>
    <dl><dt>Incident</dt><dd>${values.incident||'Unknown'}</dd><dt>Language</dt><dd>${languages[values.language]}</dd>
      ${transaction(values.issue)?`<dt>Authorised</dt><dd>${values.authorised}</dd><dt>Debited</dt><dd>${values.debit}</dd><dt>Domestic</dt><dd>${values.domestic?'Yes':'Unconfirmed'}</dd>`:''}</dl>
    ${conversation.can_select_bank? `<label>Fictional bank (optional)
      <select id="trainingBank"><option value="">Skip staff PDF review</option>
        <option value="training-a">Training bank A</option><option value="training-b">Training bank B</option>
      </select></label><small>Choose a bank to let staff check PDF evidence against these details. You can submit without it.</small>`:''}
    <p>${values.issue==='fraud'?'Training only. No fraud report is filed with a bank.':'You can follow this ticket under My Complaints.'}</p>
    <div class="actions invite-actions">${chatButton('submit','Submit complaint',true)}<button data-do="cancel">Cancel</button></div>`);
}
function handleConversation(btn){
  const action=btn.dataset.chat;
  if(action==='source')return run(()=>checkSource(btn));
  if(action==='handoff')return reviewComplaint();
  if(action==='sample'){
    $('messageBox').value=btn.textContent.trim();$('messageBox').focus();return;
  }
  run(async()=>{
    if(action==='new')await openConversation(true);
    if(action==='choice')await submitMessage(null,btn.dataset.value);
    if(action==='date'){
      const date=$('chatDate');date.required=true;
      if(date.reportValidity())await submitMessage(date.value);
    }
    if(action==='yes'||action==='no'){
      conversation=await api('chat/feedback',{...reference(),helpful:action==='yes'});
      drawConversation();
    }
    if(action==='submit'){
      const bank=$('trainingBank')?.value;
      conversation=await api('chat/escalate',{...reference(),confirm:true,...(bank?{training_bank:bank}:{})});
      modal.close();filter='All';search='';
      await load('detail',conversation.ticket);
      toast('Complaint submitted · '+conversation.ticket);
    }
  });
}
