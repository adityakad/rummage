// The scanner: a heap of see-through things with real weight, drawn on the graphics chip.
// Nothing is drawn while nothing moves.
const SUB = 5, G = 2400, PAPER = [.969, .980, .973];

const VS = `attribute vec2 p; uniform vec4 at, uv; uniform vec2 room; uniform float turn; varying vec2 v; varying float sx;
void main(){ vec2 q = p * at.zw; float c = cos(turn), s = sin(turn); q = vec2(q.x*c - q.y*s, q.x*s + q.y*c) + at.xy; sx = q.x; v = uv.xy + (p + .5) * uv.zw; gl_Position = vec4(q.x/room.x*2.-1., 1.-q.y/room.y*2., 0, 1); }`;

// Dark things are dense, so they get deep colours, like in a real scanner. Edges are drawn a little darker.
const FS = `precision mediump float; varying vec2 v; varying float sx; uniform sampler2D t; uniform vec2 px; uniform vec4 lim; uniform float tone, see, line; uniform int real;
vec4 at(vec2 u){ return texture2D(t, clamp(u, lim.xy, lim.zw)); }
float grey(vec4 c){ return dot(c.rgb, vec3(.34)) / max(c.a, .04); }
vec3 ramp(vec3 a, vec3 b, vec3 c, float d){ return d < .33 ? mix(vec3(1), a, d/.33) : d < .66 ? mix(a, b, (d-.33)/.33) : mix(b, c, (d-.66)/.34); }
void main(){
  vec4 c = at(v);
  if (real == 1) { if (sx > line) discard; gl_FragColor = c * see; return; }
  float g = grey(c), e = abs(g - grey(at(v + vec2(px.x, 0)))) + abs(g - grey(at(v + vec2(0, px.y)))) + .5 * abs(c.a - at(v - px).a);
  float d = clamp(.17 + .60 * (1. - g) + .9 * e, 0., 1.);
  vec3 x = tone < .5 ? ramp(vec3(1,.77,.38), vec3(.94,.47,.08), vec3(.47,.17,.02), d) : tone < 1.5 ? ramp(vec3(.47,.78,.94), vec3(.08,.35,.75), vec3(.02,.07,.31), d) : ramp(vec3(.67,.88,.51), vec3(.16,.59,.27), vec3(.03,.24,.15), d);
  gl_FragColor = vec4(mix(vec3(1), x, c.a * see), 1);
}`;

const lerp = (a, b, k) => a + (b - a) * k, cap = (v, m) => v > m ? m : v < -m ? -m : v;

export class Scene {
  constructor(canvas) {
    this.c = canvas; this.things = []; this.finds = []; this.w = innerWidth; this.h = innerHeight; this.floor = this.floorTo = this.h; this.awake = 0; this.drag = 1; this.held = null; this.dim = this.dimTo = 1; this.line = -1; this.quiet = 0;
    const g = this.g = canvas.getContext('webgl', { alpha: false, antialias: false, powerPreference: 'low-power' }); this.ok = !!g; if (!g) return;
    const p = this.p = g.createProgram();
    for (const [k, s] of [[g.VERTEX_SHADER, VS], [g.FRAGMENT_SHADER, FS]]) { const o = g.createShader(k); g.shaderSource(o, s); g.compileShader(o); if (!g.getShaderParameter(o, g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(o)); g.attachShader(p, o); }
    g.linkProgram(p); g.useProgram(p); this.u = {}; for (const n of ['at', 'uv', 'room', 'turn', 't', 'px', 'lim', 'tone', 'see', 'line', 'real']) this.u[n] = g.getUniformLocation(p, n);
    g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-.5, -.5, .5, -.5, -.5, .5, .5, .5]), g.STATIC_DRAW); g.enableVertexAttribArray(0); g.bindAttribLocation(p, 0, 'p'); g.vertexAttribPointer(g.getAttribLocation(p, 'p'), 2, g.FLOAT, false, 0, 0);
    g.enable(g.BLEND); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); this.frame = this.frame.bind(this); this.size(this.h);
  }

  // The canvas is as tall as the page, so it scrolls with it.
  size(h) {
    const d = Math.min(devicePixelRatio || 1, h > 1700 ? 1.5 : 2), was = this.w; this.w = document.documentElement.clientWidth; this.h = h;
    this.c.width = Math.round(this.w * d); this.c.height = Math.round(h * d); this.c.style.height = h + 'px'; this.g.viewport(0, 0, this.c.width, this.c.height);
    if (was !== this.w) for (const t of this.things) t.x *= this.w / was;
    this.wake(1);
  }

  // Something was touched, so let things move freely. Left alone, they slow down and then stop for good.
  stir() { this.quiet = 0; this.wake(1); }
  wake(s = 1) { if (!this.ok) return; if (this.awake <= 0 && !this.going) { this.going = true; this.last = performance.now(); requestAnimationFrame(this.frame); } this.awake = Math.max(this.awake, s); }

  picture(source) {
    const g = this.g, tex = g.createTexture(); g.bindTexture(g.TEXTURE_2D, tex); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, source);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR);
    return { tex, w: source.width, h: source.height };
  }

  make(id, pic, box, tone, long) {
    const [x, y, w, h] = box, k = long / Math.max(w, h);
    return { id, pic, tone, uv: [x / pic.w, y / pic.h, w / pic.w, h / pic.h], shape: w / h, w: w * k, h: h * k, x: 0, y: 0, a: 0, vx: 0, vy: 0, va: 0, px: 0, py: 0, pa: 0, real: 0, see: 1, ghost: 0, wait: 0, slot: null };
  }

  // Into the heap: a few circles stuck together are enough to roll, lean and stack. They're smaller than the picture, so things overlap.
  drop(t) {
    const { w, h } = t, short = Math.min(w, h), long = Math.max(w, h), r = short * .28, n = Math.min(6, Math.max(1, Math.round(long / short * 1.5))), run = Math.max(0, long / 2 - r * 1.2);
    t.r = r; t.dots = Array.from({ length: n }, (_, i) => { const o = n > 1 ? -run + 2 * run * i / (n - 1) : 0; return w >= h ? [o, 0] : [0, o]; });
    t.m = w * h / 9000; t.i = t.m * (w * w + h * h) / 14; t.slot = null; t.toReal = 0; t.ghost = 0; t.to = 1; if (!this.things.includes(t)) this.things.push(t); this.stir();
  }

  lift(t) { const i = this.things.indexOf(t); if (i >= 0) this.things.splice(i, 1); if (this.held?.t === t) this.held = null; if (!this.finds.includes(t)) this.finds.push(t); this.wake(2); }
  forget(t) { for (const l of [this.things, this.finds]) { const i = l.indexOf(t); if (i >= 0) l.splice(i, 1); } if (!t.shared) this.g.deleteTexture(t.pic.tex); }

  at(x, y) {
    for (let k = this.things.length - 1; k >= 0; k--) {
      const t = this.things[k], c = Math.cos(-t.a), s = Math.sin(-t.a), dx = x - t.x, dy = y - t.y;
      if (Math.abs(dx * c - dy * s) < t.w * .42 && Math.abs(dx * s + dy * c) < t.h * .42) return t;
    }
  }

  top() { let y = this.floor; const l = this.things.map(t => t.y - Math.min(t.w, t.h) / 2).sort((a, b) => a - b); return l.length ? l[Math.floor(l.length * .03)] : y; }
  jolt(power) { for (const t of this.things) { t.vy -= power * (.3 + Math.random()); t.vx += power * (Math.random() - .5) * .8; t.va += (Math.random() - .5) * power / 80; } this.stir(); }
  settle(rounds) { for (let i = 0; i < rounds; i++) for (let k = 0; k < SUB; k++) this.step(1 / 60 / SUB); for (const t of this.things) t.vx = t.vy = t.va = 0; }

  frame(now) {
    const dt = Math.min(.03, Math.max(.001, (now - this.last) / 1000)); this.last = now; this.awake -= dt; this.quiet = this.held ? 0 : this.quiet + dt;
    if (Math.abs(this.floorTo - this.floor) > .5) { const by = (this.floorTo - this.floor) * Math.min(1, dt * 6); this.floor += by; if (by < 0) for (const t of this.things) t.y += by; this.stir(); }
    if (Math.abs(this.dimTo - this.dim) > .004) { this.dim = lerp(this.dim, this.dimTo, Math.min(1, dt * 5)); this.wake(.2); }
    this.drag = 1 - Math.min(.12, Math.max(0, this.quiet - 1.6) * .03); const asleep = this.quiet > 5.5;
    if (!asleep) for (let i = 0; i < SUB; i++) this.step(dt / SUB);
    let fast = 0; for (const t of this.things) { if (t.y < this.floor + 200) fast = Math.max(fast, Math.abs(t.vx) + Math.abs(t.vy) + Math.abs(t.va) * 40); this.ease(t, dt); }
    if (!asleep && (fast > 14 || this.held)) this.wake(.25);
    for (const t of this.finds) this.fly(t, dt);
    this.each?.(dt); this.draw();
    if (this.awake > 0) requestAnimationFrame(this.frame); else this.going = false;
  }

  ease(t, dt) { for (const [k, to] of [['real', t.toReal ?? 0], ['see', t.to ?? 1], ['ghost', t.toGhost ?? 0]]) if (Math.abs(t[k] - to) > .004) { t[k] = lerp(t[k], to, Math.min(1, dt * 7)); this.wake(.2); } else t[k] = to; }

  // Found things spring to their place in the line-up.
  fly(t, dt) {
    this.ease(t, dt); if (!t.slot) return; if (t.wait > 0) { t.wait -= dt; this.wake(.2); return; }
    const s = t.slot, k = 70, d = 15; let far = 0;
    for (const [p, v, to] of [['x', 'vx', s.x], ['y', 'vy', s.y], ['a', 'va', 0], ['w', 'vw', s.w], ['h', 'vh', s.h]]) { t[v] = (t[v] || 0) + ((to - t[p]) * k - (t[v] || 0) * d) * dt; t[p] += t[v] * dt; far += Math.abs(to - t[p]) * (p === 'a' ? 60 : 1) + Math.abs(t[v]) * .05; }
    if (far > .4) this.wake(.2); else { t.x = s.x; t.y = s.y; t.a = 0; t.w = s.w; t.h = s.h; }
  }

  step(dt) {
    const T = this.things, cell = 110, grid = new Map();
    for (const t of T) {
      if (t.y > this.floor + 500) { t.y = this.floor + 100; t.vy = 0; }
      t.vy += G * dt; t.px = t.x; t.py = t.y; t.pa = t.a;
      if (this.held?.t === t) { t.vx = (this.held.x - t.x) * 14; t.vy = (this.held.y - t.y) * 14; t.va *= .9; }
      t.x += t.vx * dt; t.y += t.vy * dt; t.a += t.va * dt;
    }
    for (const t of T) {
      const c = Math.cos(t.a), s = Math.sin(t.a);
      for (const [ox, oy] of t.dots) {
        const o = { t, rx: ox * c - oy * s, ry: ox * s + oy * c }, x = t.x + o.rx, y = t.y + o.ry, deep = y + t.r - this.floor, left = -20 + t.r - x, right = x + t.r - this.w - 20;
        if (deep > 0) this.push(o, null, 0, -1, deep, o.rx, o.ry + t.r);
        if (left > 0) this.push(o, null, 1, 0, left, o.rx - t.r, o.ry);
        if (right > 0) this.push(o, null, -1, 0, right, o.rx + t.r, o.ry);
        const key = Math.floor(x / cell) * 4096 + Math.floor(y / cell), b = grid.get(key); b ? b.push(o) : grid.set(key, [o]);
      }
    }
    for (const [key, b] of grid) for (const near of [0, 1, 4095, 4096, 4097]) {
      const o = near ? grid.get(key + near) : b; if (!o) continue;
      for (let i = 0; i < b.length; i++) for (let j = near ? 0 : i + 1; j < o.length; j++) this.meet(b[i], o[j]);
    }
    for (const t of T) { t.vx = cap((t.x - t.px) / dt, 3000) * .999 * this.drag; t.vy = cap((t.y - t.py) / dt, 3000) * .999 * this.drag; t.va = cap((t.a - t.pa) / dt, 12) * .995 * this.drag; }
  }

  meet(p, q) {
    const a = p.t, b = q.t; if (a === b) return;
    const dx = a.x + p.rx - b.x - q.rx, dy = a.y + p.ry - b.y - q.ry, reach = a.r + b.r, d2 = dx * dx + dy * dy; if (d2 >= reach * reach || d2 < .01) return;
    const d = Math.sqrt(d2), nx = dx / d, ny = dy / d; this.push(p, q, nx, ny, (reach - d) * .7, p.rx - nx * a.r, p.ry - ny * a.r, q.rx + nx * b.r, q.ry + ny * b.r);
  }

  // Move two things apart, turning them if they were hit off-centre, then let them rub a little.
  push(p, q, nx, ny, deep, ax, ay, bx, by) {
    const a = p.t, b = q?.t, go = (x, y, amount) => {
      const ca = ax * y - ay * x, wa = 1 / a.m + ca * ca / a.i, cb = b ? bx * y - by * x : 0, wb = b ? 1 / b.m + cb * cb / b.i : 0, f = amount / (wa + wb);
      a.x += x * f / a.m; a.y += y * f / a.m; a.a += ca * f / a.i; if (b) { b.x -= x * f / b.m; b.y -= y * f / b.m; b.a -= cb * f / b.i; }
    };
    go(nx, ny, deep);
    const mx = a.x - a.px - (a.a - a.pa) * ay - (b ? b.x - b.px - (b.a - b.pa) * by : 0), my = a.y - a.py + (a.a - a.pa) * ax - (b ? b.y - b.py + (b.a - b.pa) * bx : 0);
    go(-ny, nx, -cap(mx * -ny + my * nx, deep * .35 + .01));
  }

  draw() {
    const g = this.g, u = this.u; g.clearColor(...PAPER, 1); g.clear(g.COLOR_BUFFER_BIT); g.uniform2f(u.room, this.w, this.h); g.uniform1i(u.t, 0);
    let tex; const one = (t, real, x, y, see, line) => {
      if (y - t.h - t.w > this.h || see < .004) return;
      if (tex !== t.pic.tex) g.bindTexture(g.TEXTURE_2D, tex = t.pic.tex);
      const [ux, uy, uw, uh] = t.uv, hx = .5 / t.pic.w, hy = .5 / t.pic.h;
      g.uniform4f(u.at, x, y, t.w, t.h); g.uniform4f(u.uv, ux, uy, uw, uh); g.uniform4f(u.lim, ux + hx, uy + hy, ux + uw - hx, uy + uh - hy); g.uniform2f(u.px, 1.6 / t.pic.w, 1.6 / t.pic.h);
      g.uniform1f(u.turn, t.a); g.uniform1f(u.tone, t.tone); g.uniform1f(u.see, see); g.uniform1f(u.line, line); g.uniform1i(u.real, real); g.drawArrays(g.TRIANGLE_STRIP, 0, 4);
    };
    g.blendFunc(g.DST_COLOR, g.ZERO);
    for (const t of this.things) one(t, 0, t.x, t.y, .86 * this.dim * t.see, 0);
    for (const t of this.finds) one(t, 0, t.x + t.ghost * t.w * .055, t.y + t.ghost * t.h * .02, t.see * lerp(.9, .5, t.real), 0);
    g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA);
    for (const t of this.things) if (t.real > .004) one(t, 1, t.x, t.y, t.real, 1e6);
    for (const t of this.finds) if (t.real > .004 || t.scan) one(t, 1, t.x, t.y, t.see * (t.scan ? 1 : t.real), t.scan ? this.line : 1e6);
  }
}
