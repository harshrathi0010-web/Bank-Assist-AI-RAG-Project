'use strict';
// One authenticated identity per tab. Never cache reports or conversation text.
const $ = id => document.getElementById(id);
const escapeText = value => String(value ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
}[c]));
const icons = {
  bank:'M2 9L12 3l10 6H2Zm2 11h16M2 22h20M6 12v5m6-5v5m6-5v5',
  inbox:'M3 4h18v16H3zM3 13h5l2 3h4l2-3h5',
  plus:'M12 5v14M5 12h14',
  chat:'M4 18a9 9 0 1 1 5 3l-6 1 1-4ZM8 10h8m-8 4h5',
  star:'M12 3l2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Zm7 0v4m-2-2h4',
  shield:'M12 2l9 4v5c0 5-5 9-9 11-4-2-9-6-9-11V6l9-4Zm0 5v6m0 3v.1',
  back:'M20 12H4m7-7-7 7 7 7',
  next:'M9 6l6 6-6 6',
  send:'M12 20V4m-7 7 7-7 7 7',
  signout:'M9 4H4v16h5m6-13 5 5-5 5m-7-5h12',
  reload:'M20 4v6h-6m6 0a8 8 0 1 0-.6 6',
  search:'M16 16l5 5M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0',
  time:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  chart:'M4 3v17h17M8 15v-4m5 4V5m5 10V8',
  team:'M15 21v-2a6 6 0 0 0-12 0v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M17 4a4 4 0 0 1 0 7m0 3q5 1 5 7',
  book:'M3 4h5q4 0 4 3 0-3 4-3h5v15h-5q-4 0-4 2 0-2-4-2H3V4Zm9 3v14',
  close:'M6 6l12 12M6 18 18 6',
  check:'M5 12l5 5L20 7',
  card:'M3 5h18v14H3zM3 10h18m-14 5h4',
  menu:'M3 6h18M3 12h18M3 18h18',
  flag:'M5 22V4q4-3 8 0t8 0v10q-4 3-8 0t-8 0',
};
const icon = key => `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${icons[key]}"/></svg>`;
const brand = `<div class="brand"><b>${icon('bank')}</b>BankAssist</div>`;
const home = 'tickets';
const names = {customer:'Customer portal', executive:'Executive workspace', admin:'Admin dashboard'};
const languages = {en:'English', hi:'हिन्दी', hinglish:'Hinglish'};
const timeLabel = stamp => new Date(stamp).toLocaleString('en-IN',{day:'numeric',month:'short',year:'numeric',hour:'numeric',minute:'2-digit'});
const initials = name => name.split(' ').map(p=>p[0]).join('');
let user, ticket, proposal, language='en', page=home, filter='All', search='', timer;
let token=sessionStorage.getItem('ba-session');
let activeRequest=false;
let accounts=false;
let tabId=sessionStorage.getItem('ba-tab');
function accountForm(mode='login'){
  const login=mode==='login';
  const join=mode==='join';
  const title=login?'Welcome back':join?'Join the team':'Create your account';
  const submit=login?'Sign in':join?'Join as executive':'Create customer account';
  const help=login?'Sign in to open your workspace.':join?'Enter the invitation from your administrator.':'Track your complaints and review support updates.';
  $('app').innerHTML=`<main class="signin">
    <section class="intro">${brand}
      <div><div class="eyebrow">${icon('shield')}Local training platform</div>
      <h1>Support you can<br>follow, step by step.</h1>
      <p>Raise a concern, follow your ticket and see every update in one place.</p></div>
      <img src="/assets/art.svg" alt="">
    </section>
    <section class="signin-form">
      <div class="tile">${icon(join?'team':login?'bank':'plus')}</div>
      <h2>${title}</h2><p>${help}</p>
      <form id="credentials" data-mode="${mode}">
        <label>Username<input name="username" autocomplete="username" required minlength="3" maxlength="32" pattern="[A-Za-z][A-Za-z0-9_.\\-]{2,31}" placeholder="e.g. river.sun"></label>
        ${login?'':'<small>Start with a letter. Use 3–32 letters, numbers, dots, underscores or hyphens. Use a fictional alias.</small>'}
        <label>Passphrase<input name="password" type="password" required minlength="15" maxlength="128" autocomplete="${login?'current-password':'new-password'}" placeholder="At least 15 characters"></label>
        ${login?'':'<label>Confirm passphrase<input name="confirm" type="password" required minlength="15" maxlength="128" autocomplete="new-password"></label>'}
        ${join?'<label>Invitation code<input name="invite" type="password" required autocomplete="off" maxlength="43"></label>':''}
        <p id="notice" role="alert" hidden></p>
        <button class="primary wide">${submit} ${icon('next')}</button>
      </form>
      <div class="auth-links">${login?
        '<button data-auth="register">Create customer account</button><button data-auth="join">Join with staff invitation</button>':
        '<button data-auth="login">Back to sign in</button>'}</div>
      <small>Training only. Use fictional details and a unique passphrase.</small>
    </section></main>`;
}
async function submitAccount(f){
  const data=Object.fromEntries(new FormData(f));
  if(data.confirm!==undefined && data.confirm!==data.password)throw new Error('Passphrases do not match.');
  delete data.confirm;
  const mode=f.dataset.mode;
  tabId=crypto.randomUUID().replaceAll('-','');
  const button=f.querySelector('button');
  button.disabled=true;
  try{
    await api(mode,data);
    sessionStorage.setItem('ba-tab',tabId);
    f.reset();
    await load(home);
  }finally{button.disabled=false;}
}
function passwordDialog(){
  openDialog('Change passphrase',`<p>All sessions for your account will end. Sign in again with the new passphrase.</p>
    <form id="passwordForm">
      <label>Current passphrase<input name="current" type="password" autocomplete="current-password" required maxlength="128"></label>
      <label>New passphrase<input name="replacement" type="password" autocomplete="new-password" required minlength="15" maxlength="128" placeholder="At least 15 characters"></label>
      <label>Repeat new passphrase<input name="confirm" type="password" autocomplete="new-password" required minlength="15" maxlength="128"></label>
      <button class="primary wide">Save and sign out</button>
    </form>`);
}
function inviteDialog(){
  openDialog('Invite an executive',`<p>Create a single-use code valid for 15 minutes. A new code replaces any pending code. Share it privately with one teammate.</p>
  <div class="actions invite-actions"><button class="primary" data-do="generate">Create code</button><button data-do="revoke">Cancel pending code</button></div>`);
}
async function generateInvite(){
  const result=await api('invitations',{});
  openDialog('One-time invitation',`<p>Open BankAssist in a new tab and choose <b>Join with staff invitation</b>. This code expires in 15 minutes and will be hidden when you close this window.</p>
    <label>Invitation code<input readonly id="inviteCode" autocomplete="off"></label>
    <div class="actions invite-actions"><button class="primary" data-do="copyCode">Copy code</button><button data-do="revoke">Revoke</button></div>`);
  $('inviteCode').value=result.invite;
  $('inviteCode').select();
}

const modal=$('dialog');
function toast(message) {
  clearTimeout(timer);
  $('toast').textContent=message;
  $('toast').hidden=false;
  timer=setTimeout(()=>$('toast').hidden=true,4200);
}
function warn(error) {
  const target = modal.open ? $('formError') : $('notice');
  if(target) {
    target.hidden=false;
    target.textContent=error.message;
    target.scrollIntoView({block:'nearest'});
  } else toast(error.message);
}
async function api(path, data, auth=token, {download=false,signal}={}) {
  const response=await fetch('/v1/'+path,{
    signal,
    method:data===undefined?'GET':'POST',
    headers:{'Content-Type':'application/json',...(accounts?{'X-BankAssist-Tab':tabId}:{Authorization:'Bearer '+auth})},
    body:data===undefined?undefined:JSON.stringify(data),
  });
  if(download&&response.ok)return response.blob();
  const result=await response.json();
  if(!response.ok){
    if(response.status===409&&proposal){proposal=null;detail();}
    if((response.status===401 || response.status===403)&&!(accounts&&$('credentials')))welcome();
    throw Object.assign(new Error(result.detail||'Could not complete that request.'),{status:response.status});
  }
  return result;
}
function welcome() {
  modal.close();
  user=ticket=proposal=token=null;
  language='en';search='';filter='All';
  clearTimeout(timer);$('toast').hidden=true;
  document.title='BankAssist · Support';
  sessionStorage.removeItem('ba-session');
  forgetChat();
  if(accounts){
    sessionStorage.removeItem('ba-tab');tabId=null;
    modal.replaceChildren();return accountForm();
  }
  $('app').innerHTML=`<main class="welcome">${brand}<div class="card padded">
    <div class="tile">${icon('shield')}</div><h1>Open your workspace</h1>
    <p>Use the private link printed in the terminal for your customer, executive or admin account.</p>
    <form id="login"><label>Private role link<input autocomplete="off" required type="password" name="key"></label>
    <button class="primary wide">Open workspace</button></form><p id="notice" role="alert" hidden></p>
    <p class="muted">Local training environment · Fictional cases only</p></div></main>`;
}
async function login(key){
  const value=key.trim().split('#').pop();
  token=(await api('login',{},value)).token;
  sessionStorage.setItem('ba-session',token);
  await load(home);
}
function nav(key,title,glyph){
  return `<button data-nav="${key}" class="${page===key || (key===home && page==='detail')?'active':''}">${icon(glyph)}${title}</button>`;
}
const cust=()=>user.role==='customer';
const admin=()=>user.role==='admin';
const exec=()=>user.role==='executive';
const createButton=()=>`<button class="primary" data-create="">${icon('plus')}Raise complaint</button>`;
function shell(content){
  const rail=`<nav aria-label="Main">
    ${accounts&&cust()?nav('conversation','Support chat','chat'):''}
    ${nav(home,cust()?'My Complaints':admin()?'All complaints':'My queue','inbox')}
    ${cust()?(accounts?'':nav('assistant','Support assistant','chat'))+`<button data-create="">${icon('plus')}Raise complaint</button>`:''}
    ${admin()?nav('escalated','Escalations','flag')+nav('team','Executives','team')+nav('documents','Documents','book')+nav('analytics','Analytics','chart')+(accounts?nav('activity','Account activity','time'):''):''}
    ${exec()?nav('resolved','Resolved cases','check'):''}
    ${accounts&&!cust()?nav('sources','Source review','shield'):''}
    </nav>`;
  $('app').innerHTML=`<aside id="sidebar">${brand}<div class="railtitle">${names[user.role]}</div>${rail}
     <div class="spacer"></div><div class="training"><span></span>Training workspace</div>
     ${accounts?`<button data-do="password">${icon('shield')}Change passphrase</button>`:''}
     <button class="logout" data-do="signout">${icon('signout')}Sign out</button></aside>
    <section id="workspace"><header><button class="mobile plain" data-do="menu" aria-label="Navigation">${icon('menu')}</button>
      <div class="header-title">${names[user.role]}</div><div class="spacer"></div>
      ${cust()?`<button class="urgent" data-do="urgent">${icon('shield')}Urgent help</button>`:''}
      <div class="identity"><span class="avatar">${escapeText(initials(user.name))}</span><div>${escapeText(user.name)}<small>${user.role}</small></div></div>
    </header><main><div id="notice" role="alert" hidden></div>${content}
      <footer>BankAssist training · Use fictional details only. No complaint is filed with a bank.</footer>
    </main></section>`;
}
const titles = {customer:'My Complaints', executive:'My queue', admin:'All complaints'};
const options = (choices,chosen)=>Object.entries(choices).map(([key,label])=>`<option value="${key}" ${key===chosen?'selected':''}>${label}</option>`).join('');
function heading(title, subtitle,actions=''){
  return `<div class="heading"><div><h1>${title}</h1><p>${subtitle}</p></div><div class="actions">${actions}</div></div>`;
}
function assistant(){
  return `<section class="hero">
    <div class="hero-content"><div class="eyebrow">${icon('star')}Support assistant</div>
    <h2>How can we help?</h2>
    <p>Describe a fictional issue to find the right complaint type.</p>
    <form id="chat"><input type="text" name="text" autocomplete="off" maxlength="500" required placeholder="e.g. ATM se paise nahi nikle" aria-label="Describe an issue">
    <select id="lang" aria-label="Language">${options(languages,language)}</select>
    <button class="primary" aria-label="Ask assistant">${icon('send')}</button></form>
    <small>Leave out names, account numbers, PINs and OTPs.</small></div>
    <img src="/assets/art.svg" alt=""></section><div id="answer" aria-live="polite"></div>`;
}
function showAnswer(data){
  let buttons='';
  if(data.route!=='blocked'){
    buttons=data.issues.map(k=>`<button data-create="${k}">${user.issues[k][1]} ${icon('next')}</button>`).join('');
    if(!data.issues.length)buttons=['ATM','UPI','Cards','KYC'].map(g=>`<button data-group="${g}">${g}</button>`).join('');
    if(data.route!=='urgent')buttons+=`<button class="plain" data-create="">Other issue</button>`;
  }
  $('answer').innerHTML=`<section class="card padded ${data.route==='urgent'?'warning':''}">
    <div class="eyebrow">${icon(data.route==='urgent'?'shield':'chat')}${data.route==='urgent'?'Urgent help':'BankAssist'}</div>
    <h3>${escapeText(data.message)}</h3><div class="actions">${buttons}</div>
    ${data.route==='urgent'?'<p>Do not wait for a training ticket. This app cannot notify your bank.</p>':''}</section>`;
  $('answer').scrollIntoView({block:'nearest'});
}
const tag=s=>`<span class="tag ${s.toLowerCase().replaceAll(' ','-')}">${s}</span>`;
function listView(){
  if(page==='escalated')return user.tickets.filter(t=>t.status==='Escalated');
  if(page==='resolved')return user.tickets.filter(t=>['Resolved','Closed'].includes(t.status));
  if(exec())return user.tickets.filter(t=>['Open','In review'].includes(t.status));
  return user.tickets;
}
function rows(){
  const list=listView().filter(t=>filter==='All'||t.status===filter);
  const filtered=list.filter(t=>[t.ref,...user.issues[t.issue],user.agents[t.assignee]].join(' ').toLowerCase().includes(search.trim().toLowerCase()));
  $('rows').innerHTML=filtered.length?filtered.map(t=>{
    const [category,title]=user.issues[t.issue];
    return `<button class="ticket-row" data-ticket="${t.ref}"><span class="tile">${icon(t.urgent?'shield':category==='Cards'?'card':'bank')}</span>
      <span class="summary"><strong>${title}</strong><small>${t.ref} · ${category}${t.urgent?' · Urgent':''}</small></span>
      <span class="rowtime">${timeLabel(t.updated)}<small>${escapeText(user.agents[t.assignee])||'Awaiting assignment'}</small></span>
      ${tag(t.status)}${icon('next')}</button>`;
  }).join(''):`<div class="empty"><div class="tile">${icon('inbox')}</div><h3>${user.tickets.length || !cust()?'No matching complaints':'No complaints yet'}</h3>
    <p>${user.tickets.length || !cust()?'Check the filters or refresh this list.':'Your ticket ID, status and updates will appear here.'}</p></div>`;
}
function renderList(){
  const showChat=cust()&&!accounts&&page===home;
  const title=page==='escalated'?'Escalations':page==='resolved'?'Resolved cases':titles[user.role];
  const states=['All','Open','In review','Escalated','Resolved','Closed'];
  const data=listView();
  const text=cust()?'Raise an issue and follow its progress.':exec()?'Review assigned complaints and share updates.':'Assign cases and monitor the support queue.';
  const tabs=states.filter(s=>s==='All'||data.some(t=>t.status===s));
  shell(heading(title,text,cust()?createButton():'')+(showChat?assistant():cust()?'':stats())+
    `<section class="card list"><div class="listhead"><h2>${cust()?'Complaint history':'Tickets'} <span class="count">${data.length}</span></h2>
    <div class="actions"><label class="search">${icon('search')}<input id="search" type="search" placeholder="Search tickets" aria-label="Search tickets" value="${escapeText(search)}"></label>
    <button data-do="refresh" aria-label="Refresh" title="Refresh">${icon('reload')}</button></div></div>
    ${tabs.length>1?`<div class="tabs">${tabs.map(s=>`<button data-filter="${s}" class="${s===filter?'active':''}">${s}</button>`).join('')}</div>`:''}
    <div id="rows"></div></section>`);
  rows();
  $('search').oninput=e=>{search=e.target.value;rows();};
}
function stats(){
  const data=user.tickets;
  const groups=[['Active','time',data.filter(t=>['Open','In review'].includes(t.status)).length],['Escalated','flag',data.filter(t=>t.status==='Escalated').length],['Resolved or closed','check',data.filter(t=>['Resolved','Closed'].includes(t.status)).length]];
  return `<div class="stats">${groups.map(([title,g,n])=>`<section class="card"><div class="tile">${icon(g)}</div><div><small>${title}</small><strong>${n}</strong></div></section>`).join('')}</div>`;
}
function adminView(){
  const staff=page==='team';
  if(page==='activity'){
    const lines=user.audit.map(v=>`<li><strong>${escapeText(v.action)}</strong><small>${timeLabel(v.stamp)} · ${escapeText(v.actor)}${v.subject?' → '+escapeText(v.subject):''}</small></li>`).join('');
    shell(heading('Account activity','The 30 most recent account events.',reload())+`<section class="card padded"><ol>${lines}</ol></section>`);
    return;
  }
  if(page==='analytics'){
    const total=user.tickets.length;
    const rated=user.tickets.filter(t=>t.rating);
    const avg=rated.length?(rated.reduce((a,t)=>a+t.rating,0)/rated.length).toFixed(1)+' / 5':'No ratings';
    const groups=[...new Set(Object.values(user.issues).map(v=>v[0]))];
    const bars=groups.map(k=>{
      const n=user.tickets.filter(t=>user.issues[t.issue][0]===k).length;
      return `<div class="bar"><b>${k}</b><progress value="${n}" max="${total||1}"></progress> ${n}</div>`;
    }).join('');
    shell(heading('Analytics','Based on all '+total+' local training complaints.',reload())+stats()+`<div class="columns"><section class="card padded"><h2>Complaints by category</h2>${bars}</section>
       <section class="card padded"><h2>Customer feedback</h2><h1>${avg}</h1><p>${rated.length} rated complaints out of ${total}</p><hr>
       ${user.chat_ratings?`<h3>Chat feedback</h3><p>${user.chat_ratings.helpful} of ${user.chat_ratings.total} responses rated helpful</p><hr>`:''}<h3>Urgent cases</h3><h1>${user.tickets.filter(t=>t.urgent).length}</h1></section></div>`);
    return;
  }
  const entries=staff?user.staff:Object.values(user.documents);
  const invite=staff&&accounts?`<button class="primary" data-do="invite">${icon('plus')}Invite executive</button>`:'';
  shell(heading(staff?'Executives':'Documents',staff?'Manage availability for local assignments.':(accounts?'Manage fictional sources for executive suggestions and customer chat.':'Control the five fictional handbook entries used for suggestions.'),invite+reload())+
    `<div class="card">${entries.length?'':'<div class="empty"><h3>No executives yet</h3><p>Invite a teammate to begin assigning complaints.</p></div>'}${entries.map(v=>`<div class="manage"><div class="tile">${icon(staff?'team':'book')}</div><div class="summary"><strong>${staff?escapeText(user.agents[v.id]):v.id+' · '+escapeText(v.title)}</strong>
      <small>${staff?user.tickets.filter(t=>t.assignee===v.id&&['Open','In review'].includes(t.status)).length+' active cases':v.edition+' · Revision '+v.version} · ${v.active?'Active':staff?'Paused':'Withdrawn'}</small>
      ${staff?'':`<details><summary>View entry</summary><p>${escapeText(v.text)}</p>${v.customer_steps?'<strong>Customer guide</strong>'+v.customer_steps.map(t=>`<p>${escapeText(t)}</p>`).join(''):''}</details>`}</div>
      <button data-manage="${v.id}">${v.active?(staff?'Pause':'Withdraw'):(staff?'Resume':'Restore')}</button></div>`).join('')}</div>`);
}
function openDialog(title,body) {
  modal.innerHTML=`<div class="heading"><h2 id="dt">${title}</h2><button class="plain" data-do="cancel" aria-label="Close">${icon('close')}</button></div>
    <div id="formError" role="alert" hidden></div>${body}`;
  if(!modal.open)modal.showModal();
}
function manage(key){
  const staff=page==='team';
  const item=staff?user.staff.find(v=>v.id===key):user.documents[key];
  const action=item.active?(staff?'Pause':'Withdraw'):(staff?'Resume':'Restore');
  openDialog(action+' '+(staff?escapeText(user.agents[key]):key)+'?',`<p>${staff?(item.active?'Active cases will move to the escalation queue for reassignment.':'This executive can receive assigned cases again.'):(item.customer_steps?'This affects both customer chat and executive suggestions. Pending suggestions and previous chat citations will expire.':'The change applies to new suggestions and invalidates any waiting for approval.')}</p>
    <button id="confirm" class="primary wide">${action}</button>`);
  $('confirm').onclick=()=>run(async()=>{
    await api('admin/'+page+'/'+key,{version:item.version,active:!item.active});
    modal.close();await load(page); toast('Changes saved');
  });
}
const transaction=k=>['atm','person','merchant','partial','pending','card','duplicate'].includes(k);
function raise(issue,existing=null){
  const groups=[...new Set(Object.values(user.issues).map(v=>v[0]))];
  const list=groups.map(g=>`<optgroup label="${g}">${Object.entries(user.issues).filter(([,v])=>v[0]===g).map(([k,v])=>`<option value="${k}" ${k===issue?'selected':''}>${v[1]}</option>`).join('')}</optgroup>`).join('');
  const id=crypto.randomUUID();
  const prompt=existing?'Add missing details to the same ticket. This restarts the review.':'Only these selections go into your training ticket. Your chat text is discarded.';
  openDialog(existing?'Add details':'Raise complaint',`<p>${prompt}</p>
    <form id="new"><label>Issue<select id="issue" name="issue" required><option value="">Choose the closest match</option>${list}</select></label>
    <div class="pair"><label>Incident date · optional<input type="date" min="2026-01-01" max="${user.last_day}" name="incident"></label>
    <label>Response language<select id="replyLang" name="language">${options(languages,language)}</select></label></div>
    <small>Fictional dates only, 1 Jan – 21 Dec 2026. Leave blank if unknown.</small>
    <div id="facts" class="pair"></div><div id="safety"></div>
    <button class="primary wide">${existing?'Save details':'Submit complaint'}</button></form>`);
  const safety=()=>{
    const urgent=$('issue').value==='fraud'||$('auth')?.value==='no';
    $('safety').innerHTML=urgent?`<p class="warning">${escapeText(user.urgent[$('replyLang').value])} This app cannot alert a bank.</p>`:'';
  };
  const update=()=>{
    const select=options({unknown:'Not sure',yes:'Yes',no:'No'});
    $('facts').innerHTML=transaction($('issue').value)?
      `<label>Did you authorise it?<select name="authorised" id="auth">${select}</select></label>
       <label>Was your account debited?<select name="debit">${select}</select></label>
       <label class="check"><input type="checkbox" name="domestic">This was a domestic transaction</label>`:'';
    if($('auth'))$('auth').onchange=safety;
    safety();
  };
  $('issue').onchange=update;$('replyLang').onchange=safety;update();
  if(existing){
    const fields=$('new').elements;
    for(const key of ['issue','language','authorised','debit','incident']){
      const value=existing[key];
      if(fields[key]&&value&&value!=='unknown'){
        fields[key].value=value;
        fields[key].disabled=true;
      }
    }
    if(existing.domestic)fields.domestic.disabled=fields.domestic.checked=true;
    safety();
  }
  $('new').onsubmit=e=>{
    e.preventDefault();
    const fields=e.currentTarget.elements;
    const data={
      issue:fields.issue.value,language:fields.language.value,incident:fields.incident.value||null,
      authorised:fields.authorised?.value||'unknown',debit:fields.debit?.value||'unknown',
      domestic:!!fields.domestic?.checked,
    };
    if(existing)data.version=existing.version;
    else data.submission=id;
    run(async()=>{
      const t=await api(existing?'complaints/'+existing.ref+'/details':'complaints',data);
      modal.close();filter='All';search='';await load('detail',t.ref);
      toast((existing?'Details added · ':'Complaint submitted · ')+t.ref);
    });
  };
}

const reload=()=>`<button data-do="refresh">${icon('reload')}Refresh</button>`;
const action=(name,text,primary=false)=>`<button data-action="${name}" class="${primary?'primary':''}">${text}</button>`;
function guidance(t){
  if(t.urgent)return "";
  if(!proposal)return `<button class="wide" data-do="suggest">${icon('star')}Review AI suggestion</button>
      <small>${user.qwen?'Optional local Qwen wording enabled.':'Local retrieval and approved wording.'} Only you can share an update.</small>`;
  if(proposal.route!=='guide')return `<p class="warning">${escapeText(proposal.message)}</p>`;
  return `<div class="draft"><div class="eyebrow">${icon('star')}${proposal.method}</div>
    <p>${escapeText(proposal.message)}</p>
    <small>${escapeText(proposal.source)} · Revision ${proposal.revision}</small>
    <p>${escapeText(proposal.evidence)}</p>
    <div class="actions">${action('approve','Approve & send',true)}<button data-do="discard">Discard</button></div></div>`;
}
function controls(t){
  const active=['Open','In review'].includes(t.status);
  const escalate=active?action('escalate','Escalate'):'';
  if(admin()){
    const available=user.staff.filter(v=>v.active&&v.id!==t.assignee);
    if(!active&&t.status!=='Escalated')return '';
    return `<h3>Assignment</h3>${available.length?
      `<label>Executive<select id="agent">${available.map(v=>`<option value="${v.id}">${escapeText(user.agents[v.id])}</option>`).join('')}</select></label>`:
      '<p>No other executive is available. Check the Executives page.</p>'}
      <div class="actions">${available.length?action('assign',t.assignee?'Reassign':'Assign',true):''}${escalate}</div>`;
  }
  if(exec()){
    if(t.status==='Open')return `<div class="actions">${action('start','Start review',true)}${escalate}</div>`;
    if(!active)return '';
    const round=t.events.slice(t.events.map(v=>v.title).lastIndexOf('Review started'));
    const sent=round.filter(v=>v.title==='Support update').at(-1);
    const ready=sent&&sent.message!==user.notes.reviewing;
    return `<h3>Review & respond</h3>${guidance(t)}
      <label>Standard update · English<select id="note">${options({reviewing:'Review in progress',specialist:'Specialist needed',complete:'Review complete'})}</select></label>
      <p id="noteText">${user.notes.reviewing}</p>
      <div class="actions">${action('update','Send update')}${ready?action('resolve','Propose resolution',true):''}${escalate}</div>
      ${ready?'':'<small>Send a suggestion or a final update before proposing resolution.</small>'}`;
  }
  if(active){
    const missing=!t.incident||(transaction(t.issue)&&(!t.domestic||[t.debit,t.authorised].includes('unknown')));
    const add=missing&&!t.urgent?'<button data-do="complete">Add details</button>':'';
    return `<p>${add?'You can fill in missing details for a fresh review. ':''}Escalate to request a specialist.</p>
      <div class="actions">${add}${escalate}</div>`;
  }
  if(t.status==='Escalated')return '<p>This ticket is waiting for an admin to assign a specialist.</p>';
  return `${t.status==='Resolved'?`<h3>Has this been resolved?</h3><div class="actions">${action('close','Confirm & close',true)}${action('reopen','Reopen')}</div>`:''}
    <label>Rate your experience<select id="rating">${options({'':'Choose a rating','1':'1 · Very poor','2':'2 · Poor','3':'3 · Fair','4':'4 · Good','5':'5 · Excellent'},String(t.rating||''))}</select></label>
    ${action('rate',t.rating?'Change rating':'Submit rating')}`;
}
function detail(){
  const t=ticket;
  const [group,title]=user.issues[t.issue];
  const facts={
    'Assigned to':user.agents[t.assignee]||'Awaiting assignment',
    'Incident date':t.incident||'Unknown',
    'Language':languages[t.language],
  };
  if(transaction(t.issue)){
    facts.Authorised=t.authorised;facts.Debited=t.debit;facts.Domestic=t.domestic?'Yes':'Unconfirmed';
  }
  if(t.training_bank)facts['Fictional bank']=trainingBanks[t.training_bank];
  if(t.rating)facts.Rating=t.rating+' / 5';
  const timeline=t.events.slice().reverse().map((v,i)=>`<li class="${i===0?'latest':''}"><strong>${escapeText(v.title)}</strong>
    <small>${timeLabel(v.time)} · ${escapeText(v.by)}</small>
    ${v.message?`<p>${escapeText(v.message)}</p>`:''}${v.source?`<small>${escapeText(v.source)}</small>`:''}</li>`).join('');
  const buttons=controls(t);
  shell(`<button class="plain back" data-nav="tickets">${icon('back')}${titles[user.role]}</button>`+
    heading(title,group+' · '+t.ref+(t.urgent?' · Urgent':''),tag(t.status)+reload())+
    (t.urgent?`<p class="warning">${escapeText(user.urgent[t.language])} This app cannot alert a bank.</p>`:'')+
    `<div class="columns"><section class="card padded"><h2>Complaint timeline</h2><ol>${timeline}</ol></section>
     <section class="card padded"><h2>Ticket details</h2>
       <dl>${Object.entries(facts).map(([k,v])=>`<dt>${k}</dt><dd>${escapeText(v)}</dd>`).join('')}</dl>
       ${accounts&&!cust()&&t.training_bank&&!t.urgent&&t.status==='In review'?
         `<div class="pdf-check"><button class="wide" data-do="evidence">${icon('book')}Preview PDF evidence</button>
          <small>Staff only. This check cannot send an update.</small></div>`:''}
       ${buttons?'<hr>'+buttons:''}</section></div>`);
  if($('note'))$('note').onchange=e=>$('noteText').textContent=user.notes[e.target.value];
}
async function load(next,ref){
  const info=await api('workspace');
  if(accounts&&info.role==='customer'&&!user&&next===home)next='conversation';
  if(next==='detail'&&!info.tickets.some(t=>t.ref===ref)){
    next=home;
    toast('This ticket is no longer in your queue.');
  }
  const current=next==='detail'?await api('complaints/'+ref):null;
  user=info;page=next;ticket=current;proposal=null;
  document.title=(ticket?ticket.ref:names[user.role])+' · BankAssist';
  if(ticket)detail();
  else if(page==='conversation')await openConversation();
  else if(page==='sources')await openSources();
  else if(page==='assistant')shell(heading('Support assistant','Choose a category before submitting a complaint.',createButton())+assistant());
  else if(['team','documents','analytics','activity'].includes(page))adminView();
  else {
    if(!listView().some(t=>t.status===filter))filter='All';
    renderList();
  }
}
async function change(which){
  const params={version:ticket.version,action:which};
  if(which==='approve')Object.assign(params,{action:'update',note:'suggestion',proposal:proposal.proposal});
  if(which==='assign')params.assignee=$('agent').value;
  if(which==='rate'){
    if(!$('rating').value)throw new Error('Choose a rating first.');
    params.rating=Number($('rating').value);
  }
  if(which==='update')params.note=$('note').value;
  await api('complaints/'+ticket.ref+'/actions',params);
  await load(exec()&&which==='escalate'?home:'detail',ticket.ref);
  toast(which==='rate'?'Feedback saved':'Ticket updated');
}

async function run(job){
  if(activeRequest)return;
  activeRequest=true;
  document.body.setAttribute('aria-busy','true');
  try{await job();}
  catch(error){
    if(!user&&!$('login')&&!$('credentials'))welcome();
    warn(error);
  }finally{
    activeRequest=false;
    document.body.removeAttribute('aria-busy');
  }
}
document.addEventListener('click',e=>{
  const btn=e.target.closest('button');
  if(!btn||btn.form||btn.id==='confirm')return;
  if(activeRequest&&btn.dataset.do!=='urgent'&&btn.dataset.do!=='cancel')return;
  const d=btn.dataset;
  if(d.do==='menu')return $('sidebar').classList.toggle('show');
  if(d.do==='cancel')return modal.close();
  $('sidebar')?.classList.remove('show');
  if(d.chat)return handleConversation(btn);
  if(d.auth)return accountForm(d.auth);
  if(d.do==='password')return passwordDialog();
  if(d.do==='invite')return inviteDialog();
  if(d.do==='evidence')return run(()=>previewEvidence(ticket));
  if(d.do==='generate')return run(generateInvite);
  if(d.do==='copyCode')return run(async()=>{await navigator.clipboard.writeText($('inviteCode').value);btn.textContent='Copied';});
  if(d.do==='revoke')return run(async()=>{await api('invitations/cancel',{});modal.close();toast('Invitation cancelled');});
  if(d.do==='urgent'){
    openDialog('Urgent help',`<p class="warning">${escapeText(user.urgent[language])}</p>
      <p>Do not wait for a training ticket. This app cannot notify your bank.</p>
      <button data-create="fraud">Open fictional training case</button>`);
    return;
  }
  if(d.do==='complete')return raise(ticket.issue,ticket);
  if(d.create!==undefined)return raise(d.create);
  if(d.group)return showAnswer({route:'clarify',message:'Choose your issue',issues:Object.keys(user.issues).filter(k=>user.issues[k][0]===d.group)});
  if(d.manage)return manage(d.manage);
  if(d.filter){
    filter=d.filter;
    document.querySelectorAll('[data-filter]').forEach(b=>b.classList.toggle('active',b===btn));
    return rows();
  }
  if(d.do==='discard'){proposal=null;return detail();}
  run(async()=>{
    if(d.do==='signout'){
      try{await api('logout',{});}finally{welcome();}
    }else if(d.do==='refresh')await load(page,ticket?.ref);
    else if(d.nav){filter='All';search='';await load(d.nav);window.scrollTo(0,0);}
    else if(d.ticket){await load('detail',d.ticket);window.scrollTo(0,0);}
    else if(d.action)await change(d.action);
    else if(d.do==='suggest'){
      btn.textContent='Preparing suggestion…';
      try{
        proposal=await api('complaints/'+ticket.ref+'/suggest',{version:ticket.version});
        detail();
      }finally{btn.textContent='Review AI suggestion';}
    }
  });
});
document.addEventListener('submit',e=>{
  e.preventDefault();
  const f=e.target;
  if(f.id==='conversationForm')return run(()=>submitMessage(f.elements.message.value));
  if(f.id==='credentials')return run(()=>submitAccount(f));
  if(f.id==='passwordForm')return run(async()=>{
    const {current,replacement,confirm}=Object.fromEntries(new FormData(f));
    if(confirm!==replacement)throw new Error('Passphrases do not match.');
    await api('password',{current,replacement});welcome();toast('Passphrase changed. Sign in again.');
  });
  if(f.id==='login')run(()=>login(f.elements.key.value));
  if(f.id==='chat')run(async()=>{
    language=$('lang').value;
    const data=await api('assist',{text:f.elements.text.value,language});
    f.elements.text.value='';
    showAnswer(data);
  });
});
document.addEventListener('change',e=>{if(e.target.id==='lang')language=e.target.value;});
document.addEventListener('visibilitychange',()=>{
  // Comparing a PDF in a second window must not erase a review in progress.
  if(page==='sources'&&$('reviewDesk'))return;
  if(page==='conversation'&&$('messageBox')?.value)return;
  if(document.hidden||!user||modal.open||activeRequest||proposal||$('note')||$('agent')||$('rating')||$('answer')?.children.length||$('chat')?.elements.text.value)return;
  run(()=>load(page,ticket?.ref));
});
function init(){
  const key=location.hash.slice(1);
  if(key){
    history.replaceState(null,'','/');
    welcome();
    run(()=>login(key));
  }else if(token)run(()=>load(home));
  else welcome();
}
modal.addEventListener('close',()=>{if(!modal.open)modal.replaceChildren();});
async function boot(){
  try{
    accounts=(await (await fetch('/health/live')).json()).accounts;
    if(accounts){
      if(location.hash)history.replaceState(null,'','/');
      if(tabId)await run(()=>load(home));
      else welcome();
    }else{
      window.addEventListener('hashchange',init);init();
    }
  }catch{
    $('app').textContent='Could not open the workspace. Check the local server and reload this page.';
  }
}
boot();
