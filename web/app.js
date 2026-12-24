import { Scene } from './scene.js';

const $ = s => document.querySelector(s), make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const q = $('#q'), say = $('#say'), beam = $('#beam'), finds = $('#finds'), first = $('#first'), rest = $('#rest'), more = $('#more'), still = matchMedia('(prefers-reduced-motion: reduce)');
const scene = new Scene($('#stage')), FOOT = 38, BEAM = 180, PEEK = 175;
let state = { kind: 'home' }, turn = 0, extra = 0, versus = false, sheet, sweep = null, stock = [], rain;
if (!scene.ok) document.body.classList.add('flat');

// ---------------------------------------------------------------- the heap
const wide = () => document.documentElement.clientWidth, rand = (a, b) => a + Math.random() * (b - a);
const picture = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = src; });

async function heap() {
  home();
  if (!scene.ok) return;
  const [list, pic] = await Promise.all([fetch('heap.json').then(r => r.json()), picture('heap.webp')]);
  sheet = scene.picture(pic); stock = list.sort(() => Math.random() - .5); pour();
}

// Rain things in until there's enough stuff to fill the space under the words.
const room = () => $('header').offsetTop + $('header').offsetHeight + (wide() < 700 ? 30 : 44);
const amount = () => (wide() < 700 ? 1.6 : 1.25) * wide() * (scene.floorTo - room());
function pour() {
  clearInterval(rain); if (!sheet) return; const w = wide(), k = Math.min(1.1, Math.max(.6, w / 1300)), want = amount();
  const one = () => {
    if (!stock.length || state.kind !== 'home' || scene.things.reduce((a, t) => a + t.w * t.h, 0) > want) return false;
    const [i, x, y, bw, bh, tone] = stock.pop(), t = scene.make(i, sheet, [x, y, bw, bh], tone, rand(150, 285) * k); t.shared = true; t.x = rand(.04, .96) * w; t.y = -160; t.a = rand(-1.6, 1.6); t.vy = 900; t.va = rand(-3, 3); scene.drop(t); return true;
  };
  if (still.matches) { while (one()) scene.settle(5); scene.settle(150); scene.quiet = 9; } else rain = setInterval(() => { if (!one()) { clearInterval(rain); tidyUp(6); } }, 60);
}
// Old results leave until the heap is its proper size again.
function spare() { const old = scene.things.filter(t => !t.shared), want = amount(); let a = scene.things.reduce((a, t) => a + t.w * t.h, 0); while (a > want && old.length) { const t = old.shift(); a -= t.w * t.h; scene.forget(t); } }
// Anything that came to rest over the words gets a nudge.
function tidyUp(tries) { setTimeout(() => { if (state.kind !== 'home' || !tries) return; const up = scene.things.filter(t => t.y - Math.min(t.w, t.h) * .5 < room() - 20 && scene.held?.t !== t); if (!up.length) return; for (const t of up) { t.vx = (t.x < wide() / 2 ? 1 : -1) * rand(300, 700); t.vy = -200; } scene.stir(); tidyUp(tries - 1); }, 1900); }

function home() { if (scene.ok) { scene.size(innerHeight); scene.floorTo = innerHeight - FOOT; if (!scene.things.length) scene.floor = scene.floorTo; scene.dimTo = 1; } document.body.style.height = ''; $('#stage').style.touchAction = 'none'; pour(); }

// ---------------------------------------------------------------- where everything goes
function plan(cards) {
  const w = wide(), side = parseFloat(getComputedStyle($('header')).paddingLeft), top = $('header').offsetTop + $('header').offsetHeight + (w < 700 ? 22 : 30), slots = [], big = w >= 900;
  const fit = (c, x, y, bw, bh) => { const k = Math.min(bw / c.s[0], bh / c.s[1]), sw = c.s[0] * k, sh = c.s[1] * k; return { x: x + sw / 2, y: y + bh - sh / 2, w: sw, h: sh, left: x, foot: y + bh, room: bw, tall: bh }; };
  if (versus) {
    const cols = big ? Math.min(8, Math.floor((w - 2 * side) / 165)) : 3, rows = big ? 1 : 2, cw = (w - 2 * side) / cols, ph = big ? Math.min(150, (innerHeight - top - 420) / 2 + 60) : 84, rh = ph + (big ? 78 : 80); let y = top;
    for (const team of cards) { team.y = y; y += big ? 70 : 64; team.slots = team.cards.slice(0, cols * rows).map((c, i) => fit(c, side + (i % cols) * cw, y + Math.floor(i / cols) * rh, cw - (big ? 26 : 16), ph)); y += rows * rh + 14; }
    return { bottom: y, side };
  }
  const fw = big ? Math.min(350, (w - 2 * side) * .27) : w - 2 * side, fh = big ? Math.min(380, Math.max(240, innerHeight - top - 330)) : 210;
  slots.push(fit(cards[0], side, top, fw - 20, fh));
  const x0 = big ? side + fw + 50 : side, cols = big ? Math.max(3, Math.min(6, Math.floor((w - side - x0) / 205))) : w > 600 ? 3 : 2, cw = (w - side - x0) / cols, ph = big ? 148 : 122, rh = ph + (big ? 84 : 80) + (cards.some(c => c.versions) && state.kind !== 'like' ? 16 : 0);
  const y0 = big ? top : top + fh + first.offsetHeight + 50, rows = (big ? Math.max(2, Math.floor((innerHeight - top - 120) / rh)) : 3) + extra * 2, n = Math.min(cards.length - 1, cols * rows);
  for (let i = 0; i < n; i++) slots.push(fit(cards[i + 1], x0 + (i % cols) * cw, y0 + Math.floor(i / cols) * rh, cw - 34, ph));
  const end = y0 + Math.ceil(n / cols) * rh; return { slots, side, x0, left: cards.length - 1 - n, bottom: Math.max(end + (cards.length - 1 > n ? 34 : 0), big ? top + fh + first.offsetHeight + 24 : 0), end };
}

const put = (el, s) => { el.style.left = s.left + 'px'; el.style.top = s.foot + 10 + 'px'; el.style.width = s.room + 'px'; el.style.setProperty('--ph', s.tall + 'px'); };
const tidy = n => n.replace(/\w+\^/, '').replace(/^(amazon ?basics?|amazon brand|amazon essentials|amazon ?commercial|amazon|by amazon)\b[\s–—:-]*/i, '').replace(/^[\s–—,:-]+/, '') || n;
const marks = why => { const e = make('span', 'why'); if (Object.keys(why || {}).length > 1) for (const k of ['words', 'meaning', 'look']) if (why[k] != null) { const i = make('i', k); i.style.setProperty('--v', why[k]); e.append(i); } return e; };

function label(c, own) {
  const b = make('button', 'find'); b.type = 'button'; b.append(make('span', 'hit'), make('span', 'name', tidy(c.name))); if (c.versions && !own && state.kind !== 'like') b.append(make('span', 'versions', c.versions === 1 ? 'and 1 other version' : `and ${c.versions} other versions`));
  if (!scene.ok) { const i = make('img'); i.src = c.src || `photo/${c.i}.webp`; i.alt = ''; b.prepend(i); }
  if (own) b.disabled = true; else { b.title = c.name; b.setAttribute('aria-label', `${c.name}. Show things like it.`); b.onclick = () => go({ kind: 'like', i: c.i }); if (!c.first) b.append(marks(c.why)); }
  for (const [on, v] of [['pointerenter', 2.2], ['focus', 2.2], ['pointerleave', 1], ['blur', 1]]) b.addEventListener(on, () => { if (c.thing) { c.thing.toGhost = v; scene.wake(.4); } });
  c.el = b; return b;
}

function key(why, names) {
  const d = make('div', 'key'); for (const [k, n] of names) if (why?.[k] != null) { d.append(make('span', '', n)); const i = make('i', k); i.style.setProperty('--v', why[k]); i.title = Math.round(why[k] * 100) + ' out of 100'; d.append(i); } return d;
}

// ---------------------------------------------------------------- searching
async function go(to, back) {
  const me = ++turn; if (to.kind === 'home') return reset(back);
  if (to.kind !== state.kind || to.kind === 'words') versus = false;
  extra = 0; q.blur(); $('#pad').hidden = true; say.textContent = 'Scanning…'; begin(true); scene.jolt(200);
  let r;
  try {
    const get = async (url, init) => { const a = await fetch(url, init), b = await a.json().catch(() => ({})); if (!a.ok) throw Error(typeof b.detail === 'string' ? b.detail : 'That didn’t work. Try again.'); return b; };
    if (to.kind === 'words') r = await get(`api/search?q=${encodeURIComponent(to.q)}${to.exact ? '&fix=false' : ''}`);
    else if (to.kind === 'like') r = await get(`api/like/${to.i}?but=${encodeURIComponent(to.but || '')}`);
    else r = await get(`api/photo?drawing=${to.kind === 'draw'}&but=${encodeURIComponent(to.but || '')}`, { method: 'POST', body: to.blob, headers: { 'Content-Type': to.blob.type } });
  } catch (e) { if (me === turn) { calm(); say.textContent = e instanceof TypeError ? 'I can’t reach the shop. Check your connection and try again.' : e.message; } return; }
  if (me !== turn) return;
  state = { ...to, r }; if (!back && to.kind === 'words') history.pushState({}, '', '?q=' + encodeURIComponent(to.q)); if (!back && to.kind === 'like' && !to.but) history.pushState({}, '', '?like=' + to.i);
  if (to.kind === 'words') q.value = to.q; else if (!to.but) q.value = '';
  await show(me);
}

function words() {
  const { kind, r, q: typed, but } = state, change = kind !== 'words' && kind !== 'draw'; $('#lead').hidden = !change; $('#ask').classList.toggle('but', change);
  q.placeholder = change ? 'red' : 'Type what you want'; q.setAttribute('aria-label', change ? 'Like this, but' : 'Type what you want'); fit();
  $('#versus').hidden = kind !== 'words'; $('#versus').setAttribute('aria-pressed', versus); $('#versus').textContent = versus ? 'Back to the results' : 'Compare with the old search'; $('#again').hidden = false;
  say.textContent = ''; const link = (t, f) => { const b = make('button', '', t); b.type = 'button'; b.onclick = f; return b; };
  if (kind === 'words') { if (r.changed.length) say.append(`Looked for “${r.fixed}”. `, link(`Search for “${typed}” instead`, () => go({ kind: 'words', q: typed, exact: true }))); else say.append(`Searched ${r.of.toLocaleString('en')} things in ${(r.ms / 1000).toFixed(2)} seconds.`); }
  if (kind === 'draw') { say.append(`Is it a drawing of: ${r.guess[0]}? Or maybe `); r.guess.slice(1).forEach((g, i, all) => say.append(link(g, () => go({ kind: 'words', q: g })), ['?', ' or ', ', ', ', '][all.length - 1 - i])); q.value = ''; }
  if (kind === 'photo' || kind === 'like') say.append(but ? 'Still a lot like it, with your change.' : `${r.first?.versions ? `Its other version${r.first.versions > 1 ? 's come' : ' comes'} first, then the most similar things.` : 'These are the most like it.'} Add a change, such as red, wooden or for kids.`);
}

function lead() {      // what goes in the big place on the left
  const { kind, r } = state;
  if (kind === 'like') return { ...r.first, first: true, own: true };
  if (kind === 'photo' || kind === 'draw') return { i: 'own', name: kind === 'photo' ? 'Your photo' : 'Your drawing', s: [state.pic.width, state.pic.height], x: kind === 'photo' ? 0 : 1, pic: state.pic, src: state.pic.toDataURL?.(), first: true, own: true };
}

async function show(me) {
  words(); let cards = state.r.cards.map(c => ({ ...c })); finds.hidden = false; first.textContent = rest.textContent = ''; document.querySelectorAll('.team').forEach(e => e.remove());
  if (versus) {
    let o; try { o = await (await fetch(`api/old?q=${encodeURIComponent(state.q)}`)).json(); } catch { o = { cards: [] }; } if (me !== turn) return;
    const teams = [{ name: 'Rummage', note: state.r.changed.length ? `Looked for “${state.r.fixed}”.` : 'Words, meaning and looks together.', cards }, { name: 'The old search', note: `Looked for “${state.q}”.`, cards: (o.cards || []).map(c => ({ ...c, team: 'old' })) }];
    const p = plan(teams); more.hidden = true; const all = [];
    for (const t of teams) { const h = make('h2', 'team', t.name); h.append(make('small', '', t.note)); h.style.cssText = `left:${p.side}px;top:${t.y}px`; finds.append(h); t.cards.slice(0, t.slots.length).forEach((c, i) => { c.slot = t.slots[i]; const li = make('li'); li.append(label(c)); rest.append(li); put(c.el, c.slot); all.push(c); }); }
    return arrive(all, p.bottom, me);
  }
  const lone = lead(); if (lone) cards.unshift(lone); else cards[0].first = true;
  const a = cards[0]; first.append(label(a, a.own));
  if (a.about?.length) first.append(make('p', 'about', a.about.join(' ')));
  if (a.why) first.append(key(a.why, [['words', 'Words'], ['meaning', 'Meaning'], ['look', 'Look']]));
  const w0 = wide() >= 900 ? 330 : wide() - 40; first.style.width = w0 + 'px';
  const p = plan(cards), s0 = p.slots[0]; put(first, s0); first.style.setProperty('--ph', s0.tall + 'px'); a.el.style.setProperty('--ph', s0.tall + 'px'); a.slot = s0;
  p.slots.slice(1).forEach((s, i) => { const c = cards[i + 1], li = make('li'); c.slot = s; li.append(label(c)); rest.append(li); put(c.el, s); });
  more.hidden = p.left <= 0; more.style.cssText = `left:${p.x0}px;top:${p.end}px`;
  return arrive(cards.slice(0, p.slots.length), p.bottom, me);
}

// Everything found starts as one more X-ray in the heap. The beam passes, it turns real, and it flies to its place.
async function arrive(cards, bottom, me) {
  const h = Math.max(innerHeight, bottom + 185 + FOOT); document.body.style.height = h + 'px'; $('#stage').style.touchAction = 'pan-y';
  if (!scene.ok) { cards.forEach(c => c.el.classList.add('in')); return calm(); }
  const id = c => (c.team || '') + c.i, keep = new Map(cards.map(c => [id(c), c]));
  for (const t of [...scene.finds]) if (!keep.has(t.id)) t.id === 'own' ? scene.forget(t) : letGo(t);
  await Promise.race([Promise.all(cards.map(async c => { try { c.img = c.pic || await picture(`photo/${c.i}.webp`); } catch { c.el.classList.add('in'); } })), new Promise(r => setTimeout(r, 6000))]); if (me !== turn) return;
  const depth = Math.min(scene.floor - scene.top(), innerHeight * .75), stay = still.matches; if (h !== scene.h) scene.size(h); scene.floorTo = h - FOOT + Math.max(0, depth - PEEK); scene.dimTo = .55; setTimeout(level, 2600, me, 3);
  const top = scene.floor - depth;
  cards.forEach((c, rank) => {
    if (!c.img) return; const old = scene.finds.find(t => t.id === id(c)), lying = scene.things.find(t => t.id === c.i && !c.team); let t = old || lying;
    if (!t) { t = scene.make(id(c), scene.picture(c.img), [0, 0, c.img.width, c.img.height], c.x, rand(130, 210)); t.x = rand(.06, .94) * wide(); t.y = rand(top + 40, Math.max(top + 60, Math.min(scene.floor - 60, scrollY + innerHeight - 90))); t.a = rand(-1.1, 1.1); t.see = 0; }
    t.id = id(c); t.to = 1; c.thing = t; t.next = { slot: c.slot, wait: rank * .028, el: c.el }; t.toGhost = 1; scene.lift(t);
    if (stay || old) { t.toReal = 1; t.slot = c.slot; t.next = null; if (stay) Object.assign(t, { x: c.slot.x, y: c.slot.y, w: c.slot.w, h: c.slot.h, a: 0, real: 1, see: 1 }); c.el.classList.add('in'); } else { t.slot = null; t.scan = true; }
  });
  scene.finds.sort((a, b) => a.y - b.y); if (stay) { scene.floor = scene.floorTo; calm(); } else begin(false);
}

// Once the heap has settled, raise or lower it until the right amount shows below the results.
function level(me, tries) { if (me !== turn || state.kind === 'home' || !scene.things.length) return; const off = scene.h - FOOT - PEEK - scene.top(); if (Math.abs(off) > 25) { scene.floorTo = Math.max(scene.h - FOOT, scene.floorTo + off); scene.stir(); if (tries) setTimeout(level, 1500, me, tries - 1); } }

function letGo(t) { t.scan = false; t.next = null; const i = scene.finds.indexOf(t); if (i >= 0) scene.finds.splice(i, 1); if (t.shared) t.id = +t.id; else if (t.id === 'own' || t.y - scrollY > innerHeight + 100) return scene.forget(t); t.w = Math.min(t.w, (wide() < 700 ? 130 : 220) * Math.min(1, t.shape)); t.h = t.w / t.shape; t.vx = rand(-80, 80); t.vy = rand(-200, 0); t.va = rand(-2, 2); scene.drop(t); const spare = scene.things.filter(x => !x.shared); while (spare.length > 24) scene.forget(spare.shift()); }

function begin(wait) { sweep = { x: -BEAM, wait }; beam.classList.add('on'); scene.each = swing; scene.wake(wait ? 9e9 : 3); }
function swing(dt) {
  if (!sweep) return; const w = wide(); sweep.x += dt * (w + BEAM) / (sweep.wait ? 1.5 : 1.05);
  if (sweep.x > w) { if (sweep.wait) sweep.x = -BEAM; else return calm(); }
  beam.style.transform = `translateX(${sweep.x}px)`; scene.line = sweep.wait ? -1 : sweep.x + BEAM * .986; scene.awake = Math.max(scene.awake, .3);
  if (!sweep.wait) for (const t of scene.finds) if (t.next && scene.line > t.x + Math.max(t.w, t.h) * .55) land(t);
}
function land(t) { t.scan = false; t.real = t.toReal = 1; t.slot = t.next.slot; t.wait = t.next.wait; const e = t.next.el; setTimeout(() => e.classList.add('in'), 380 + t.wait * 1000); t.next = null; }
function calm() { sweep = null; beam.classList.remove('on'); beam.style.transform = ''; scene.each = null; scene.awake = Math.min(scene.awake, 2); for (const t of scene.finds) if (t.next) land(t); }

function reset(back) {
  turn++; calm(); versus = false; state = { kind: 'home' }; finds.hidden = true; for (const id of ['#versus', '#again', '#lead']) $(id).hidden = true; $('#ask').classList.remove('but'); q.value = ''; q.placeholder = 'Type what you want'; fit(); if (!back) history.pushState({}, '', location.pathname);
  for (const t of [...scene.finds]) t.id === 'own' ? scene.forget(t) : letGo(t); scrollTo({ top: 0 }); home(); spare(); hint(); if (matchMedia('(hover: hover)').matches) q.focus();
}

function hint() {
  say.textContent = 'Try '; const t = ['surge peotector', 'stop my cat scratching the sofa', 'brass lamp for reading'];
  t.forEach((x, i) => { const b = make('button', '', x); b.type = 'button'; b.onclick = () => go({ kind: 'words', q: x }); say.append(b, i === 0 ? ', ' : i === 1 ? ' or ' : '.'); });
}

// ---------------------------------------------------------------- typing, throwing, photos, drawing
$('#ask').onsubmit = e => { e.preventDefault(); const t = q.value.trim(), { kind } = state; if (kind === 'like' || kind === 'photo') go({ ...state, r: null, but: t }); else if (t) go({ kind: 'words', q: t }); };
// Long searches get smaller letters, then a second line, so you can always read all of it.
function fit() {
  q.style.fontSize = ''; const c = getComputedStyle(q), size = parseFloat(c.fontSize), g = fit.g ||= make('canvas').getContext('2d'); g.font = `${c.fontWeight} ${size}px ${c.fontFamily}`;
  const k = (q.clientWidth - 6) / (g.measureText(q.value).width * .985); if (k < 1) q.style.fontSize = size * Math.max(.66, k) + 'px';
  q.style.height = 'auto'; q.style.height = q.scrollHeight + 'px';
}
q.onkeydown = e => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); $('#ask').requestSubmit(); } };
q.oninput = () => { fit(); if (scene.ok && !still.matches && state.kind === 'home') scene.jolt(130); };
$('#again').onclick = () => reset(); $('h1 a').onclick = e => { e.preventDefault(); reset(); };
$('#versus').onclick = () => { versus = !versus; const me = ++turn; begin(true); show(me); };
more.onclick = () => { extra++; const n = rest.children.length; show(++turn).then(() => rest.children[n]?.firstChild.focus({ preventScroll: true })); };

const stage = $('#stage'), here = e => ({ x: e.pageX, y: e.pageY });
stage.onpointerdown = e => { const p = here(e), t = scene.ok && scene.at(p.x, p.y); if (!t) return; if (e.pointerType === 'mouse' || state.kind === 'home') { scene.held = { t, ...p }; stage.setPointerCapture(e.pointerId); scene.wake(1); stage.style.cursor = 'grabbing'; } };
stage.onpointermove = e => { const p = here(e); if (scene.held) Object.assign(scene.held, p); else if (e.pointerType === 'mouse' && scene.ok) stage.style.cursor = scene.at(p.x, p.y) ? 'grab' : ''; };
stage.onpointerup = stage.onpointercancel = () => { scene.held = null; stage.style.cursor = ''; };

const blob = (c, type) => new Promise(r => c.toBlob(r, type, .88));
async function use(file) {
  let i; const url = URL.createObjectURL(file); try { i = await picture(url); } catch { say.textContent = 'I can’t open that file as a photo. Try a JPG or a PNG.'; return; } finally { URL.revokeObjectURL(url); }
  const k = Math.min(1, 420 / Math.max(i.width, i.height)), c = make('canvas'); c.width = Math.max(1, Math.round(i.width * k)); c.height = Math.max(1, Math.round(i.height * k)); const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(i, 0, 0, c.width, c.height);
  scene.finds.filter(t => t.id === 'own').forEach(t => scene.forget(t)); go({ kind: 'photo', blob: await blob(c, 'image/jpeg'), pic: c });
}
$('#photo').onclick = () => $('#file').click(); $('#file').onchange = e => { if (e.target.files[0]) use(e.target.files[0]); e.target.value = ''; };
addEventListener('dragover', e => e.preventDefault()); addEventListener('drop', e => { e.preventDefault(); const f = e.dataTransfer?.files[0]; if (f) use(f); });
addEventListener('paste', e => { const f = [...e.clipboardData?.files || []].find(f => f.type.startsWith('image/')); if (f) { e.preventDefault(); use(f); } });

const pad = $('#pad'), pc = pad.querySelector('canvas'); let lines = [];
function ink(c, k = 1, dx = 0, dy = 0, thick = 7) { const g = c.getContext('2d'); g.lineWidth = thick; g.lineCap = g.lineJoin = 'round'; g.strokeStyle = '#0b2a63'; for (const l of lines) { g.beginPath(); l.forEach(([x, y], i) => g[i ? 'lineTo' : 'moveTo']((x - dx) * k, (y - dy) * k)); if (l.length === 1) g.lineTo((l[0][0] - dx) * k + .1, (l[0][1] - dy) * k); g.stroke(); } }
function clear() { lines = []; const d = devicePixelRatio || 1; pc.width = innerWidth * d; pc.height = innerHeight * d; pc.getContext('2d').scale(d, d); $('#done').disabled = true; }
$('#draw').onclick = () => { pad.hidden = false; clear(); pc.focus(); }; $('#wipe').onclick = clear; $('#stop').onclick = () => { pad.hidden = true; }; addEventListener('keydown', e => { if (e.key === 'Escape' && !pad.hidden) pad.hidden = true; });
pc.onpointerdown = e => { pc.setPointerCapture(e.pointerId); lines.push([[e.clientX, e.clientY]]); ink(pc); $('#done').disabled = false; };
pc.onpointermove = e => { if (e.buttons && lines.length) { for (const p of e.getCoalescedEvents?.() || [e]) lines.at(-1).push([p.clientX, p.clientY]); const g = pc.getContext('2d'), l = lines.at(-1).slice(-6); const keep = lines; lines = [l]; ink(pc); lines = keep; } };
$('#done').onclick = async () => {
  const p = lines.flat(); if (p.length < 2) return; const xs = p.map(a => a[0]), ys = p.map(a => a[1]), x = Math.min(...xs), y = Math.min(...ys), w = Math.max(...xs) - x, h = Math.max(...ys) - y, k = 196 / Math.max(w, h, 30);
  const c = make('canvas'); c.width = c.height = 260; const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 260, 260); ink(c, k, x - (260 / k - w) / 2, y - (260 / k - h) / 2, 5);
  const s = make('canvas'); s.width = Math.max(20, w * k + 16); s.height = Math.max(20, h * k + 16); ink(s, k, x - 8 / k, y - 8 / k, 5);
  scene.finds.filter(t => t.id === 'own').forEach(t => scene.forget(t)); go({ kind: 'draw', blob: await blob(c, 'image/png'), pic: s });
};

// ---------------------------------------------------------------- how good is it?
$('#how').onclick = async () => {
  $('#exam').showModal(); const box = $('#scores'); if (box.children.length) return; const e = await (await fetch('exam.json')).json();
  for (const g of e.groups) { const s = make('section', 'score'); s.append(make('h3', '', g.name)); for (const b of g.bars) { const r = make('div', 'bar'), i = make('i'); i.style.cssText = `--v:${b.v};--c:${b.c}`; r.append(make('span', '', b.name), i, make('span', '', b.v.toFixed(0) + '%')); s.append(r); } box.append(s); }
};
$('#exam').onclick = e => { if (e.target === $('#exam')) $('#exam').close(); };

let last = [wide(), innerHeight]; addEventListener('resize', () => { const now = [wide(), innerHeight]; if (now[0] === last[0] && Math.abs(now[1] - last[1]) < 130) return; last = now; if (state.kind === 'home') home(); else show(++turn); });
function open() { const p = new URLSearchParams(location.search), i = p.get('like'); if (p.get('q')) go({ kind: 'words', q: p.get('q').slice(0, 100) }, true); else if (/^\d+$/.test(i || '')) go({ kind: 'like', i: +i }, true); else if (state.kind !== 'home') reset(true); }
addEventListener('popstate', open);
hint(); fit(); document.fonts?.ready.then(fit); heap().then(open); if (matchMedia('(hover: hover)').matches) q.focus();
window.rummage = { scene, go };
