'use strict';
const trainingBanks = {'training-a':'Training bank A','training-b':'Training bank B'};

// State belongs to this view. Leaving it (including sign-out) discards the snapshot.
async function openSources(selected) {
  selected ??= $('reviewDesk')?.dataset.item;
  const top = heading('Source review', 'Compare a passage with the original PDF before approving it for staff training.', reload());
  shell(top+'<p role="status">Checking local PDFs and shared conditions…</p>');
  let report;
  try {
    report = await api('source-reviews');
  } catch(error) {
    if (user) shell(top+'<p>Could not load source review. Try Refresh.</p>');
    throw error;
  }
  const esc = escapeText;
  const states = {
    candidate:'Candidate', pending:'Pending', approved:'Approved', rejected:'Rejected', retired:'Retired',
    expired:'Expired', changed:'Changed', withdrawn:'Withdrawn', unavailable:'Unavailable'
  };
  const banks = trainingBanks;
  const blocked = {
    expired:'The UTC review deadline has passed.',
    changed:'The extraction differs from the recorded version. The preview shows the current source.',
    withdrawn:'This extraction has been withdrawn from the research collection.',
    unavailable:'The verified copy is missing or cannot be read.'
  };
  const items = report.items;
  const active = state => items.filter(r=>r.status===state).length;
  const issueList = Object.entries(report.issues).map(([key,message])=>`<p><strong>${esc(key)}</strong> · ${esc(message)}</p>`).join('');
  const counts = `<div class="sr-metrics">
    <div><small>Verified passages</small><strong>${items.filter(r=>r.evidence).length}</strong></div>
    <div><small>Pending review</small><strong>${active('pending')}</strong></div>
    <div><small>Approved for training</small><strong>${active('approved')}</strong></div>
    <div><small>Blocked or expired</small><strong>${items.filter(r=>blocked[r.status]).length}</strong></div>
  </div>`;
  const issues = issueList ? `<details class="sr-issues"><summary>Unavailable sources (${Object.keys(report.issues).length})</summary>${issueList}</details>` : '';
  const empty = `<div class="card padded"><h2>No verified passages yet</h2>
    <p>Run <code>python -m bankassist collect</code> in the project environment to collect the registered PDFs. Refresh after collection.</p></div>`;
  shell(top+`<div id="reviewDesk">${counts}
    <div class="sr-boundary">${icon('shield')} Staff approval keeps passages internal. Customer chat requires a separate release of the short explanation.</div>
    ${items.length ? `<div class="sr-grid">
      <section class="card sr-queue" aria-label="Passage queue">
        <div class="sr-controls"><h2>Passages</h2>
          <input type="search" id="srSearch" placeholder="Search title, ID or topic" aria-label="Search passages">
          <select id="srFilter" aria-label="Filter by review status">${options({all:'All statuses',...states},'all')}</select>
        </div><div id="srRows"></div>
      </section>
      <section class="card sr-panel" id="srDetail" aria-label="Selected passage"></section>
    </div>` : empty}
    ${issues}</div>`);
  if(!items.length)return;
  const root = $('reviewDesk');
  let current = items.find(row=>row.item===selected) ||
    items.find(row=>row.status===(admin()?'pending':'candidate')) || items[0];
  const badge = row => `<span class="tag sr-${row.status}">${states[row.status]}</span>`;
  const bankField = `<label>Fictional bank<select name="bank" required>
    <option value="">Choose a bank</option>${options(banks,'')}</select></label>`;
  const attestation = `<label class="sr-agree"><input required type="checkbox" name="compared">
    I checked the text, shared conditions and proposed scope against the pinned PDF for this exercise.</label>`;

  function releasePanel(row){
    const r=row.release;
    if(!r)return '';
    const label=r.enabled?'Enabled in training chat':'Off in training chat';
    const copy=Object.entries(r.wording).map(([lang,[summary,action]])=>
      `<div lang="${lang==='hinglish'?'hi-Latn':lang}"><strong>${esc(languages[lang])}</strong>
        <p>${esc(summary)}</p><p>${esc(action)}</p></div>`).join('');
    return `<section class="sr-release"><div class="sr-line"><h3>Customer explanation</h3>
      <span class="tag ${r.enabled?'sr-approved':'sr-pending'}">${label}</span></div>
      <p>Only this summary, the practice follow-up and the source reference can appear in a matching customer chat.</p>
      <details><summary>Review all three languages</summary>${copy}
        <small>${esc(r.citation.edition)} · Row ${esc(r.citation.row)} · Pages 3–4</small>
        ${admin()&&!r.enabled?`<form data-sr="release">
          <label class="sr-agree"><input required type="checkbox" name="reviewed">
            I reviewed each language and the citation for this training bank and incident window.</label>
          <button class="primary">Enable in training chat</button></form>`:''}
      </details>
      ${r.reviewer?`<small>Last change by ${esc(r.reviewer)} · ${timeLabel(r.stamp)}</small>`:''}
      ${admin()&&r.enabled?'<form data-sr="release"><button class="sr-close">Stop showing in chat</button></form>':''}
    </section>`;
  }

  function form(row,last) {
    if(blocked[row.status])return `<p class="warning">${blocked[row.status]} This version is excluded from training checks.</p>`;
    if(row.status==='approved') return `<form data-sr="check">
      <h3>Check a fictional case</h3>
      <div class="sr-dates">${bankField}<label>Incident date<input required type="date" name="incident"></label></div>
      <button>Check eligibility</button><p role="status" id="srResult"></p></form>`;
    if(row.status==='pending'){
      return admin() ? `<form data-sr="approve">${attestation}
        <button class="primary">Approve for training</button></form>` :
        '<p>An administrator must review this proposal independently.</p>';
    }
    if(admin())return '<p>An active executive can propose the next version from their workspace.</p>';
    return `<form data-sr="submit"><h3>Propose version ${(last?.version||0)+1}</h3>
      <p>Choose the incident window for this exercise. The review deadline is separate.</p>
      <div class="sr-dates">${bankField}
        <label>Review valid through (UTC)<input required type="date" min="${report.today}" name="review_until"></label>
        <label>Incidents from<input required type="date" name="valid_from"></label>
        <label>Incidents through<input required type="date" name="valid_to"></label>
      </div>${attestation}<button class="primary">Submit for review</button></form>`;
  }

  function preview(e) {
    if(!e)return '<h2 id="srTitle" tabindex="-1">Past review</h2>';
    return `<h2 id="srTitle" tabindex="-1">${esc(e.heading)}</h2>
      <p>${esc(e.publisher)} · ${esc(e.title)} · ${esc(e.edition)}</p>
      <button data-pdf type="button">${icon('book')} Download verified PDF</button>
      <div class="sr-quote"><strong>Passage · Page ${e.pages.join(', ')}</strong><p>${esc(e.text)}</p>
      ${e.conditions ? `<strong>Shared conditions · Page ${e.context_pages.join(', ')}</strong><p>${esc(e.conditions)}</p>` : ''}</div>
      <details><summary>Scope and file details</summary>
        <p>${esc(e.scope_note)}</p><small>Research extraction · ${esc(e.extraction)}</small>
        <small>PDF SHA-256</small><code>${esc(e.pdf)}</code>
        <small>Passage fingerprint</small><code>${esc(e.revision)}</code>
      </details>`;
  }

  function history(events) {
    if(!events.length)return '';
    const entries = events.map((h,i)=>`<li class="${i===0?'latest':''}">
      <strong>Version ${h.version} · ${states[h.state]}</strong>
      <small>${esc(h.reviewer)} · ${timeLabel(h.stamp)}</small>
      <small>${banks[h.bank]} · ${h.valid_from} to ${h.valid_to} · Review through ${h.review_until} UTC</small>
      ${h.reason ? `<p>${esc(report.reasons[h.reason])}</p>` : ''}
      <details><summary>Revision · ${esc(h.edition)}</summary><small>Passage fingerprint</small>
        <code>${esc(h.revision)}</code><small>PDF SHA-256</small><code>${esc(h.pdf)}</code></details>
      </li>`).join('');
    return `<hr><h3>Review history</h3><ol>${entries}</ol>`;
  }

  function detail(row) {
    if(!row)return '<p>No matching passages. Try another filter.</p>';
    const last = row.history[0];
    const open = ['approved','pending'].includes(last?.state);
    const close = last?.state==='pending'?'Reject proposal':'Retire approval';
    const terms = open ? `<div class="sr-terms"><strong>Version ${last.version} · ${banks[last.bank]}</strong>
      <p>Incidents from ${last.valid_from} through ${last.valid_to}</p>
      <small>Review valid through ${last.review_until} UTC · ${states[last.state]} by ${esc(last.reviewer)}</small></div>` : '';
    return `<div class="sr-line"><strong>${esc(row.item)}</strong>${badge(row)}</div>
      ${preview(row.evidence)}<hr>${terms}${form(row,last)}${releasePanel(row)}
      ${admin()&&open?`<button data-close-review class="sr-close">${close}</button>`:''}
      ${history(row.history)}`;
  }

  function render() {
    const term = $('srSearch').value.toLowerCase().trim(), state = $('srFilter').value;
    const visible = items.filter(({item,evidence:e,status})=>
      (state==='all'||state===status)&&[item,e?.heading,e?.title,e?.topics].join(' ').toLowerCase().includes(term));
    if(!visible.includes(current))current=visible[0];
    $('srRows').innerHTML = visible.map(row=>`<button data-row="${items.indexOf(row)}" aria-pressed="${row===current}">
      <span class="sr-line"><strong>${esc(row.item)}${row.release?.enabled?' · Chat':''}</strong>${badge(row)}</span>
      <span class="sr-caption">${esc(row.evidence?.heading || 'Archived source')}</span>
    </button>`).join('');
    if(root.dataset.item!==current?.item || !$('srDetail').hasChildNodes()){
      root.dataset.item=current?.item||'';
      $('srDetail').innerHTML=detail(current);
    }
    $('srRows').querySelector('[aria-pressed=true]')?.scrollIntoView({block:'nearest'});
  }

  async function act(action,values,row) {
    const last = row.history[0];
    const payload = {item:row.item, seq:last?.seq||0,
      revision:action==='submit'?row.evidence.revision:last.revision,...values};
    if(action==='check'){
      $('srResult').textContent='';
      const result=await api('source-reviews/check',payload);
      const form=root.querySelector('[data-sr=check]');
      if(row!==current||!form||form.elements.bank.value!==values.bank||form.elements.incident.value!==values.incident)return;
      const message={outside_window:'Incident outside the agreed dates.',different_bank:'Different training bank.'};
      $('srResult').textContent=result.eligible?'Eligible for staff review. Customer visibility is managed separately.':
        message[result.reason]||'No longer eligible. Refresh to see the latest review.';
      return;
    }
    if(action==='release'){
      const {fingerprint,change,enabled}=row.release;
      await api('source-reviews/release',{...payload,fingerprint,change,enabled:!enabled});
      toast(enabled?'Customer explanation disabled':'Explanation enabled in training chat');
      await openSources(row.item);
      return;
    }
    const result=await api('source-reviews',{...payload,action});
    modal.close();
    toast('Version '+result.version+' · '+states[result.state]);
    await openSources(row.item);
  }

  root.addEventListener('submit',event=>{
    event.preventDefault();
    event.stopPropagation();
    const values=Object.fromEntries(new FormData(event.target));
    if(values.compared)values.compared=true;
    if(values.reviewed)values.reviewed=true;
    if(values.valid_from>values.valid_to)return warn(new Error('Choose an end date on or after the start date.'));
    $('notice').hidden=true;
    run(()=>act(event.target.dataset.sr,values,current));
  });
  root.addEventListener('click',event=>{
    const btn=event.target.closest('button');
    if(!btn||btn.form)return;
    event.stopPropagation();
    if(activeRequest)return;
    if(btn.dataset.row!==undefined){
      current=items[Number(btn.dataset.row)];
      render();
      $('srTitle').focus();
    }else if(btn.hasAttribute('data-pdf')){
      const hash=current.evidence.pdf;
      run(async()=>{
        const url=URL.createObjectURL(await api('source-reviews/pdf/'+hash,undefined,token,{download:true}));
        const a=document.createElement('a');
        a.href=url;a.download='source-'+hash.slice(0,12)+'.pdf';a.click();
        setTimeout(()=>URL.revokeObjectURL(url),30000);
      });
    }else if(btn.hasAttribute('data-close-review')){
      const row=current;
      const reject=row.history[0].state==='pending';
      openDialog(btn.textContent+'?',`<p>${esc(row.item)} · Version ${row.history[0].version}. A new proposal will require a fresh review.</p>
        <form id="srClose"><label>Reason<select name="reason" required><option value="">Select a reason</option>
        ${options(report.reasons,'')}</select></label><button class="primary wide">${esc(btn.textContent)}</button></form>`);
      $('srClose').onsubmit=e=>{
        e.preventDefault();e.stopPropagation();
        const values=Object.fromEntries(new FormData(e.target));
        run(()=>act(reject?'reject':'retire',values,row));
      };
    }
  });
  root.addEventListener('input',e=>{
    if(activeRequest)return;
    if(e.target.id==='srSearch'||e.target.id==='srFilter')render();
    else if($('srResult'))$('srResult').textContent='';
  });
  render();
}

// This read-only panel never creates an approval token or a timeline entry.
function reviewDraft(draft) {
  const esc=escapeText;
  const method={
    used:'Qwen selected the wording',
    cached:'Reused Qwen selection',
    manual:'Template · Selected by reviewer',
    cooldown:'Template · Qwen retry paused',
    low_memory:'Template · Low available memory',
    disabled:'Template · Qwen off',
    busy:'Template · Qwen busy',
    invalid:'Template · Wording rejected',
    unavailable:'Template · Qwen unavailable'
  };
  const lang=draft.language==='hinglish'?'hi-Latn':esc(draft.language);
  return `<div id="reviewDraft" tabindex="-1">
    <div class="sr-line"><strong>Review draft · ${esc(languages[draft.language])}</strong>
      <span>${esc(method[draft.qwen_status])}</span></div>
    <p lang="${lang}">${esc(draft.text)}</p>
    <details class="sr-alternative"><summary>Compare other wording</summary>
      <p lang="${lang}">${esc(draft.alternative)}</p>
      <small>Both options use the same verified evidence. Neither is sent.</small>
    </details>
    <strong>Check against the PDF</strong>
    <p class="sr-check">[1] Reported issue · “${esc(draft.finding)}”</p>
    <p class="sr-check">[2] Domestic scope · “${esc(draft.scope)}”</p>
    <small>Read the full conditions below. The draft asks about the current outcome.
    It cannot confirm a reversal or compensation.</small>
  </div>`;
}

async function previewEvidence(current) {
  openDialog('PDF evidence','<section id="pdfPreview" aria-live="polite"></section>');
  const box=$('pdfPreview');
  const controller=new AbortController();
  const path='complaints/'+current.ref+'/evidence';
  const visible=()=>modal.open&&box.isConnected&&ticket===current&&!document.hidden;
  let timerId;
  const close=()=>{if(box.isConnected)modal.close();};
  const hide=()=>{if(document.hidden)close();};
  modal.addEventListener('close',()=>{
    controller.abort();
    clearTimeout(timerId);
    document.removeEventListener('visibilitychange',hide);
    box.replaceChildren();
  },{once:true});
  document.addEventListener('visibilitychange',hide);
  const esc=escapeText;
  const reasons={
    no_confirmed_scope:'This complaint has no eligible, confirmed training bank and payment details.',
    different_bank:'The approved passage covers another training bank.',
    outside_window:'The incident falls outside the approved dates.',
    expired:'The review deadline has passed.',
    withdrawn:'The research extraction was withdrawn.',
    changed:'The evidence or decision changed. Refresh the complaint and check again.',
    retired:'The previous approval was retired.',
    unavailable:'The verified passage is unavailable. Check the source collection.',
    no_match:'Search did not confirm a matching passage.',
    unsupported_context:'The passage or its conditions do not support a review draft.',
    search_unavailable:'Search is unavailable. Check the local search setup.'
  };
  function withhold(reason){
    box.innerHTML=`<h3>Evidence withheld</h3><p class="warning">${esc(reasons[reason]||
      'No active approval covers this case. Check Source review.')}</p>
      <p>Continue with manual review. No PDF text has been shared with the customer.</p>`;
  }
  async function request(preview,templateOnly=false){
    clearTimeout(timerId);
    box.textContent=preview?'Rechecking the PDF and preparing a review draft…':'Checking current approvals and local files…';
    const form={version:current.version};
    if(preview){
      if(templateOnly)form.template_only=true;
      form.seq=preview.approval.seq;
      form.revision=preview.evidence.revision;
    }
    let result;
    try{
      result=await api(path+(preview?'/draft':''),form,token,{signal:controller.signal});
    }catch(error){
      if(controller.signal.aborted||!visible())return;
      box.replaceChildren();
      throw error;
    }
    if(!visible())return;
    timerId=setTimeout(close,60000);
    if(result.status==='withheld')return withhold(result.reason);
    if(result.customer_ready!==false)return withhold('changed');
    if(preview){
      if(result.status!=='draft'||result.version!==form.version||result.seq!==form.seq||
          result.revision!==form.revision||!result.draft||
          !preview.evidence.text.startsWith(result.draft.finding)||
          !preview.evidence.conditions.includes(result.draft.scope))return withhold('changed');
      render(preview,result.draft);
    }else if(result.status==='preview')render(result);
    else withhold('changed');
  }
  function highlight(text,quote){
    if(!quote)return esc(text);
    const start=text.indexOf(quote);
    if(start<0)return esc(text);
    return esc(text.slice(0,start))+'<mark>'+esc(quote)+'</mark>'+esc(text.slice(start+quote.length));
  }
  function render(data,draft){
    const {evidence:e,approval:a,ranking:r}=data;
    const actions=user.qwen?
      '<div class="actions"><button type="button" class="primary" id="templateReview">Use template</button><button type="button" id="prepareReview">Ask Qwen</button></div>':
      '<button type="button" class="primary" id="prepareReview">Prepare review draft</button>';
    box.innerHTML=`<div class="sr-boundary">${icon('shield')}Staff training only · No customer release</div>
      <h3>${esc(e.source)} · ${esc(e.locator)} · ${esc(e.heading)}</h3>
      <p>${esc(e.publisher)} · ${esc(e.title)} · ${esc(e.edition)}</p>
      <div class="sr-terms"><strong>${esc(trainingBanks[data.bank])} · ${esc(data.incident)}</strong>
        <small>Approved version ${a.version} · Incidents from ${a.valid_from} through ${a.valid_to}</small>
        <small>Review valid through ${a.review_until} UTC</small></div>
      ${draft?reviewDraft(draft):actions}
      <div class="sr-quote"><strong>[1] Passage · Page ${e.pages.join(', ')}</strong><p>${highlight(e.text,draft?.finding)}</p>
        ${e.conditions?`<strong>[2] Shared conditions · Page ${e.context_pages.join(', ')}</strong><p>${highlight(e.conditions,draft?.scope)}</p>`:''}</div>
      <details><summary>How this matched</summary>
        <p>${esc(r.method)} · ${r.eligible} eligible · Keyword rank ${r.keyword_rank} · Vector rank ${r.vector_rank} · Hybrid rank ${r.hybrid_rank}</p>
        <small>Decision sequence ${a.seq} · Passage fingerprint</small><code>${esc(e.revision)}</code>
        <small>PDF SHA-256</small><code>${esc(e.pdf)}</code>
      </details>
      <small>This snapshot closes after one minute or when you leave this tab. Open it again for a fresh check.</small>`;
    if(draft)$('reviewDraft').focus();
    else{
      $('prepareReview').onclick=()=>run(()=>request(data));
      if($('templateReview'))$('templateReview').onclick=()=>run(()=>request(data,true));
    }
  }
  await request();
}
