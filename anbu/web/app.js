import { ground, lie } from './flood.js';
import { Globe, HOUR, km } from './map.js';

const T = {
  ko: {
    other: 'English', loading: '확인하는 중이에요', empty: '소중한 사람이 있는 곳을 추가해 주세요',
    act: n => `지금 연락해 볼 곳이 ${n}곳 있어요`, watch: n => `조심해야 할 곳이 ${n}곳 있어요`,
    unknown: n => `다 확인하지 못한 곳이 ${n}곳 있어요`, clear: '모두 확인했고, 알려진 위험이 없어요',
    checked: t => `${t} 확인. 5분마다 다시 확인해요.`, demo: '예시 화면이에요. 사람과 그 사람들의 위험은 지어낸 것이고, 지도 위의 자료는 실제예요.',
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
    map: '지구본', noMap: '이 브라우저에서는 지구본을 그리지 못해요. 목록은 그대로 쓸 수 있어요.', tiles: '지도 그림 일부를 받지 못했어요.',
    satellite: '위성 사진', relief: '지형 높이', layers: '지도에 표시할 것', sheet: '목록 접기·펴기', shut: '닫기',
    home: '지구 전체 보기', tilt: '기울여 보기', north: '북쪽을 위로', nearer: '확대', farther: '축소',
    names: { quakes: '지진', events: '태풍·홍수·화산', fires: '화재', warnings: '기상 경보', coverage: '경보를 볼 수 없는 곳', rain: '비·눈' },
    notes: { quakes: '지난 24시간, 규모 2.5 이상 (한국은 2.0 이상)', events: 'GDACS가 추적하는 재난', fires: '위성이 24시간 안에 감지한 열. 공장일 수도 있어요.',
      warnings: '한국, 미국, 일본, 유럽 등 39개국의 공식 경보', coverage: '빗금 친 곳은 공식 경보를 읽지 못해요. 비어 보여도 안전하다는 뜻이 아니에요.', rain: '위성 관측' },
    count: n => `${n.toLocaleString()}곳`, off: '꺼짐', getting: '받는 중', drawing: '지도에 그리는 중', missed: s => `${s}: 확인 못 함. 비어 보여도 안전하다는 뜻이 아니에요.`, older: '이전 자료',
    play: '지난 24시간 재생', pause: '멈추기', hours: '시각', live: '지금', only: '지진·화재만 표시',
    mag: '규모', depth: '깊이', at: '시각', heat: '감지', times: n => `${n.toLocaleString()}번`, seen: n => `감지 ${n.toLocaleString()}번`, power: '열 출력', until: '까지', from: '부터', part: '일부 지역에만 해당할 수 있어요.',
    tap: '지구 어디든 누르면 그곳이 지금 안전한지 확인해요.', people: '사람', found: '지금 알려진 위험', missing: '확인하지 못한 것', facts: '이 자리의 지형',
    height: '해발 높이', aboveLow: '1km 안의 가장 낮은 곳보다', steep: '경사', noGround: '지형 자료를 받지 못했어요.', degrees: n => `${n.toFixed(0)}°`, higher: n => (n < 1 ? '거의 같은 높이' : `${Math.round(n).toLocaleString()}m 높음`),
    lab: '폭우가 온다면', hourly: 'mm/시간', total: n => `세 시간 동안 내리면 ${n}mm${n >= 90 ? ', 호우경보 기준을 넘는 비' : n >= 60 ? ', 호우주의보 기준을 넘는 비' : ''}`, pour: '이 지형에 비 내리기', halt: '멈추고 지우기', reading: '지형을 받는 중이에요', below0: '바다이거나 해수면보다 낮은 땅이라 계산할 수 없어요.',
    limits: '예보가 아니라 실제 지형으로 하는 계산이에요. 물이 땅에 스며들거나 하수도로 빠지지 않는다고 보고, 지도 밖에서 흘러오는 강물은 넣지 않아요. 지형 자료 한 칸이 약 30m라 작은 물길과 둑은 나타나지 않고, 높이 오차 때문에 실제로 없는 웅덩이가 보일 수 있어요.',
    tClock: '비가 온 지', tFell: '내린 비', tHere: '이 자리 물 깊이', tDeep: '가장 깊은 곳', tArea: '30cm 넘게 잠긴 땅', outcome: (d, when) => (d < .05 ? '계산에서는 이 자리에 물이 거의 고이지 않았어요.' : `계산에서는 비가 온 지 ${when} 만에 이 자리 물이 가장 깊었어요. 깊이 ${d < 1 ? `${Math.round(d * 100)}cm` : `${d.toFixed(1)}m`}.`), span: s => `${Math.floor(s / 3600)}시간 ${Math.round(s % 3600 / 60)}분`, checking: '이곳을 확인하는 중이에요', sea: '바다예요. 해상 경보는 읽지 않아요.', here: '이 자리 확인하기',
    town: (n, d) => `가장 가까운 ${n} 기준 (${d}km)`, border: s => `국경 가까이예요. ${s}의 경보는 확인하지 않았어요.`, keep: '내 장소로 추가', lookFail: '이곳을 확인하지 못했어요. 위험이 없다는 뜻이 아니에요.', nothing: '확인한 정보원에는 이곳의 위험이 없어요.',
    metresOnly: m => `${Math.round(m).toLocaleString()}m`, near: '내 장소까지 거리', more: '원문 보기', metres: m => `높이 ${Math.round(m).toLocaleString()}m`, below: m => `수심 ${Math.round(m).toLocaleString()}m`,
    foot: '섭리의 눈은 재난문자나 공식 경보를 대신하지 않습니다. 위급하면 119(한국)나 현지 긴급번호로 연락하세요.',
    min: n => n < 1 ? '방금' : n < 60 ? `${n}분 전` : n < 1440 ? `${Math.floor(n / 60)}시간 전` : `${Math.floor(n / 1440)}일 전`,
  },
  en: {
    other: '한국어', loading: 'Checking', empty: 'Add a place where someone you care about is',
    act: n => n === 1 ? 'One place needs a call now' : `${n} places need a call now`,
    watch: n => n === 1 ? 'One place to keep an eye on' : `${n} places to keep an eye on`,
    unknown: n => n === 1 ? 'One place could not be fully checked' : `${n} places could not be fully checked`,
    clear: 'Everything was checked. No known danger.',
    checked: t => `Checked ${t}. Checks again every 5 minutes.`, demo: 'This is a demo. The people and their dangers are made up; what the globe shows is real.',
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
    map: 'Globe', noMap: 'This browser cannot draw the globe. The list still works.', tiles: 'Some of the map pictures could not be loaded.',
    satellite: 'Satellite', relief: 'Elevation', layers: 'Shown on the map', sheet: 'Fold or open the list', shut: 'Close',
    home: 'Whole Earth', tilt: 'Tilt', north: 'North up', nearer: 'Zoom in', farther: 'Zoom out',
    names: { quakes: 'Earthquakes', events: 'Cyclones, floods, volcanoes', fires: 'Fires', warnings: 'Weather warnings', coverage: 'Blind spots', rain: 'Rain and snow' },
    notes: { quakes: 'Last 24 hours, magnitude 2.5+ (Korea 2.0+)', events: 'Disasters tracked by GDACS', fires: 'Heat seen by satellite in the last 24 hours. It may be a factory.',
      warnings: 'Official warnings from Korea, the US, Japan and 39 countries in and around Europe', coverage: 'Hatched places have no official warnings we can read. Empty does not mean safe there.', rain: 'Seen by satellite' },
    count: n => n.toLocaleString(), off: 'Off', getting: 'Loading', drawing: 'Drawing on the map', missed: s => `${s}: could not check. Empty does not mean safe.`, older: 'Older answer',
    play: 'Play the last 24 hours', pause: 'Pause', hours: 'Time', live: 'Now', only: 'Earthquakes and fires only',
    mag: 'Magnitude', depth: 'Depth', at: 'Time', heat: 'Detected', times: n => n === 1 ? 'once' : `${n.toLocaleString()} times`, seen: n => `${n.toLocaleString()} detections`, power: 'Heat output', until: 'until', from: 'from', part: 'It may cover only part of this area.',
    tap: 'Click anywhere on Earth to check whether it is safe there now.', people: 'People', found: 'Known dangers now', missing: 'What could not be checked', facts: 'The ground here',
    height: 'Height above sea', aboveLow: 'Above the lowest ground within 1 km', steep: 'Slope', noGround: 'Could not load the ground.', degrees: n => `${n.toFixed(0)}°`, higher: n => (n < 1 ? 'about level' : `${Math.round(n).toLocaleString()} m higher`),
    lab: 'If heavy rain came', hourly: 'mm per hour', total: n => `${n} mm over three hours${n >= 90 ? ', past the level of a Korean heavy rain warning' : n >= 60 ? ', past the level of a Korean heavy rain advisory' : ''}`, pour: 'Rain on this ground', halt: 'Stop and clear', reading: 'Loading the ground', below0: 'This is sea, or land below sea level, which cannot be calculated.',
    limits: 'This is a calculation on the real ground, not a forecast. It assumes no water soaks in or enters a drain, and leaves out rivers coming from beyond the map. Each cell is about 30 m, so small channels and banks do not appear, and errors in the heights can show ponds that are not there.',
    tClock: 'Since the rain began', tFell: 'Rain so far', tHere: 'Water at this spot', tDeep: 'Deepest', tArea: 'Land under 30 cm or more', outcome: (d, when) => (d < .05 ? 'In this calculation hardly any water stood at this spot.' : `In this calculation the water here was deepest ${when} after the rain began: ${d < 1 ? `${Math.round(d * 100)} cm` : `${d.toFixed(1)} m`}.`), span: s => `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min`, checking: 'Checking this spot', sea: 'This is open sea. Marine warnings are not read.', here: 'Check this spot',
    town: (n, d) => `Based on ${n}, the nearest town (${d} km)`, border: s => `Close to a border. Warnings from ${s} were not checked.`, keep: 'Add to my places', lookFail: 'Could not check this spot. This does not mean there is no danger.', nothing: 'The sources that answered show no danger here.',
    metresOnly: m => `${Math.round(m).toLocaleString()} m`, near: 'Distance to your places', more: 'Open the source', metres: m => `${Math.round(m).toLocaleString()} m high`, below: m => `${Math.round(m).toLocaleString()} m deep`,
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
let open = null;       // the place that is open in the list
let looking = 0;       // counts checks of a spot, so a late answer cannot replace a newer one
let picked = null;     // what was picked on the map
let base = 'satellite';
let globe = null;
let broken = false;    // some map pictures did not arrive
let upTo = null;       // the moment the map shows; null is now
let playing = 0;
const world = {};
const shown = { quakes: true, events: true, fires: true, warnings: true, coverage: true, rain: false };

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

function mark(state) {
  const m = el('span', 'mark', MARK[state]);
  m.setAttribute('aria-hidden', 'true');
  return m;
}
const part = (title, ...kids) => el('section', 'part', title ? el('h3', '', title) : '', ...kids);

function hazard(h, guide) {
  const t = T[lang];
  const box = el('li', 'hazard', el('h4', h.level === 2 ? 'act' : h.level === 1 ? 'watch' : '', h.level ? mark(h.level === 2 ? 'act' : 'watch') : '', h.title), el('p', '', h.detail),
    el('p', 'soft', `${t.source}: `, link(h.url, h.source), h.issued ? ` · ${ago(h.issued)}` : ''));
  if (h.level > 0) {
    box.append(h.instruction
      ? el('div', 'do', el('small', '', t.issuer), el('p', 'own', h.instruction))
      : el('div', 'do', el('small', '', `${t.todo} (${t.general})`), h.advice, el('small', '', link(guide, t.guide))));
  }
  return box;
}

/** What was found, and what could not be: the two always go together. */
function findings(p) {
  const t = T[lang], say = { failed: s => t.failed(s.name), loading: s => t.waiting(s.name), unsupported: () => (p.sea ? t.sea : t.unsupported) };
  const gaps = p.sources.filter(s => say[s.status]).map(s => el('p', 'gap', say[s.status](s)));
  if (p.near?.length) gaps.push(el('p', 'gap', t.border(p.near.map(c => land(c.code, c.country)).join(', '))));
  return [part(t.found, p.hazards.length ? el('ul', '', ...p.hazards.map(h => hazard(h, p.guide))) : el('p', '', t.nothing)), gaps.length ? part(t.missing, ...gaps) : ''];
}

function sourceList(p) {
  const t = T[lang], open = document.querySelector('.sources')?.open;
  const box = el('details', 'sources', el('summary', '', t.sources(p.sources.filter(s => s.status === 'ok' || s.status === 'stale').length, p.sources.length)),
    el('dl', 'rows', ...p.sources.flatMap(s => [el('dt', '', s.name), el('dd', '', t.st[s.status] + (s.checked ? ` · ${ago(s.checked)}` : ''))])));
  box.open = Boolean(open);
  return box;
}

/** One line in the list. Everything else about a person opens on the right. */
function place(p) {
  const loudest = p.hazards.find(h => h.level > 0);
  const head = button('', 'head', () => select(open === p.id ? null : p.id));
  head.append(mark(p.state), el('span', '', el('span', 'who', p.who),
    el('span', 'why', loudest ? el('b', '', loudest.title) : [p.where, p.name].filter(Boolean).join(' '))), el('span', 'state', p.label));
  head.setAttribute('aria-expanded', open === p.id);
  return el('li', `place ${p.state}${open === p.id ? ' open' : ''}`, head);
}

/* ── The panel on the right ────────────────────────────── */

function show(title, under, state, ...parts) {
  const close = button('×', 'plain shut', () => select(null)), box = $('card'), top = box.scrollTop;
  close.setAttribute('aria-label', T[lang].shut);
  box.replaceChildren(el('header', '', el('h2', '', title), close, under ? el('p', 'soft', under) : '',
    state ? el('div', `verdict ${state.state}`, mark(state.state), el('b', '', state.label)) : ''), ...parts.filter(Boolean));
  box.scrollTop = top;
  if (!box.hidden) return;
  box.hidden = false;
  document.body.classList.add('inspecting');
  globe?.frame();
}

function shut() {
  picked = null;
  looking++;
  globe?.spot(null);
  globe?.links([0, 0], []);
  halt();
  if ($('card').hidden) return;
  $('card').hidden = true;
  document.body.classList.remove('inspecting');
  globe?.frame();
}

function person(p) {
  const t = T[lang], loud = p.state === 'act' || p.state === 'watch';
  const ask = el('div', 'row', button(t.ask, loud ? '' : 'second', async b => {
    if (navigator.share && matchMedia('(pointer: coarse)').matches) {
      try { await navigator.share({ text: p.share }); } catch { /* closed */ }
      return;
    }
    if (await copy(p.share)) { b.textContent = t.copied; setTimeout(() => { b.textContent = t.ask; }, 2500); }
    else prompt(t.ask, p.share);
  }), el('p', 'soft', `“${p.share}”`));
  const remove = last.demo ? '' : button(t.remove, 'plain remove', async b => {
    if (b.dataset.sure) {
      await fetch(`/api/places/${encodeURIComponent(p.id)}`, { method: 'DELETE', headers: { 'X-Anbu': '1' } });
      select(null);
      return load();
    }
    b.dataset.sure = '1'; b.textContent = t.sure;
    setTimeout(() => { delete b.dataset.sure; b.textContent = t.remove; }, 4000);
  });
  show(p.who, [p.where, p.name].filter(Boolean).join(' '), p, part('', ask), ...findings(p), ...groundParts(at(p)), part('', sourceList(p), remove));
}

/* ── The ground, and rain on it ────────────────────────── */

const grounds = new Map();   // kept, so a redraw does not reset the dial or the experiment
let storm = null;            // {worker, key, last}
let rate = 50;               // mm per hour

function groundParts(where) {
  if (!globe) return [];
  const key = `${lang}:${where.map(v => v.toFixed(3))}`;
  if (!grounds.has(key)) grounds.set(key, makeGround(where, key));
  return grounds.get(key);
}

function makeGround(where, key) {
  const t = T[lang], facts = part(t.facts, el('p', 'soft', t.reading));
  const lab = part(t.lab), out = el('output'), total = el('p', 'soft'), result = el('p');
  const dial = el('input'), go = button(t.pour, 'wide', () => (storm?.key === key ? halt() : pour(where, key)));
  Object.assign(dial, { type: 'range', min: 10, max: 150, step: 5, value: rate });
  dial.setAttribute('aria-label', t.lab);
  const turn = () => { rate = +dial.value; out.replaceChildren(`${rate}`, el('small', '', t.hourly)); total.textContent = t.total(rate * 3); };
  dial.addEventListener('input', () => { if (storm?.key === key) halt(); turn(); });
  turn();
  lab.append(el('div', 'dial', out, dial), total, go, result, el('p', 'soft limits', t.limits));
  lab.go = go; lab.result = result;
  ground(...where).then(g => {
    const l = lie(g.z, g.n, g.dx, g.x, g.y);
    lab.ground = g;
    facts.replaceChildren(el('h3', '', t.facts), el('dl', 'rows', el('dt', '', t.height), el('dd', '', t.metresOnly(l.height)),
      el('dt', '', t.aboveLow), el('dd', '', t.higher(l.above)), el('dt', '', t.steep), el('dd', '', t.degrees(l.slope))));
    if (l.height <= 0) { go.disabled = true; result.textContent = t.below0; }
  }).catch(() => { facts.replaceChildren(el('h3', '', t.facts), el('p', 'gap', t.noGround)); go.disabled = true; });
  return [facts, lab];
}

function halt() {
  if (!storm) return;
  storm.worker.terminate();
  const [, lab] = grounds.get(storm.key) || [];
  if (lab) { lab.go.textContent = T[lang].pour; lab.go.className = 'wide'; }
  storm = null;
  $('telemetry').hidden = true;
  document.body.classList.remove('raining');
  globe?.dry();
}

function pour(where, key) {
  halt();
  const [, lab] = grounds.get(key), g = lab.ground;
  if (!g) return;
  const t = T[lang];
  lab.go.textContent = t.halt; lab.go.className = 'wide second'; lab.result.textContent = '';
  document.body.classList.add('raining');
  globe.flood(g);
  globe.fly(where, innerWidth > 860 ? 12.7 : 12, 58);
  const worker = new Worker('/flood-worker.js', { type: 'module' });
  storm = { worker, key };
  worker.onmessage = ({ data: w }) => {
    if (storm?.worker !== worker) return;
    globe.wet(w.h);
    measure(w);
    if (w.done) globe.still();
    if (w.done) lab.result.textContent = t.outcome(w.most, t.span(w.when));
  };
  worker.onerror = () => { halt(); lab.result.textContent = t.noGround; };
  worker.postMessage({ z: g.z, n: g.n, dx: g.dx, x: g.x, y: g.y, rain: rate, hours: 3, after: 1 });
}

function measure(w) {
  const t = T[lang], box = $('telemetry');
  const deep = d => (d < 1 ? [Math.round(d * 100), 'cm'] : [d.toFixed(1), 'm']);
  const hand = n => String(Math.floor(n)).padStart(2, '0');
  const cell = (label, value, unit = '') => el('div', '', el('b', '', `${value}`, el('small', '', unit)), el('span', '', label));
  box.replaceChildren(cell(t.tClock, `${hand(w.t / 3600)}:${hand(w.t % 3600 / 60)}`), cell(t.tFell, Math.round(w.fell), 'mm'), cell(t.tHere, ...deep(w.here)),
    cell(t.tDeep, ...deep(w.deep)), cell(t.tArea, (w.area / 1e6).toFixed(2), 'km²'), el('div', 'scale', el('i'), el('span', '', el('span', '', '3cm'), el('span', '', '30cm'), el('span', '', '1m'), el('span', '', '3m'))));
  box.hidden = false;
}

function words() {
  const t = T[lang];
  document.documentElement.lang = lang;
  document.title = $('brand').textContent = lang === 'ko' ? '섭리의 눈' : 'Eye of Providence';
  $('lang').textContent = t.other; $('add-title').textContent = t.add;
  $('who-label').textContent = t.who; $('where-label').textContent = t.where; $('find').textContent = t.find;
  $('who').placeholder = t.whoEx; $('where').placeholder = t.whereEx; $('foot').textContent = `${t.tap} ${t.foot}`;
  $('demo').textContent = t.demo; $('offline').textContent = t.offline;
  $('map').setAttribute('aria-label', t.map); $('no-map').textContent = t.noMap; $('layers-title').textContent = t.layers;
  for (const id of ['home', 'tilt', 'north', 'nearer', 'farther', 'sheet']) { $(id).title = t[id]; $(id).setAttribute('aria-label', t[id]); }
  $('hours').setAttribute('aria-label', t.hours);
  $('base').replaceChildren(...['satellite', 'relief'].map(k => {
    const b = button(t[k], '', () => { base = k; globe?.base(k); words(); });
    b.setAttribute('aria-pressed', base === k);
    return b;
  }));
  drawLayers(); drawTime();
}

function draw() {
  const t = T[lang];
  if (!last) return;
  const order = ['act', 'watch', 'unknown', 'clear'];
  // With no connection an old all-clear is not an all-clear.
  const list = last.places.map(p => (lost && p.state === 'clear' ? { ...p, state: 'unknown', label: t.cut } : p)).sort((a, b) => order.indexOf(a.state) - order.indexOf(b.state));
  $('places').replaceChildren(...list.map(place));
  drawPins(list);
  const top = list[0]?.state;
  const n = list.filter(p => p.state === top).length;
  $('summary').textContent = !list.length ? t.empty : top === 'clear' ? t.clear : t[top](n);
  $('checked').textContent = list.length ? t.checked(ago(last.now)) : '';
  $('demo').hidden = !last.demo; $('adding').hidden = last.demo;
  if (!list.length && !last.demo) $('adding').open = true;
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
  const p = last?.places.find(x => x.id === open);
  if (p && !picked) person(p);
}

$('lang').addEventListener('click', () => {
  lang = lang === 'ko' ? 'en' : 'ko';
  localStorage.setItem('anbu.lang', lang);
  words(); $('found').replaceChildren(); $('found-note').textContent = ''; select(null); globe?.ready.then(() => globe.speak(lang)); load(); survey();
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
      e.target.reset(); $('found').replaceChildren(); $('found-note').textContent = ''; $('adding').open = false;
      const { id } = await saved.json();
      await load();
      select(id);
    }))));
    [...$('found').querySelectorAll('button')].forEach((b, i) => b.append(results[i].name, el('small', '', results[i].where)));
  } catch { $('found-note').textContent = t.fail; }
  $('find').disabled = false;
});

/* ── The globe ─────────────────────────────────────────── */

const at = p => [p.lon, p.lat];

function drawPins(list) {
  globe?.places(list.map(p => {
    const pin = button('', `pin ${p.state}${open === p.id ? ' open' : ''}`, e => select(p.id));
    pin.addEventListener('click', e => e.stopPropagation());
    pin.append(el('span', 'tag', mark(p.state), el('span', 'name', p.who)));
    pin.setAttribute('aria-label', `${p.who}, ${p.label}`);
    pin.style.zIndex = open === p.id ? 5 : { act: 4, watch: 3, unknown: 2, clear: 1 }[p.state];  // the worst is never hidden behind the rest
    return { id: p.id, at: at(p), el: pin };
  }));
}

/** Opens a person on the right, flies there, and draws a line to everything that threatens them. */
function select(id) {
  open = id;
  shut();
  draw();
  const p = last?.places.find(x => x.id === id);
  if (!p) return;
  if (innerWidth <= 860) { $('people').classList.add('shut'); $('sheet').setAttribute('aria-expanded', false); }
  person(p);
  const from = p.hazards.filter(h => h.at).map(h => [h.at[1], h.at[0]]);
  globe?.links(at(p), from);
  const far = Math.max(0, ...from.map(f => km(at(p), f)));
  if (far > 25) globe?.fly(at(p), Math.max(3, 14.2 - Math.log2(far)), far > 400 ? 0 : 45);  // near enough to see both ends
  else globe?.fly(at(p));
}

function clock(ms) {
  return new Date(ms).toLocaleString(lang === 'ko' ? 'ko-KR' : 'en-GB', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}
/** Some sources give a time, some give words such as "25일 오전". */
function moment(x) {
  const n = typeof x === 'number' ? x : /^\d{4}-\d\d-\d\dT/.test(x || '') ? Date.parse(x) : NaN;
  return Number.isNaN(n) ? x || '' : clock(n);
}

function pick(kind, f, where) {
  open = null;
  shut();
  draw();
  picked = kind;
  const t = T[lang], rows = [];
  let title = f.title, note = '', list = '';
  if (kind === 'quakes') {
    title = `${t.mag} ${f.mag.toFixed(1)} ${t.names.quakes}`; note = f.place;
    rows.push([t.at, `${clock(f.t)} (${ago(new Date(f.t).toISOString())})`]);
    if (f.depth !== null) rows.push([t.depth, `${f.depth}km`]);
  } else if (kind === 'events') {
    title = f.name; note = f.title; rows.push([t.at, moment(Date.parse(f.updated))]);
  } else if (kind === 'fires') {
    title = t.names.fires; note = t.notes.fires;
    rows.push([t.at, clock(f.t)], [t.heat, t.times(f.n)], [t.power, `${Math.round(f.frp).toLocaleString()} MW`]);
  } else {
    title = f.area; note = f.part ? t.part : '';
    const until = i => (!i.until ? (i.from ? (lang === 'ko' ? `${moment(i.from)} ${t.from}` : `${t.from} ${moment(i.from)}`) : '')
      : lang === 'ko' ? `${moment(i.until)}${/^\d{4}-/.test(i.until) ? ' ' + t.until : ''}` : `${t.until} ${moment(i.until)}`);
    list = el('ul', 'grades', ...f.items.map(i => el('li', '', el('i', `g g${i.grade}`), el('span', '', i.title), el('span', 'soft', until(i)))));
  }
  const table = rows => el('dl', 'rows', ...rows.flatMap(([a, b]) => [el('dt', '', a), el('dd', '', b)]));
  const mine = (last?.places || []).map(p => [p, km(at(p), where)]).sort((a, b) => a[1] - b[1]).slice(0, 3);
  const near = mine.length && kind !== 'warnings';
  show(title, note, null, part('', list, rows.length ? table(rows) : ''), near ? part(t.near, table(mine.map(([p, d]) => [p.who, `${Math.round(d).toLocaleString()}km`]))) : '',
    part('', button(t.here, 'second wide', () => look(where)), f.url ? el('p', 'soft limits', `${t.source}: `, link(f.url.replace(/^http:/, 'https:'), f.source)) : ''));
  if (near) globe.links(where, mine.map(([p]) => at(p)));
}

/** Checks any point on Earth the way your own places are checked. */
async function look(where) {
  open = null;
  shut();
  draw();
  const mine = ++looking;
  picked = 'look';
  globe.spot(where);
  let p = null, name = '';
  const paint = () => { if (mine === looking) spotCard(p, name, where); };
  paint();
  globe.named(where, lang).then(n => { name = n; if (p) paint(); });
  for (let turn = 0; turn < 6 && mine === looking; turn++) {
    try {
      const r = await fetch(`/api/look?lat=${where[1].toFixed(3)}&lon=${where[0].toFixed(3)}&lang=${lang}`);
      if (!r.ok) throw new Error(r.status);
      p = await r.json();
    } catch { p = p || false; }
    paint();
    if (!p || !p.sources.some(s => s.status === 'loading')) return;
    await new Promise(done => setTimeout(done, 5000));
  }
}

function land(code, name) {
  try { return code ? new Intl.DisplayNames([lang], { type: 'region' }).of(code) : name; } catch { return name; }
}
const degrees = ([lon, lat]) => `${Math.abs(lat).toFixed(2)}°${lat < 0 ? 'S' : 'N'} ${Math.abs(lon).toFixed(2)}°${lon < 0 ? 'W' : 'E'}`;

function spotCard(p, name, where) {
  const t = T[lang], deg = degrees(where);
  if (!p) return show(p === null ? t.checking : t.lookFail, deg);
  const korean = p.town_km !== null, title = korean ? [p.where, p.name].filter(Boolean).join(' ') : p.sea ? deg : name || land(p.code, p.country);
  const under = korean ? t.town(p.name, p.town_km) : p.sea ? '' : [name && land(p.code, p.country), deg].filter(Boolean).join(' · ');
  show(title, under, p, ...findings(p), ...(p.sea ? [] : groundParts(where)), last?.demo || p.sea ? '' : part(t.keep, keeper(p, korean ? p.name : title)), part('', sourceList(p)));
}

let kept = '';  // what is being typed survives a redraw
function keeper(p, name) {
  const t = T[lang], who = el('input'), form = el('form', 'keep', who, el('button', '', t.add));
  Object.assign(who, { maxLength: 40, placeholder: t.whoEx, value: kept });
  who.setAttribute('aria-label', t.who);
  who.addEventListener('input', () => { kept = who.value; });
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const saved = await fetch('/api/places', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Anbu': '1' },
      body: JSON.stringify({ who: who.value, place: { ...p.place, name } }) });
    if (!saved.ok) return form.append(el('p', 'soft', t.fail));
    kept = '';
    const { id } = await saved.json();
    await load();
    select(id);
  });
  return form;
}

function drawLayers() {
  const t = T[lang];
  $('layer-list').replaceChildren(...Object.keys(shown).map(name => {
    const w = world[name], parts = w?.parts || [];
    const failed = w === null || parts.some(p => p.status === 'failed'), loading = w === undefined || parts.some(p => p.status === 'loading');
    const note = [];
    if (shown[name]) {
      if (failed) note.push(el('b', '', t.missed(parts.filter(p => p.status === 'failed').map(p => p.name).join(', ') || t.names[name])), el('br'));
      if (loading) note.push(el('b', '', t.getting), parts.some(p => p.name && p.status === 'loading') ? ` · ${parts.filter(p => p.status === 'loading').map(p => p.name).join(', ')}` : '', el('br'));
      if (!loading && !failed && drawing.has(name)) note.push(el('b', '', t.drawing), el('br'));
      if (parts.some(p => p.status === 'stale')) note.push(t.older, el('br'));
      if (name === 'rain' && w?.time) note.push(`${t.notes.rain} · ${ago(new Date(w.time).toISOString())}`);
      if (name === 'coverage' && !failed) note.push(t.notes[name]);
    }
    const n = w?.data.features.length;
    const seen = name === 'fires' && w ? w.data.features.reduce((a, f) => a + f.properties.n, 0) : 0;  // one place can be seen on several passes
    const b = button('', `layer${failed && shown[name] ? ' failed' : (loading || drawing.has(name)) && shown[name] ? ' loading' : ''}`, () => {
      shown[name] = !shown[name];
      globe?.show(name, shown[name] && (upTo === null || name === 'quakes' || name === 'fires'));
      globe && (globe.shown[name] = shown[name]);
      drawLayers();
      if (shown[name] && !world[name]) fetchLayer(name);
    });
    b.title = t.notes[name];
    b.setAttribute('role', 'switch'); b.setAttribute('aria-checked', shown[name]);
    b.append(el('span', `dot c-${name}`), el('span', 'name', t.names[name]), el('span', 'count', n && name !== 'warnings' ? (name === 'fires' ? seen.toLocaleString() : n.toLocaleString()) : ''), el('span', 'switch'), note.length ? el('span', 'note', ...note) : '');
    return el('li', '', b);
  }), broken ? el('li', 'gap', t.tiles) : '');
}

const drawing = new Set();
async function fetchLayer(name) {
  try {
    const r = await fetch(`/api/world/${name}?lang=${lang}`);
    if (!r.ok) throw new Error(r.status);
    const whole = world[name] && !world[name].parts.some(p => p.status !== 'ok');
    world[name] = await r.json();
    if (!whole) drawing.add(name);  // received is not yet visible
    drawLayers();
    await globe.ready;
    const mine = world[name];
    Promise.resolve(globe.put(name, mine)).then(() => { if (world[name] === mine && drawing.delete(name)) drawLayers(); });
    globe.show(name, shown[name] && (upTo === null || name === 'quakes' || name === 'fires'));
    globe.shown[name] = shown[name];
    if (world[name].parts.some(p => p.status === 'loading')) setTimeout(fetchLayer, 5000, name);
  } catch { world[name] = null; }
  drawLayers();
  if (name === 'quakes') drawTime();
}
function survey() {
  if (globe) for (const name of Object.keys(shown)) if (shown[name]) fetchLayer(name);
}

const ICON = { play: 'M7 4.5v15l12-7.500z', pause: 'M7 5h3.500v14H7zM13.500 5H17v14h-3.500z' };
function drawTime() {
  const t = T[lang], b = $('play');
  b.innerHTML = `<svg viewBox="0 0 24 24"><path d="${playing ? ICON.pause : ICON.play}"/></svg>`;
  b.title = playing ? t.pause : t.play; b.setAttribute('aria-label', b.title);
  $('when').replaceChildren(upTo === null ? t.live : clock(upTo), el('small', '', upTo === null ? clock(Date.now()) : t.only));
  const now = Date.now(), quakes = world.quakes?.data.features || [];
  $('ticks').setAttribute('viewBox', '0 0 1000 27');
  $('ticks').replaceChildren(...quakes.map(({ properties: q }) => {
    const r = document.createElementNS('http://www.w3.org/2000/svg', 'rect'), h = Math.max(2, (q.mag - 1.5) * 4.6);
    for (const [k, v] of Object.entries({ x: 1000 * (1 - (now - q.t) / (24 * HOUR)), y: 27 - h, width: 2.4, height: h })) r.setAttribute(k, v);
    return r;
  }));
}
function goTo(step) {
  upTo = step >= 288 ? null : Date.now() - (288 - step) * HOUR / 12;
  $('hours').value = step;
  globe?.time(upTo ?? Date.now(), upTo === null);
  drawTime();
}
function stop() { clearInterval(playing); playing = 0; }
$('hours').addEventListener('input', e => { stop(); goTo(+e.target.value); });
$('play').addEventListener('click', () => {
  if (playing) stop();
  else {
    globe?.rest();
    let step = upTo === null ? 0 : +$('hours').value;
    playing = setInterval(() => { step += 1; if (step >= 288) stop(); goTo(step); }, 70);
  }
  drawTime();
});

$('home').addEventListener('click', () => globe?.home());
$('tilt').addEventListener('click', () => globe?.tilt());
$('north').addEventListener('click', () => globe?.north());
$('nearer').addEventListener('click', () => globe?.zoom(1));
$('farther').addEventListener('click', () => globe?.zoom(-1));
const fold = (button, box) => $(button).addEventListener('click', () => $(button).setAttribute('aria-expanded', !$(box).classList.toggle('shut')));
fold('sheet', 'people');
if (innerWidth <= 860) { $('people').classList.add('shut'); $('sheet').setAttribute('aria-expanded', false); }
new ResizeObserver(([e]) => { document.body.style.setProperty('--sheet', `${e.target.offsetHeight}px`); globe?.frame(); }).observe($('people'));
addEventListener('keydown', e => { if (e.key === 'Escape') select(null); });

function begin() {
  try {
    globe = new Globe($('map'), lang, {
      pick, ask: look,
      point: (p, m) => {
        const t = T[lang];
        $('readout').replaceChildren(el('b', '', degrees([p[0] > 180 ? p[0] - 360 : p[0], p[1]])), m === null ? '' : m < 0 ? t.below(-m) : t.metres(m));
      },
      broken: () => { if (!broken) { broken = true; drawLayers(); } },
    });
  } catch {
    $('no-map').hidden = false;  // no WebGL: the list is the part that matters, and it still works
    for (const id of ['layers', 'tools', 'time']) $(id).hidden = true;
    return;
  }
  globe.ready.then(() => globe.spin());
  survey();
  if (last) draw();
}

words();
begin();
load();
setInterval(() => { load(); survey(); }, 5 * 60 * 1000);
setInterval(() => { if (last) $('checked').textContent = last.places.length ? T[lang].checked(ago(last.now)) : ''; if (upTo === null) drawTime(); }, 30000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) load(); });
