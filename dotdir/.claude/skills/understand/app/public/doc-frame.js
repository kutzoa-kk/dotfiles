'use strict';
// 設計書を開くときの外枠の動き（自分用に追加。UPSTREAM.md を参照。依存：marked / DOMPurify / mermaid）。
// 合言葉を持つのはこのページだけ。設計書は sandbox の iframe に入れ、選んだ文だけを postMessage で受け取る。
// 質問の送信は、利用者がボタンを押したときだけ行う。

const $ = (s) => document.querySelector(s);
const TOKEN = new URLSearchParams(location.search).get('t') || '';
const HEADERS = { 'Content-Type': 'application/json', 'X-Understand-Token': TOKEN };
const ANCHOR_MAX = 2000;
const ANSWER_MAX = 500;
const KIND = { question: '質問', detail: '詳しく', term: '用語', diagram: '図で' };
// 書き方の決まりへ戻す記録に入れる種類（サーバーの CONFUSION_TYPES と同じ）
const CONFUSION_KINDS = ['question', 'detail', 'term'];
const IMPACT = /本筋への影響[：:]\s*(.+)/;

const frame = $('#doc');
const threads = []; // { kind, anchor, question, sessionId, busy, messages: [{ role, text }] }
let anchor = '';
let mmSeq = 0;

mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'neutral' });
const md = (text) => DOMPurify.sanitize(marked.parse(text || ''));
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
};

async function post(url, body) {
  try {
    const r = await fetch(url, { method: 'POST', headers: HEADERS, body: JSON.stringify(body) });
    return await r.json();
  } catch (_) {
    return { ok: false, error: 'ローカルサーバーに接続できませんでした。/understand から開き直してください。' };
  }
}

async function init() {
  let data = null;
  try { data = await fetch('/api/init', { headers: HEADERS }).then((r) => r.json()); } catch (_) { /* 下で伝える */ }
  if (!data || !data.doc) {
    $('#title').textContent = '設計書を開けませんでした';
    $('#hint').textContent = (data && data.error) || '/understand から開き直してください。';
    return;
  }
  $('#title').textContent = data.doc.name;
  document.title = `${data.doc.name} に質問する`;
  if (!data.doc.hasMd) $('#hint').textContent += '（エージェント用の Markdown が見つからないので、HTML をもとに答えます）';
  frame.src = data.doc.src;
}

// 設計書から届くのは「選んだ文」だけ。送り元が自分の iframe か、形が合っているかを確かめる
window.addEventListener('message', (e) => {
  if (e.source !== frame.contentWindow) return;
  const d = e.data;
  if (!d || d.type !== 'understand-select' || typeof d.text !== 'string') return;
  const text = d.text.trim().slice(0, ANCHOR_MAX);
  if (!text) return;
  anchor = text;
  $('#anchor').textContent = text;
  $('#composer').hidden = false;
  $('#question').focus();
});

document.querySelectorAll('#composer [data-action]').forEach((b) => {
  b.addEventListener('click', () => ask(b.dataset.action));
});

async function ask(kind) {
  if (!anchor) return;
  const question = kind === 'question' ? $('#question').value.trim() : '';
  const th = { kind, anchor, question, sessionId: null, busy: true, messages: [] };
  if (question) th.messages.push({ role: 'user', text: question });
  threads.unshift(th);
  $('#question').value = '';
  $('#composer').hidden = true;
  anchor = '';
  render();
  const res = await post('/api/ask', { action: kind, anchor: th.anchor, question });
  receive(th, res);
}

async function followUp(th, text) {
  th.messages.push({ role: 'user', text });
  th.busy = true;
  render();
  const res = await post('/api/ask', { followUp: text, sessionId: th.sessionId, continueSession: true });
  receive(th, res);
}

function receive(th, res) {
  th.busy = false;
  if (res && res.ok) {
    th.sessionId = res.sessionId || th.sessionId;
    th.messages.push({ role: 'assistant', text: res.text || '' });
  } else {
    th.messages.push({ role: 'error', text: (res && res.error) || '答えを受け取れませんでした。' });
  }
  render();
}

function render() {
  $('#threads').replaceChildren(...threads.map(renderThread));
}

function renderThread(th) {
  const li = el('li', 'thread');
  li.append(el('span', `thread-kind ${th.kind}`, KIND[th.kind] || '質問'));
  li.append(el('blockquote', null, th.anchor));
  th.messages.forEach((m) => li.append(renderMessage(m)));
  if (th.busy) li.append(el('div', 'msg pending', '考えています…'));
  if (th.sessionId && !th.busy) li.append(followBox(th));
  return li;
}

function renderMessage(m) {
  if (m.role !== 'assistant') return el('div', `msg ${m.role}`, m.text);
  const wrap = el('div', 'msg assistant');
  const div = el('div', 'md');
  // 「本筋への影響」は下で目立たせて出すので、本文からは外す
  div.innerHTML = md((m.text || '').replace(new RegExp(`^.*${IMPACT.source}.*$`, 'm'), ''));
  div.querySelectorAll('pre > code.language-mermaid').forEach((code) => {
    const box = el('div', 'diagram-box');
    code.parentElement.replaceWith(box);
    renderMermaid(box, code.textContent);
  });
  wrap.append(div);
  const hit = (m.text || '').match(IMPACT);
  if (hit) wrap.append(el('div', 'impact-line', `本筋への影響：${hit[1]}`));
  return wrap;
}

async function renderMermaid(box, code) {
  const id = `mm${++mmSeq}`;
  try {
    const { svg } = await mermaid.render(id, code);
    box.innerHTML = svg;
  } catch (_) {
    const tmp = document.getElementById(`d${id}`);
    if (tmp) tmp.remove();
    box.replaceChildren(el('p', null, '図を描けませんでした。元の記述：'), el('pre', null, code));
  }
}

function followBox(th) {
  const box = el('div', 'follow');
  const ta = el('textarea');
  ta.rows = 2;
  ta.placeholder = '続けて聞く';
  const b = el('button', null, '送る');
  b.type = 'button';
  b.addEventListener('click', () => {
    const text = ta.value.trim();
    if (text) followUp(th, text);
  });
  box.append(ta, b);
  return box;
}

// ---------- 理解を終える ----------
$('#finish').addEventListener('click', () => {
  const impacts = [...new Set(threads.flatMap((th) => th.messages)
    .filter((m) => m.role === 'assistant')
    .map((m) => ((m.text.match(IMPACT) || [])[1] || '').trim())
    .filter(Boolean))];
  $('#return-text').value = impacts.map((t, i) => `${i + 1}. ${t}`).join('\n');
  $('#finish-box').hidden = false;
  $('#return-text').focus();
});

$('#send').addEventListener('click', async () => {
  $('#send').disabled = true;
  const res = await post('/api/return', { text: $('#return-text').value, confusions: collectConfusions() });
  $('#done').hidden = false;
  if (res && res.ok) {
    $('#finish-box').hidden = true;
    $('#finish').disabled = true;
  } else {
    $('#send').disabled = false;
    $('#done').textContent = (res && res.error) || '送れませんでした。';
  }
});

// 分からなかった文の記録。設計書の本文は本筋なので fromSticky は false
function collectConfusions() {
  return threads
    .filter((th) => CONFUSION_KINDS.includes(th.kind))
    .map((th) => {
      const answers = th.messages.filter((m) => m.role === 'assistant');
      const last = answers.length ? answers[answers.length - 1].text : '';
      return { type: th.kind, anchor: th.anchor, question: th.question, answer: last.slice(0, ANSWER_MAX), code: false, fromSticky: false };
    });
}

init();
