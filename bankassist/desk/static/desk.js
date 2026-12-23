'use strict';
const $ = (id) => document.getElementById(id);
const all = (s) => [...document.querySelectorAll(s)];
const icons = {
  bank: 'M2 9 12 3l10 6H2Zm3 3v6m5-3v3m4-6v6m5-6v6M3 21h18M9 12h2',
  chat: 'M21 11a9 9 0 0 1-9 9 10 10 0 0 1-4-1l-5 2 1.4-5A9 9 0 1 1 21 11ZM8 10h8m-8 4h5',
  desk: 'M3 4h7v7H3zM14 4h7v4h-7zM3 15h7v5H3zM14 12h7v8h-7z',
  book: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
  clock: 'M12 3a9 9 0 1 0 9 9 9 9 0 0 0-9-9v0m0 4v5l3 2',
  lock: 'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 4v3',
  logout: 'M10 4H4v16h6m-1-8h12m-5-5 5 5-5 5',
  shield: 'M12 2 4 5v6q0 7 8 11 8-4 8-11V5ZM12 8v5m0 3v.2',
  globe: 'M12 3a9 9 0 1 0 9 9 9 9 0 0 0-9-9M3 12h18M12 3q-8 9 0 18 8-9 0-18',
  refresh: 'M20 9a8.5 8.5 0 0 0-15-2L3 10m0-6v6h6m-5 5a8.5 8.5 0 0 0 15 2l2-3m0 6v-6h-6',
  draft: 'M14 3H4v18h16V11M9 12l9-9 3 3-9 9-4 1z',
  check: 'm4 12 5 5L20 6',
  close: 'M6 6l12 12M6 18 18 6',
  flag: 'M5 22V4q3-2 7 0t7 0v10q-3 2-7 0t-7 0',
  copy: 'M9 9h12v12H9zM5 15H3V3h12v2',
  arrow: 'M5 19 19 5M7 5h12v12',
};
for (const root of all('[data-icon]')) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(svg.namespaceURI, 'path');
  path.setAttribute('d', icons[root.dataset.icon]);
  svg.append(path);
  root.append(svg);
}
const labels = {
  pending: 'Needs review',
  approved: 'Approved',
  flagged: 'Citation flagged',
  rejected: 'Rejected',
  stale: 'Review expired',
  referred: 'Referred',
  urgent: 'Urgent',
  missing: 'Needs details',
  guide: 'Guidance',
  clarify: 'Clarification',
  refer: 'Referral',
};
const reasons = {
  retrieval_unavailable:
    'Search is unavailable. Run “python -m bankassist lab setup” in your lab environment, then prepare again.',
  billing_policy_unavailable: 'This handbook has no billing date rule. Refer to card support.',
  partial_dispense: 'The no-cash rule does not cover partial cash. Refer to ATM disputes.',
  evidence_not_released: 'This handbook row has been withdrawn. Refer for specialist review.',
  no_applicable_evidence: 'No training row covers this incident date. Refer for specialist review.',
  conflicting_fields: 'These conditions do not match a supported scenario. Verify the details.',
  unsupported_debit_state: 'The debit status falls outside this rule. Refer for specialist review.',
  pending_payment: 'A pending transaction needs further investigation.',
  facts_do_not_match: 'The first search match does not fit the confirmed facts. Refer for review.',
};
const fields = ['issue', 'language', 'authorised', 'debit', 'incident', 'recipient', 'outcome'];
const displayName = (s) => s.replaceAll('_', ' ').replace(/^./, (x) => x.toUpperCase());
const add = (root, tag, text = '', className = '') => {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = className;
  root.append(el);
  return el;
};
const clear = (id) => {
  const root = $(id);
  root.replaceChildren();
  return root;
};
function button(root, text, handler, cls = '') {
  const b = add(root, 'button', text, cls);
  b.onclick = () => run(handler);
  return b;
}
function details(root, pairs) {
  const node = add(root, 'div', '', 'details');
  for (const [label, value] of pairs) {
    add(node, 'span', label);
    add(node, 'b', value);
  }
}
let workspace,
  ticket,
  tab,
  counter = 0,
  timeout,
  busy = false;
let token = '',
  expiry;
try {
  token = sessionStorage.getItem('desk.session') || '';
} catch {
  // Browsers that disallow tab storage can still use an in-memory session.
}
function remember(next) {
  token = next;
  try {
    if (next) sessionStorage.setItem('desk.session', next);
    else sessionStorage.removeItem('desk.session');
  } catch {
    // In-memory sessions simply require a new login on refresh.
  }
}
function roleKey(value) {
  const item = value.trim().replace(/^(?:Executive|Reviewer):\s*/i, '');
  const match = item.match(/^(?:http:\/\/(?:127\.0\.0\.1|localhost):\d+\/#|#)?([\w-]{43})$/);
  if (!match)
    throw new Error(
      'The role key is missing or incomplete. Copy the whole Executive or Reviewer line, including # and the characters after it.',
    );
  return match[1];
}
const initialLink = location.hash;
if (initialLink) history.replaceState(null, '', location.pathname);
// Navigating from the bare address to a role URL can be a same-document navigation.
// Reinitialize the entire workspace so no pending edits or role state cross sessions.
window.addEventListener('hashchange', () => {
  if (location.hash) location.reload();
});
function notify(message) {
  clearTimeout(timeout);
  $('toast').textContent = message;
  $('toast').hidden = false;
  timeout = setTimeout(() => ($('toast').hidden = true), 4000);
}
function warning(message = '') {
  $('warning').textContent = message;
  $('warning').hidden = !message;
}
function signedOut(message) {
  intakeView.reset(true);
  counter++;
  clearTimeout(expiry);
  remember('');
  ticket = null;
  busy = false;
  setBusy(false);
  $('privateLink').value = '';
  $('modal').close();
  $('workspace').hidden = $('identity').hidden = document.querySelector('nav').hidden = true;
  $('welcome').hidden = false;
  $('welcomeText').textContent = message;
}
async function api(path, body, auth = token) {
  const res = await fetch('/api/' + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + auth },
    body: JSON.stringify(body),
  });
  const value = await res.json();
  if (!res.ok) {
    if (res.status === 401) signedOut(value.detail);
    throw new Error(value.detail || 'Unable to complete that request.');
  }
  return value;
}
async function run(fn) {
  try {
    await fn();
  } catch (e) {
    warning(e.message);
    if (!$('welcome').hidden) $('welcomeText').textContent = e.message;
  }
}
function showModal(title) {
  $('modalTitle').textContent = title;
  clear('buttons');
  if (!$('modal').open) $('modal').showModal();
  return clear('modalBody');
}
$('close').onclick = () => $('modal').close();
function confirmAction(title, body, action, fn) {
  add(showModal(title), 'p', body);
  button($('buttons'), 'Cancel', () => $('modal').close());
  button(
    $('buttons'),
    action,
    async () => {
      $('modal').close();
      await fn();
    },
    'primary',
  );
}
function prompt() {
  const issue = $('issue').value,
    upi = issue === 'upi';
  const controls = upi ? document.querySelector('.extra') : document.querySelector('.facts');
  if ($('prepare').parentNode !== controls) controls.append($('prepare'));
  const financial = ['atm', 'card', 'partial', 'upi'].includes(issue);
  $('authField').hidden = !financial;
  $('debitField').hidden = !financial || issue === 'partial';
  $('dateField').hidden = !['atm', 'card', 'upi', 'kyc'].includes(issue);
  document.querySelector('.extra').hidden = !upi;
  const key =
    upi &&
    $('recipient').value !== 'unknown' &&
    (($('outcome').value === 'no-credit' && $('recipient').value === 'person') ||
      ($('outcome').value === 'no-confirmation' && $('recipient').value === 'merchant'))
      ? $('recipient').value
      : issue;
  const language = $('language').value;
  $('message').lang = language === 'hi' ? 'hi' : 'en';
  $('message').textContent =
    '“' + workspace.prompts[key][['en', 'hi', 'hinglish'].indexOf(language)] + '”';
}
function payload(urgent = false) {
  const form = Object.fromEntries(fields.map((id) => [id, $(id).value]));
  if ($('authField').hidden) form.authorised = 'unknown';
  if ($('debitField').hidden) form.debit = 'unknown';
  if ($('dateField').hidden || !form.incident) form.incident = null;
  if (form.issue !== 'upi') form.recipient = form.outcome = 'unknown';
  form.urgent = urgent;
  return { form, reply: $('reply').value, opening: $('opening').value };
}
function sourceDetail(root, e) {
  const h = e.handbook;
  const row = add(root, 'div', '', 'rowTitle');
  add(row, 'span', e.rule.split('/')[1], 'key');
  add(row, 'h3', e.title);
  add(root, 'blockquote', e.locked_step);
  details(root, [
    ['Source', h.authority],
    ['Location', 'Page ' + h.page + ' · Row ' + h.row + ' · ' + h.edition],
    ['Validity', h.valid_from + ' to ' + h.valid_to],
  ]);
}
function showEvidence() {
  const root = clear('evidence'),
    notes = ticket?.review;
  $('flag').hidden = !notes?.evidence || !['pending', 'approved'].includes(ticket.status);
  $('source').hidden = !notes?.evidence;
  $('team').textContent = notes ? 'Team · ' + notes.team : '';
  if (!notes) {
    add(root, 'p', 'The matched source will appear here after the case is checked.');
    return;
  }
  if (ticket.status === 'stale') {
    $('source').hidden = true;
    add(root, 'p', 'The handbook has changed. Prepare a new draft to verify the current source.');
    return;
  }
  if (notes.evidence) {
    sourceDetail(root, notes.evidence);
    return;
  }
  if (ticket.route === 'urgent') {
    add(root, 'h3', 'Urgent fraud response');
    add(root, 'p', 'Use the fixed safety message immediately. Search and language models were skipped.');
    const a = add(root, 'a', 'RBI · KYC fraud awareness leaflet');
    a.href = notes.reference;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    if (notes.follow_up?.length)
      add(root, 'p', 'Follow up separately · ' + notes.follow_up.join(', ').toUpperCase());
  } else if (ticket.route === 'clarify') {
    add(root, 'h3', 'One fact is missing');
    add(root, 'p', 'Confirm the highlighted field before looking up a handbook row.');
    add(root, 'blockquote', 'Needed · ' + displayName(notes.missing || 'recipient'));
  } else {
    add(root, 'h3', 'No eligible handbook row');
    add(
      root,
      'p',
      reasons[notes.reason] ||
        'No supported step could be verified. Refer this case to the indicated team.',
    );
  }
}
function draw(current, loading = false) {
  ticket = current;
  const status = ticket?.status,
    route = ticket?.route,
    ready = status === 'approved',
    pending = status === 'pending';
  $('status').textContent = loading ? 'Checking…' : labels[status] || 'Draft needed';
  $('status').className = 'badge ' + (route === 'urgent' && pending ? 'urgent' : status || '');
  if (route === 'urgent' && pending) $('status').textContent = 'Urgent · Needs review';
  $('approve').disabled = !pending;
  $('reject').disabled = !ready && !pending;
  $('copy').disabled = !ready;
  $('opening').disabled = !!ticket && route !== 'guide';
  for (const field of fields) $(field).classList.toggle('needed', ticket?.review.missing === field);
  $('answer').className = 'text ' + (route === 'urgent' ? 'urgent' : !ticket?.text ? 'missing' : '');
  $('answer').lang = ticket?.reply === 'hi' ? 'hi' : 'en';
  $('answer').textContent = loading
    ? 'Checking the case and its evidence…'
    : status === 'stale'
      ? 'The previous approval is no longer valid. Prepare a new draft.'
      : ticket?.text ||
        (ticket
          ? 'No customer reply. Refer this case for review.'
          : 'Prepare a draft to check the updated details.');
  const wording = ticket?.review.wording;
  const info = {
    local_choice_A: 'Local LLM selected the standard opening.',
    local_choice_B: 'Local LLM selected the empathetic opening.',
    fixed_fallback: 'Local model unavailable. Using the standard opening.',
  };
  $('hint').textContent = ready
    ? 'Approved for manual copy in this exercise only.'
    : status === 'flagged'
      ? 'A reviewer can now inspect the reported citation.'
      : status === 'rejected'
        ? 'Rejected. Prepare again to start a new review.'
        : route === 'clarify'
          ? 'Confirm one detail before giving guidance.'
          : route === 'refer'
            ? 'No message has been sent and no handoff has been made.'
            : route === 'urgent'
              ? 'Fixed safety script · No model used.'
              : info[wording] || 'Check the wording against the source before approving.';
  showEvidence();
}
function setBusy(value) {
  busy = value;
  for (const id of [...fields, 'prepare', 'reply']) $(id).disabled = value;
  if (value) $('opening').disabled = true;
}
async function prepare(urgent = false) {
  const seq = ++counter;
  warning();
  $('toast').hidden = true;
  if (urgent) {
    const d = showModal('Urgent safety message');
    add(d, 'p', workspace.urgent[$('reply').value], 'text urgent');
    add(
      d,
      'p',
      'Use the fraud response process immediately. No external action has been taken.',
      'muted',
    );
  }
  const data = payload(urgent);
  draw(null, true);
  setBusy(true);
  try {
    const response = await api('prepare', data);
    if (seq === counter) draw(response);
  } catch (e) {
    if (seq === counter) {
      draw(null);
      warning(e.message);
    }
  } finally {
    if (seq === counter) setBusy(false);
  }
}
async function edited(id) {
  const old = ticket;
  counter++;
  draw(null);
  warning();
  $('toast').hidden = true;
  if (id === 'issue') {
    $('authorised').value = 'unknown';
    $('debit').value = 'unknown';
    $('recipient').value = $('outcome').value = 'unknown';
  }
  prompt();
  if (old) await api('action', { ref: old.ref, action: 'edit' });
  if (old?.status === 'approved') notify('Approval cleared after the change.');
  if (($('authorised').value === 'no' && !$('authField').hidden) || $('issue').value === 'fraud')
    await prepare();
}
async function action(op) {
  if (!ticket || busy) return;
  const seq = ++counter,
    old = ticket;
  setBusy(true);
  try {
    const result = await api('action', { ref: old.ref, action: op });
    if (seq !== counter) return;
    if (op === 'copy') {
      try {
        await navigator.clipboard.writeText(result.text);
        notify('Approved reply copied.');
      } catch {
        warning('Clipboard unavailable. Enable clipboard access for this local page.');
      }
      draw(old);
    } else {
      draw(result);
      notify(
        {
          approve: 'Draft approved for manual copy.',
          flag: 'Citation sent to the local review queue.',
          reject: 'Draft rejected.',
        }[op],
      );
    }
  } catch (e) {
    if (seq === counter) {
      draw(null);
      warning(e.message);
    }
  } finally {
    if (seq === counter) setBusy(false);
  }
}
for (const id of fields) $(id).onchange = () => run(() => edited(id));
for (const id of ['opening', 'reply'])
  $(id).onchange = () => run(() => prepare(!!ticket?.review.inputs.urgent));
$('prepare').onclick = () => run(() => prepare());
$('urgent').onclick = () =>
  tab === 'intake' ? intakeView.urgent(workspace.urgent) : run(() => prepare(true));
$('approve').onclick = () => run(() => action('approve'));
$('reject').onclick = () =>
  confirmAction(
    'Reject this draft?',
    'This reply will no longer be available for approved copying.',
    'Reject',
    () => action('reject'),
  );
$('flag').onclick = () =>
  confirmAction(
    'Flag this citation?',
    'This blocks the current reply and adds the source to the reviewer’s queue. The handbook stays unchanged.',
    'Flag citation',
    () => action('flag'),
  );
$('copy').onclick = () => run(() => action('copy'));
$('source').onclick = () => {
  const d = showModal('Handbook excerpt'),
    e = ticket.review.evidence;
  sourceDetail(d, e);
  add(d, 'p', e.description);
  add(d, 'p', e.handbook.bank + ' · Training only', 'muted');
};
function handbook() {
  const reviewer = workspace.role === 'reviewer',
    reports = clear('reports'),
    rows = clear('rows');
  reports.hidden = !workspace.flags.length;
  add(reports, 'h2', 'Reported citations');
  for (const f of workspace.flags) {
    const row = add(reports, 'div', '', 'item');
    add(row, 'span', f.key, 'key');
    add(row, 'span', 'Review ' + f.ref.slice(0, 8) + ' · Revision ' + f.revision, 'grow');
    button(row, 'Mark reviewed', async () => {
      await api('flags/' + f.ref + '/resolve', {});
      await switchTo('book');
    });
  }
  add(rows, 'h2', 'Training handbook · Revision ' + workspace.revision);
  for (const record of workspace.rows) {
    const row = add(rows, 'div', '', 'item'),
      body = add(row, 'div', '', 'grow'),
      line = add(body, 'div', '', 'rowTitle');
    add(line, 'span', record.key, 'key');
    add(line, 'h3', record.title);
    add(body, 'p', record.step);
    add(
      body,
      'p',
      'Page ' +
        record.page +
        ' · Row ' +
        record.row +
        ' · ' +
        record.edition +
        ' · ' +
        record.from +
        ' to ' +
        record.to,
      'muted',
    );
    add(
      row,
      'span',
      record.active ? 'Active' : 'Withdrawn',
      'badge ' + (record.active ? 'approved' : 'rejected'),
    );
    if (reviewer) {
      const verb = record.active ? 'Withdraw' : 'Restore';
      button(
        row,
        verb,
        () =>
          confirmAction(
            verb + ' ' + record.key + '?',
            'Changing this handbook revision expires all pending and approved guidance. Earlier drafts will require a fresh review.',
            verb,
            async () => {
              await api('handbook', {
                key: record.key,
                revision: workspace.revision,
                active: !record.active,
              });
              await switchTo('book');
              notify('Handbook updated.');
            },
          ),
        record.active ? 'danger' : '',
      );
    }
  }
}
function activity() {
  const root = clear('events');
  add(root, 'h2', 'Recent decisions');
  if (!workspace.events.length) add(root, 'p', 'Activity will appear as the desk is used.', 'muted');
  for (const event of workspace.events) {
    const row = add(root, 'div', '', 'item'),
      body = add(row, 'div', '', 'grow');
    add(body, 'h3', displayName(event.action) + (event.route ? ' · ' + labels[event.route] : ''));
    add(
      body,
      'p',
      [
        displayName(event.role),
        event.ref?.slice(0, 8),
        event.key,
        event.reason && displayName(event.reason),
        'Revision ' + event.revision,
        event.ms === null ? null : event.ms + ' ms',
      ]
        .filter(Boolean)
        .join(' · '),
      'muted',
    );
    add(row, 'span', new Date(event.time).toLocaleTimeString(), 'muted');
  }
}
async function switchTo(next, fetch = true) {
  warning();
  if (fetch) workspace = await api('workspace');
  if (tab === 'intake' && next !== tab) intakeView.reset(true);
  tab = next;
  const reviewer = workspace.role === 'reviewer';
  for (const b of all('[data-tab]')) {
    b.hidden = reviewer && ['case', 'intake'].includes(b.dataset.tab);
    b.setAttribute('aria-current', b.dataset.tab === tab ? 'page' : 'false');
    $(b.dataset.tab).hidden = b.dataset.tab !== tab;
  }
  $('title').textContent = {
    case: 'Case review',
    intake: 'Complaint intake',
    book: 'Handbook',
    events: 'Activity',
  }[tab];
  $('subtitle').textContent = {
    case: 'Check the sample facts and review the draft. No messages are sent.',
    intake: 'Confirm one fact at a time before consulting the local research PDFs.',
    book: 'Fictional policy rows for this exercise. Changes last until the desk restarts.',
    events: 'Recent actions in this local exercise. Case text is excluded.',
  }[tab];
  $('urgent').hidden = !['case', 'intake'].includes(tab);
  $('refresh').hidden = ['case', 'intake'].includes(tab);
  if (tab === 'intake') return;
  if (tab === 'book') handbook();
  else if (tab === 'events') activity();
  else if (!busy) {
    prompt();
    draw(workspace.current);
  }
}
for (const b of all('[data-tab]')) b.onclick = () => run(() => switchTo(b.dataset.tab));
$('refresh').onclick = () => run(() => switchTo(tab));
$('signout').onclick = () =>
  run(async () => {
    try {
      await api('logout', {});
    } finally {
      signedOut('Signed out. Open a role link from the terminal to start again.');
    }
  });
async function start(link) {
  if (link) {
    const key = roleKey(link);
    const login = await api('login', {}, key);
    remember(login.token);
  }
  if (!token) return;
  workspace = await api('workspace');
  $('welcome').hidden = true;
  $('workspace').hidden = $('identity').hidden = document.querySelector('nav').hidden = false;
  $('role').textContent = displayName(workspace.role);
  $('avatar').textContent = workspace.role === 'executive' ? 'EX' : 'RV';
  clearTimeout(expiry);
  expiry = setTimeout(() => {
    if (token) signedOut('Session ended. Reopen a role link from the terminal.');
  }, workspace.expires_in * 1000);
  if (workspace.role === 'reviewer') {
    await switchTo('book', false);
    return;
  }
  const current = workspace.current;
  if (current) {
    const form = current.review.inputs;
    for (const id of fields) $(id).value = id === 'incident' ? current.review.incident || '' : form[id];
    $('reply').value = current.reply;
    $('opening').value = current.opening;
  }
  await switchTo('case', false);
  if (!current) await prepare();
}
window.addEventListener('focus', () =>
  run(async () => {
    if (!token || !ticket || busy || tab !== 'case') return;
    const ref = ticket.ref;
    const latest = await api('workspace');
    if (busy || ticket?.ref !== ref) return;
    if (latest.current?.ref !== ref) {
      draw(null);
      warning('This case was replaced. Prepare a fresh draft.');
    } else if (latest.current.status !== ticket.status) draw(latest.current);
  }),
);
async function join(link) {
  const message = $('welcomeText');
  const field = $('privateLink');
  field.value = '';
  field.disabled = $('enter').disabled = true;
  message.classList.remove('error');
  if (link || token) message.textContent = 'Opening your desk…';
  try {
    await start(link);
  } catch (error) {
    message.classList.add('error');
    message.textContent =
      error instanceof TypeError
        ? 'Cannot reach the desk. Check that BankAssist is running and use its latest link.'
        : error.message;
  } finally {
    field.disabled = $('enter').disabled = false;
  }
}
$('join').addEventListener('submit', (event) => {
  event.preventDefault();
  if (!$('enter').disabled) join($('privateLink').value);
});
const intakeView = attachIntake({ $, api, add, clear, details, displayName });
join(initialLink);
