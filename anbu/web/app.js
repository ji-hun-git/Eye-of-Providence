'use strict';

const T = {
  ko: {
    other: 'English', loading: '확인하는 중이에요', empty: '소중한 사람이 있는 곳을 추가해 주세요',
    act: n => `지금 연락해 볼 곳이 ${n}곳 있어요`, watch: n => `조심해야 할 곳이 ${n}곳 있어요`,
    unknown: n => `다 확인하지 못한 곳이 ${n}곳 있어요`, clear: '모두 확인했고, 알려진 위험이 없어요',
    checked: t => `${t} 확인. 5분마다 다시 확인해요.`, demo: '예시 화면입니다. 여기 나오는 사람과 위험은 모두 지어낸 것입니다.',
    offline: '섭리의 눈 프로그램과 연결이 끊겼어요. 아래 내용은 지금 상황이 아닐 수 있어요.',
    cut: '연결 끊김', todo: '지금 할 일', issuer: '발표 기관 안내', general: '일반 행동요령', guide: '행동요령 더 보기', source: '출처',
    failed: s => `${s}: 확인하지 못했어요. 위험이 없다는 뜻이 아니에요.`,
    waiting: s => `${s}: 아직 받는 중이에요. 잠시 뒤 다시 확인해요.`,
    unsupported: '이 나라의 공식 경보는 아직 읽지 못해요. 현지 기관 안내를 직접 확인해 주세요.',
    ask: '안부 묻기', copied: '메시지를 복사했어요', sources: (a, b) => `정보원 ${b}곳 중 ${a}곳 확인`,
    st: { ok: '확인함', stale: '이전 자료', failed: '확인 못 함', unsupported: '지원 안 함', loading: '받는 중' },
    remove: '이 장소 지우기', sure: '한 번 더 누르면 지워요',
    add: '장소 추가', who: '누구', where: '어디 (시·군·구, 읍·면·동, 해외 도시)', find: '찾기', whoEx: '엄마', whereEx: '강릉',
    pick: '맞는 곳을 골라 주세요', none: '찾지 못했어요. 해외 도시는 영어 이름으로도 찾아보세요.', fail: '장소 검색에 연결하지 못했어요.',
    foot: '섭리의 눈은 재난문자나 공식 경보를 대신하지 않습니다. 위급하면 119(한국)나 현지 긴급번호로 연락하세요.',
    min: n => n < 1 ? '방금' : n < 60 ? `${n}분 전` : n < 1440 ? `${Math.floor(n / 60)}시간 전` : `${Math.floor(n / 1440)}일 전`,
  },
  en: {
    other: '한국어', loading: 'Checking', empty: 'Add a place where someone you care about is',
    act: n => n === 1 ? 'One place needs a call now' : `${n} places need a call now`,
    watch: n => n === 1 ? 'One place to keep an eye on' : `${n} places to keep an eye on`,
    unknown: n => n === 1 ? 'One place could not be fully checked' : `${n} places could not be fully checked`,
    clear: 'Everything was checked. No known danger.',
    checked: t => `Checked ${t}. Checks again every 5 minutes.`, demo: 'This is a demo. The people and dangers here are made up.',
    offline: 'The connection to Eye of Providence is lost. What you see below may be out of date.',
    cut: 'Connection lost', todo: 'What to do now', issuer: 'From the issuing office', general: 'General advice', guide: 'More safety advice', source: 'Source',
    failed: s => `${s}: could not check. This does not mean there is no danger.`,
    waiting: s => `${s}: still loading. Checking again in a moment.`,
    unsupported: 'Eye of Providence cannot read official warnings for this country yet. Please check with the local authority.',
    ask: 'Check in', copied: 'Message copied', sources: (a, b) => `${a} of ${b} sources answered`,
    st: { ok: 'Checked', stale: 'Older answer', failed: 'Could not check', unsupported: 'Not supported', loading: 'Loading' },
    remove: 'Remove this place', sure: 'Press again to remove',
    add: 'Add a place', who: 'Who', where: 'Where (city or district)', find: 'Find', whoEx: 'Mum', whereEx: 'Buffalo',
    pick: 'Choose the right one', none: 'Nothing found. Try another name.', fail: 'Could not reach the place search.',
    foot: 'Eye of Providence does not replace official emergency alerts. In an emergency, call your local emergency number.',
    min: n => n < 1 ? 'just now' : n < 60 ? `${n} min ago` : n < 1440 ? `${Math.floor(n / 60)} h ago` : `${Math.floor(n / 1440)} d ago`,
  },
};
const MARK = { act: '!', watch: '!', clear: '', unknown: '' };
const $ = id => document.getElementById(id);
let lang = localStorage.getItem('anbu.lang') || (navigator.language.startsWith('ko') ? 'ko' : 'en');
let last = null;
let asked = 0;
let lost = false;
let again = 0;

/** Text always goes in as text: warnings come from outside. */
function el(tag, cls, ...kids) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  e.append(...kids.filter(k => k !== null && k !== undefined && k !== ''));
  return e;
}
function link(url, text) {
  if (!/^https:\/\//.test(url || '')) return el('span', '', text);
  const a = el('a', '', text);
  a.href = url; a.target = '_blank'; a.rel = 'noopener noreferrer';
  return a;
}
function ago(iso) {
  const t = Date.parse(iso);
  return Number.isNaN(t) ? iso || '' : T[lang].min(Math.max(0, Math.round((Date.now() - t) / 60000)));
}
function button(text, cls, act) {
  const b = el('button', cls, text);
  b.type = 'button';
  b.addEventListener('click', () => act(b));
  return b;
}
async function copy(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { return false; }
}

function hazard(h, guide) {
  const t = T[lang];
  const box = el('li', `hazard l${h.level}`, el('b', '', h.title), el('p', '', h.detail),
    el('p', 'soft', `${t.source}: `, link(h.url, h.source), h.issued ? ` · ${ago(h.issued)}` : ''));
  if (h.level > 0) {
    box.append(h.instruction
      ? el('div', 'do', el('small', '', t.issuer), el('p', 'own', h.instruction))
      : el('div', 'do', el('small', '', `${t.todo} (${t.general})`), h.advice, el('small', '', link(guide, t.guide))));
  }
  return box;
}

function place(p, demo) {
  const t = T[lang];
  const answered = p.sources.filter(s => s.status === 'ok' || s.status === 'stale').length;
  const mark = el('span', 'mark', MARK[p.state]);
  mark.setAttribute('aria-hidden', 'true');
  const li = el('li', `place ${p.state}`,
    el('div', 'head', mark,
      el('div', '', el('div', 'who', p.who), el('div', 'soft', [p.where, p.name].filter(Boolean).join(' '))),
      el('div', 'state', p.label)));
  if (p.hazards.length) li.append(el('ul', 'hazards', ...p.hazards.map(h => hazard(h, p.guide))));
  for (const s of p.sources) {
    if (s.status === 'failed') li.append(el('p', 'gap', t.failed(s.name)));
    if (s.status === 'loading') li.append(el('p', 'gap', t.waiting(s.name)));
    if (s.status === 'unsupported') li.append(el('p', 'gap', t.unsupported));
  }
  const loud = p.state === 'act' || p.state === 'watch';
  const row = el('div', 'row', button(t.ask, loud ? '' : 'quiet', async b => {
    if (navigator.share && matchMedia('(pointer: coarse)').matches) {
      try { await navigator.share({ text: p.share }); } catch { /* closed */ }
      return;
    }
    if (await copy(p.share)) { b.textContent = t.copied; setTimeout(() => { b.textContent = t.ask; }, 2500); }
    else prompt(t.ask, p.share);
  }), el('span', 'soft', `“${p.share}”`));
  li.append(row);
  const more = el('details', '', el('summary', '', t.sources(answered, p.sources.length)),
    el('ul', '', ...p.sources.map(s => el('li', '', el('span', '', s.name),
      el('span', 'soft', t.st[s.status] + (s.checked ? ` · ${ago(s.checked)}` : ''))))));
  more.dataset.id = p.id;
  if (!demo) {
    more.append(button(t.remove, 'quiet remove', async b => {
      if (b.dataset.sure) {
        await fetch(`/api/places/${encodeURIComponent(p.id)}`, { method: 'DELETE', headers: { 'X-Anbu': '1' } });
        return load();
      }
      b.dataset.sure = '1'; b.textContent = t.sure;
      setTimeout(() => { delete b.dataset.sure; b.textContent = t.remove; }, 4000);
    }));
  }
  li.append(more);
  return li;
}

function words() {
  const t = T[lang];
  document.documentElement.lang = lang;
  document.title = $('brand').textContent = lang === 'ko' ? '섭리의 눈' : 'Eye of Providence';
  $('lang').textContent = t.other; $('add-title').textContent = t.add;
  $('who-label').textContent = t.who; $('where-label').textContent = t.where; $('find').textContent = t.find;
  $('who').placeholder = t.whoEx; $('where').placeholder = t.whereEx; $('foot').textContent = t.foot;
  $('demo').textContent = t.demo; $('offline').textContent = t.offline;
}

function draw() {
  const t = T[lang];
  if (!last) return;
  const order = ['act', 'watch', 'unknown', 'clear'];
  // With no connection an old all-clear is not an all-clear.
  const list = last.places.map(p => (lost && p.state === 'clear' ? { ...p, state: 'unknown', label: t.cut } : p)).sort((a, b) => order.indexOf(a.state) - order.indexOf(b.state));
  const open = new Set([...document.querySelectorAll('details[open]')].map(d => d.dataset.id));
  $('places').replaceChildren(...list.map(p => place(p, last.demo)));
  for (const d of document.querySelectorAll('details')) d.open = open.has(d.dataset.id);
  const top = list[0]?.state;
  const n = list.filter(p => p.state === top).length;
  $('summary').textContent = !list.length ? t.empty : top === 'clear' ? t.clear : t[top](n);
  $('checked').textContent = list.length ? t.checked(ago(last.now)) : '';
  $('demo').hidden = !last.demo; $('add').hidden = last.demo;
}

async function load() {
  const mine = ++asked;
  if (!last) $('summary').textContent = T[lang].loading;
  try {
    const r = await fetch(`/api/status?lang=${lang}`);
    if (!r.ok) throw new Error(r.status);
    const data = await r.json();
    if (mine !== asked) return;
    last = data;
    lost = false;
    clearTimeout(again);
    if (data.places.some(p => p.sources.some(s => s.status === 'loading'))) again = setTimeout(load, 8000);
  } catch {
    if (mine !== asked) return;
    lost = true;
  }
  $('offline').hidden = !lost;
  draw();
}

$('lang').addEventListener('click', () => {
  lang = lang === 'ko' ? 'en' : 'ko';
  localStorage.setItem('anbu.lang', lang);
  words(); $('found').replaceChildren(); $('found-note').textContent = ''; load();
});
$('add').addEventListener('submit', async e => {
  e.preventDefault();
  const t = T[lang], q = $('where').value.trim();
  if (!q) return;
  $('find').disabled = true; $('found').replaceChildren(); $('found-note').textContent = '';
  try {
    const r = await fetch(`/api/search?lang=${lang}&q=${encodeURIComponent(q)}`);
    if (!r.ok) throw new Error(r.status);
    const { results } = await r.json();
    $('found-note').textContent = results.length ? t.pick : t.none;
    $('found').replaceChildren(...results.map(p => el('li', '', button('', '', async () => {
      const saved = await fetch('/api/places', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Anbu': '1' },
        body: JSON.stringify({ who: $('who').value, place: p }),
      });
      if (!saved.ok) { $('found-note').textContent = t.fail; return; }
      e.target.reset(); $('found').replaceChildren(); $('found-note').textContent = '';
      load();
    }))));
    [...$('found').querySelectorAll('button')].forEach((b, i) => b.append(results[i].name, el('small', '', results[i].where)));
  } catch { $('found-note').textContent = t.fail; }
  $('find').disabled = false;
});

words();
load();
setInterval(load, 5 * 60 * 1000);
setInterval(() => { if (last) $('checked').textContent = last.places.length ? T[lang].checked(ago(last.now)) : ''; }, 30000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) load(); });
