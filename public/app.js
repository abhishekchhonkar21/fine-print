import { check, VERDICTS } from './checker.js';
import { CASES, POLICY } from './cases.js';

const $ = (id) => document.getElementById(id);
const OWN = 'own';
const STORE = 'fine-print-own-text';

let shown = CASES.find((c) => c.id === 'in-between').id; // opens on the interesting one
let texts = { policy: POLICY, answer: '' };
let result = null;
let selected = 0;

// ---------------------------------------------------------------- small helpers

// Text always goes in as text nodes, never as HTML.
function el(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children);
  return node;
}

function loadOwn() {
  try { return JSON.parse(localStorage.getItem(STORE)) ?? { policy: '', answer: '' }; }
  catch { return { policy: '', answer: '' }; }
}
function saveOwn() {
  try { localStorage.setItem(STORE, JSON.stringify(texts)); } catch { /* private mode: just don't remember */ }
}

function say(title, detail) {
  $('title').textContent = title;
  $('detail').textContent = detail;
}

// ---------------------------------------------------------------- marking up the answer

function drawAnswer() {
  const nodes = [];
  let at = 0;
  result.claims.forEach((claim, i) => {
    nodes.push(texts.answer.slice(at, claim.start), drawClaim(claim, i));
    at = claim.end;
  });
  nodes.push(texts.answer.slice(at));
  $('answer').replaceChildren(...nodes);
}

function drawClaim(claim, i) {
  const span = el('span', `claim ${claim.verdict}${i === selected ? ' selected' : ''}`);
  const fixes = claim.notes.filter((n) => n.fix).map((n) => n.fix).sort((a, b) => a.start - b.start);
  let at = claim.start;
  for (const fix of fixes) {
    if (fix.start < at) continue; // two marks on the same words: keep the first
    span.append(texts.answer.slice(at, fix.start));
    if (fix.end > fix.start) span.append(el('del', '', texts.answer.slice(fix.start, fix.end)));
    if (/[\w,]/.test(texts.answer[fix.start - 1] ?? '') && fix.end === fix.start) span.append(' ');
    span.append(el('ins', 'pen', fix.insert));
    if (fix.end === fix.start && fix.start < claim.end && /\w/.test(texts.answer[fix.start])) span.append(' ');
    at = fix.end;
  }
  span.append(texts.answer.slice(at, claim.end));
  const remark = penRemark(claim, fixes);
  if (remark) span.append(el('span', 'pen', remark));
  span.addEventListener('click', () => select(i));
  return span;
}

function penRemark(claim, fixes) {
  if (claim.verdict === 'unsupported') return 'where does it say this?';
  if (claim.verdict === 'contradicted' && !fixes.length) return 'policy says otherwise';
  return '';
}

function drawNotes() {
  $('notes').replaceChildren(...result.claims.map((claim, i) => {
    const button = el('button', claim.verdict,
      el('span', 'label', VERDICTS[claim.verdict]),
      el('span', 'quote', claim.text),
      ...claim.notes.map((n) => el('span', 'why', n.message)),
      ...(claim.line ? [el('span', 'where', `Policy: “${claim.line.text}”`)] : []));
    button.type = 'button';
    button.setAttribute('aria-pressed', String(i === selected));
    button.addEventListener('click', () => select(i));
    return el('li', '', button);
  }));
}

function drawPolicy() {
  const claim = result.claims[selected];
  const text = texts.policy;
  const box = $('policy');
  if (!claim.line) { box.replaceChildren(text); return; }

  // Cut the policy wherever a highlight or a circle starts or ends.
  const circles = claim.notes.filter((n) => n.at).map((n) => n.at);
  const { start, end } = claim.line;
  const cuts = [...new Set([0, start, end, text.length, ...circles.flat()])].sort((a, b) => a - b);
  const nodes = cuts.slice(0, -1).map((from, i) => {
    const to = cuts[i + 1];
    let node = text.slice(from, to);
    if (circles.some(([a, b]) => from >= a && to <= b)) node = el('span', `circled ${claim.verdict}`, node);
    return from >= start && to <= end ? el('span', 'source', node) : node;
  });
  box.replaceChildren(...nodes);

  // Bring the line into view inside the policy sheet without moving the page.
  const sheet = box.closest('.sheet');
  const line = box.querySelector('.source');
  if (line && sheet.scrollHeight > sheet.clientHeight) {
    const offset = line.getBoundingClientRect().top - sheet.getBoundingClientRect().top;
    sheet.scrollTop += offset - sheet.clientHeight / 3;
  }
}

// Changes classes only, so keyboard focus stays where it is.
function select(i) {
  selected = i;
  document.querySelectorAll('.claim').forEach((n, j) => n.classList.toggle('selected', j === i));
  document.querySelectorAll('#notes button').forEach((n, j) => n.setAttribute('aria-pressed', String(j === i)));
  drawPolicy();
}

// ---------------------------------------------------------------- reading and editing

function setEditing(on) {
  for (const id of ['answer', 'policy', 'notes']) $(id).hidden = on;
  for (const id of ['answer-input', 'policy-input', 'cancel']) $(id).hidden = !on;
  $('edit').textContent = on ? 'Check answer' : 'Edit text';
  $('edit').classList.toggle('primary', on);
  if (on) {
    $('answer-input').value = texts.answer;
    $('policy-input').value = texts.policy;
    say('What should I check?', 'Put the AI’s answer on the first sheet and the policy on the second.');
  }
}

function drawExamples() {
  const options = [...CASES, { id: OWN, label: 'Your own' }];
  $('examples').replaceChildren(...options.map(({ id, label }) => {
    const button = el('button', '', label);
    button.type = 'button';
    button.setAttribute('aria-pressed', String(id === shown));
    button.addEventListener('click', () => { open(id); $('examples').querySelector('[aria-pressed="true"]').focus(); });
    return button;
  }));
}

function open(id) {
  shown = id;
  drawExamples();
  texts = id === OWN ? loadOwn() : { policy: POLICY, answer: CASES.find((c) => c.id === id).answer };
  if (id === OWN && !(texts.policy.trim() && texts.answer.trim())) setEditing(true);
  else run();
}

function run() {
  try {
    result = check(texts.policy, texts.answer);
  } catch (error) {
    setEditing(true);
    say('Nothing to check yet.', error.message);
    $(texts.policy.trim() ? 'answer-input' : 'policy-input').focus();
    return;
  }
  selected = Math.max(0, result.claims.findIndex((c) => c.verdict !== 'supported'));
  setEditing(false);
  drawAnswer();
  drawNotes();
  drawPolicy();
  say(result.headline.title, result.headline.detail);
}

function submit() {
  const next = { policy: $('policy-input').value, answer: $('answer-input').value };
  const changed = next.policy !== texts.policy || next.answer !== texts.answer;
  texts = next;
  if (changed) shown = OWN; // an edited example is now your own text
  if (shown === OWN) saveOwn();
  drawExamples();
  run();
}

$('edit').addEventListener('click', () => {
  if ($('answer-input').hidden) { setEditing(true); $('answer-input').focus(); }
  else submit();
});
$('cancel').addEventListener('click', () => {
  const canReturn = texts.policy.trim() && texts.answer.trim();
  open(canReturn ? shown : 'in-between');
  $('edit').focus();
});
for (const id of ['answer-input', 'policy-input']) {
  $(id).addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); submit(); }
    if (e.key === 'Escape') $('cancel').click();
  });
}

open(shown);
