'use strict';

// A turn sends only this local training example and the executive's current
// choices. No complaint or answer is put in browser storage or the URL.
function attachIntake({ $, api, add, clear, details, displayName }) {
  const samples = {
    custom: ['', 'en'],
    upi: ['UPI se paise kat gaye', 'hinglish'],
    timing: ['असफल एटीएम निकासी के पैसे वापस जमा करने की समय सीमा क्या है', 'hi'],
    compensation: ['ATM reversal late hua hai. Kya is deri ke liye bhi kuch milta hai?', 'hinglish'],
    stranger: ['My card is still with me but a stranger withdrew cash at the ATM.', 'en'],
    duplicate: ['One card purchase, two charges.', 'en'],
    address: ['How can I change my KYC address?', 'en'],
    urgent: ['I clicked a KYC link and money went out.', 'en'],
  };
  const titles = {
    urgent: 'Urgent',
    clarify: 'Clarify',
    refer: 'Refer',
    blocked: 'Blocked',
    evidence_review: 'Check PDF',
  };
  const reasons = {
    citation_mismatch: 'The retrieved document does not match the confirmed facts. Ask a specialist to check the source.',
    conflicting_facts: 'The answers conflict with the complaint or with one another. Check the facts.',
    partial_cash: 'The no-cash row does not cover a partial withdrawal.',
    duplicate_charge: 'Two charges need a separate check of the transaction records.',
    unsupported_request: 'This request needs a procedure outside the available examples.',
    mixed_products: 'Several products are involved. Separate the issues for specialist review.',
    search_unavailable:
      'The local PDF search is unavailable. Check model setup, the index and other running searches.',
    evidence_unavailable:
      'No eligible matching passage was found. Check the PDF selection and local reviews.',
    pending_payment: 'A pending payment needs verification before classifying it as failed.',
    account_or_institution_specific: 'This requires account access or institution-specific information.',
    no_confirmed_debit: 'The account debit required by this example is unconfirmed.',
    sensitive_input:
      'Input cleared. Rephrase with fictional details and leave out identifiers and secrets.',
    unsafe_instruction: 'Input cleared. Enter only a fictional complaint.',
    unconfirmed_fact: 'A required fact could not be confirmed.',
    invalid_input: 'Enter a short fictional complaint.',
  };
  const pretty = (value) =>
    displayName(value.replaceAll('-', ' ')).replace(/\b(upi|atm|kyc|pos)\b/gi, (text) =>
      text.toUpperCase(),
    );
  let turn = 0;
  const answers = [];
  function status(label, state = '') {
    const badge = $('intakeBadge');
    badge.textContent = label;
    badge.className =
      'badge ' + (state === 'blocked' ? 'rejected' : state);
    const step = clear('intakeStep');
    step.dataset.state = state;
    step.removeAttribute('lang');
    clear('observations');
    $('previous').hidden = true;
    return step;
  }
  function reset(erase = false) {
    turn++;
    answers.length = 0;
    $('begin').textContent = 'Start intake';
    if (erase) {
      $('scenarioPick').value = 'custom';
      $('complaintText').value = '';
      $('intakeLang').value = 'en';
      $('intakeScope').value = 'research';
    }
    $('begin').disabled = !$('complaintText').value.trim();
    const root = status('Ready');
    add(root, 'h3', 'Start with a fictional complaint');
    add(
      root,
      'p',
      'Choose an example or enter a short description. Confirmed answers will appear separately from clues in the text.',
    );
    add(root, 'p', 'Use Urgent help at any time to see the fixed safety message.', 'muted');
  }
  function sourceLink(root, label, url) {
    const link = add(root, 'a', label);
    link.href = url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
  }
  function urgent(scripts) {
    const lang = $('intakeLang').value;
    reset(true);
    const root = status('Urgent', 'urgent');
    add(root, 'h3', 'Fraud reporting');
    add(root, 'p', scripts[lang]).lang = lang;
    add(root, 'p', 'Use the fraud reporting process. No report was submitted.');
    root.focus();
    // Supersede a pending server response. Help above works even offline.
    api('intake', { urgent: true, language: lang }).catch(() => {});
  }
  function reply(field, value) {
    answers.push([field, value]);
    advance();
  }
  function ask(root, data) {
    const q = data.question;
    if (data.reason === 'invalid_incident')
      add(root, 'p', 'Choose a valid exercise date on or before 21 Dec 2026.');
    add(root, 'h3', q.text).lang = data.language;
    const controls = add(root, 'div', '', 'intake-actions');
    if (q.field === 'incident') {
      const field = add(controls, 'input');
      field.type = 'date';
      field.max = '2026-12-21';
      field.required = true;
      field.setAttribute('aria-label', q.text);
      const next = add(controls, 'button', 'Continue', 'primary');
      next.onclick = () => {
        if (field.reportValidity()) reply(q.field, field.value);
      };
    }
    for (const opt of q.options) {
      const b = add(controls, 'button', opt.label);
      b.dataset.answer = opt.value;
      b.lang = data.language;
      b.onclick = () => reply(q.field, opt.value);
    }
  }
  function evidence(root, data) {
    const c = data.citation;
    const review = data.review;
    if (!review || review.audience !== 'internal' || review.customer_ready !== false ||
        review.passage_id !== c.id || !review.text || (c.context_pages.length && !review.conditions)) {
      add(root, 'p', 'Evidence is incomplete. Ask a specialist to check the source.');
      return;
    }
    add(root, 'h3', review.note).lang = data.language;
    add(root, 'p', 'Internal review only · No customer draft or policy approval.', 'review-limit');
    const panel = add(root, 'div', '', 'pdf-extract');
    add(panel, 'strong', c.publisher + ' · ' + c.source + ' / ' + c.locator);
    add(panel, 'p', c.edition + ' · Page ' + c.pages.join(', '), 'muted');
    add(panel, 'h4', c.heading);
    add(panel, 'blockquote', review.text);
    if (review.conditions) {
      const context = add(panel, 'details');
      add(context, 'summary', 'Read shared conditions · Page ' + c.context_pages.join(', '));
      add(context, 'p', review.conditions);
    }
    add(panel, 'p', c.scope_note, 'scope-note');
    add(panel, 'p', 'Extraction ' + c.extraction + ' · Verify the text and conditions against the PDF.', 'muted');
    sourceLink(panel, 'Open PDF', c.url);
    c.context_urls.forEach((url, i) => sourceLink(panel, 'Conditions · p. ' + c.context_pages[i], url));
  }
  function draw(data) {
    const root = status(titles[data.route], data.route);
    if (data.route === 'urgent' || data.route === 'blocked') {
      $('complaintText').value = '';
      $('scenarioPick').value = 'custom';
      $('begin').disabled = true;
      answers.length = 0;
    }
    if (data.question) ask(root, data);
    else if (data.route === 'urgent') {
      add(root, 'h3', data.team);
      add(root, 'p', data.safety).lang = data.language;
      if (data.follow_up.length)
        add(root, 'p', 'Follow up separately · ' + data.follow_up.join(', ').toUpperCase());
      sourceLink(root, 'Safety source', data.source);
    } else if (data.citation) {
      evidence(root, data);
    } else {
      add(root, 'h3', data.route === 'blocked' ? 'Check the input' : data.team);
      add(root, 'p', reasons[data.reason] || displayName(data.reason));
    }
    for (const [label, values] of [
      ['Clues from the text', data.signals],
      ['Confirmed answers', data.confirmed],
    ]) {
      if (!Object.keys(values).length) continue;
      const notes = $('observations');
      add(notes, 'h3', label);
      details(
        notes,
        Object.entries(values).map(([k, v]) => [pretty(k), pretty(v)]),
      );
    }
    $('previous').hidden = !answers.length;
    root.focus();
  }
  async function advance() {
    const id = ++turn;
    $('begin').disabled = true;
    const root = status('Checking');
    add(root, 'p', 'Checking the facts and available evidence…');
    try {
      const data = await api('intake', {
        text: $('complaintText').value,
        language: $('intakeLang').value,
        facts: Object.fromEntries(answers),
        checked_only: $('intakeScope').value === 'checked',
      });
      if (turn === id) draw(data);
    } catch {
      if (turn === id)
        add(
          status('Unavailable', 'refer'),
          'p',
          'Cannot complete this check. Try again or refer to a specialist.',
        );
    } finally {
      if (turn === id) {
        $('begin').disabled = !$('complaintText').value.trim();
        $('begin').textContent = answers.length ? 'Start again' : 'Start intake';
      }
    }
  }
  $('begin').onclick = () => {
    answers.length = 0;
    advance();
  };
  $('previous').onclick = () => {
    answers.pop();
    advance();
  };
  $('erase').onclick = () => {
    reset(true);
    $('complaintText').focus();
  };
  $('scenarioPick').onchange = () => {
    const [text, lang] = samples[$('scenarioPick').value];
    $('complaintText').value = text;
    $('intakeLang').value = lang;
    reset();
  };
  $('complaintText').oninput = () => {
    $('scenarioPick').value = 'custom';
    reset();
  };
  $('intakeLang').onchange = $('intakeScope').onchange = () => reset();
  reset(true);
  return { reset, urgent };
}
