import { FILM, TIMING } from "./filmData";

// Port of promo/motion/workspace-journey/film.html. Every visual state is a
// function of the film time, so the homepage can drive it with the scroll
// position instead of a clock. seek(real, clock): real is the position in the
// film (seconds, reading holds included), clock is wall time for the effects
// that keep looping (caret, pulses, grid drift).
let instanceCount = 0;

export function createStory(stageEl, gridEl = null) {
  instanceCount += 1;
  const uid = `sfStory${instanceCount}`;

  // ---------- constants ----------
  // Reading holds: at film time h the film waits for extra seconds of real time (data/timing.js).
  // Animations keep their speed; only settled moments are held. Film time = real time minus the holds passed.
  const HOLDS = TIMING.holds, BASE = TIMING.base;
  const T_END = BASE + HOLDS.reduce((s, h) => s + h[1], 0), F = FILM;
  function filmTime(real) {
    let shift = 0;
    for (const [h, extra] of HOLDS) {
      if (real - shift <= h) break;
      if (real - shift < h + extra) return h;
      shift += extra;
    }
    return real - shift;
  }
  const C = { indigo: '#5D5FEF', teal: '#267E7A', amber: '#A57329', pink: '#E85DAF', navy: '#20283F', grey: '#6F7890',
              subtle: '#AAB1C2', line: '#DDE1EE', soft: '#F7F8FC', page: '#F4F6FD', green: '#159B70', red: '#D94F60',
              tealSoft: '#EAF4F3', amberSoft: '#F8F1E6', pinkSoft: '#FDE8F2', indigoSoft: '#ECECFD' };

  // ---------- math ----------
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, p) => a + (b - a) * p;
  const inv = (t, a, b) => clamp((t - a) / (b - a));
  const io = p => p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
  const out = p => 1 - Math.pow(1 - p, 3);
  const expo = p => p >= 1 ? 1 : 1 - Math.pow(2, -10 * p);
  // closed-form spring step response, 0 before t0, settles on 1
  function spr(dt, k = 170, d = 26) {
    if (dt <= 0) return 0;
    const w = Math.sqrt(k), z = d / (2 * w);
    if (z < 1) { const wd = w * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w * dt) * (Math.cos(wd * dt) + z * w / wd * Math.sin(wd * dt)); }
    return 1 - Math.exp(-w * dt) * (1 + w * dt);
  }
  const SNAP = [320, 30], BOX = [170, 26], HEAVY = [120, 24];
  const sp = (t, t0, s = BOX) => spr(t - t0, s[0], s[1]);
  function hex(h) { const n = parseInt(h.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function mix(a, b, p) { const x = hex(a), y = hex(b); return `rgb(${x.map((v, i) => Math.round(lerp(v, y[i], clamp(p)))).join(',')})`; }
  const eur = (v, d = 2) => '€' + v.toLocaleString('en-GB', { minimumFractionDigits: d, maximumFractionDigits: d });

  // ---------- DOM helpers ----------
  function el(parent, cls, css = '', html = '') {
    const e = document.createElement('div'); if (cls) e.className = cls; e.style.cssText = css; e.innerHTML = html; parent.appendChild(e); return e;
  }
  // Text writes only when the value changed: rewriting text forces a new layout.
  const setHTML = (e, v) => { if (e.sfsValue !== v) { e.sfsValue = v; e.innerHTML = v; } };
  const setText = (e, v) => { if (e.sfsValue !== v) { e.sfsValue = v; e.textContent = v; } };
  // masked text line: returns the inner span, which rises out of the mask
  function maskText(parent, x, y, html, css = '') {
    const m = el(parent, 'sfs-mask', `left:${x}px;top:${y}px;${css}`);
    const s = document.createElement('span'); s.innerHTML = html; m.appendChild(s); return s;
  }
  function rise(span, pin, pout = 0) {
    const y = (1 - pin) * 105 - pout * 105;
    span.style.transform = `translateY(${y}%)`;
    span.style.visibility = pin <= 0 || pout >= 1 ? 'hidden' : 'inherit';
  }
  const show = (e, o) => { e.style.opacity = clamp(o); e.style.visibility = o <= 0.001 ? 'hidden' : 'inherit'; };
  const svgNS = 'http://www.w3.org/2000/svg';
  function svg(parent, w, h, css = '') {
    const s = document.createElementNS(svgNS, 'svg'); s.setAttribute('width', w); s.setAttribute('height', h);
    s.setAttribute('viewBox', `0 0 ${w} ${h}`); s.style.cssText = 'position:absolute;overflow:visible;' + css; parent.appendChild(s); return s;
  }
  function sv(parent, tag, attrs) { const e = document.createElementNS(svgNS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); parent.appendChild(e); return e; }

  stageEl.textContent = '';
  const cam = el(stageEl, 'sfs-abs', 'left:0;top:0;width:1920px;height:1080px;transform-origin:0 0;z-index:2');
  const ui = el(stageEl, 'sfs-abs', 'inset:0;z-index:10;pointer-events:none');

  // ---------- hook ----------
  const hook = el(cam, 'sfs-abs', 'left:0;top:0;width:1920px;height:1080px;z-index:5');
  const hookWords = [['Got', C.navy], ['a', C.navy], ['trading', C.navy], ['idea?', C.indigo]];
  const hookSpans = []; let hx = 0;
  const hookRow = el(hook, 'sfs-abs', 'left:0;top:388px;width:1920px;height:130px;display:flex;justify-content:center;gap:26px');
  hookWords.forEach(([w, c]) => {
    const m = el(hookRow, '', 'position:relative;overflow:hidden;height:130px;padding:0 4px');
    const s = document.createElement('span'); s.textContent = w;
    s.style.cssText = `display:inline-block;font-size:104px;font-weight:800;letter-spacing:-.03em;line-height:130px;color:${c};transform-origin:0 100%`;
    m.appendChild(s); hookSpans.push(s);
  });

  // ---------- hero card (one shape system for the whole film) ----------
  const hero = el(cam, 'sfs-abs', 'overflow:hidden;z-index:4;box-shadow:0 30px 80px rgba(32,40,63,.10),0 4px 14px rgba(32,40,63,.05)');
  hero.classList.add('sfs-hero');
  const RECT = {
    block: [900, 590, 120, 120, 30],
    build: [310, 190, 1300, 700, 28],
    prev: [210, 160, 1500, 740, 28],
    bt: [310, 190, 1300, 700, 28],
    rev: [160, 140, 1600, 780, 28],
    auto: [440, 228, 1040, 624, 28],
    end: [900, 380, 120, 120, 30],
  };
  // [time, rect, spring]
  const HERO_KEYS = [[2.0, 'build', BOX], [8.0, 'prev', BOX], [12.0, 'bt', BOX], [16.0, 'rev', SNAP], [27.0, 'auto', BOX], [30.0, 'end', BOX]];
  function heroRect(t) {
    let r = RECT.block.slice();
    for (const [t0, key, s] of HERO_KEYS) { const p = sp(t, t0, s); if (p <= 0) break; r = r.map((v, i) => lerp(v, RECT[key][i], p)); }
    return r;
  }
  const layer = (w, h) => el(hero, 'sfs-abs', `left:0;top:0;width:${w}px;height:${h}px`);

  // ---------- 01 Build ----------
  const LB = layer(1300, 700);
  LB.insertAdjacentHTML('beforeend', `<div class="sfs-hdr"><i style="background:${C.indigo}">01</i><b>Create &amp; configure</b></div>
    <div class="sfs-sub">Define your logic and dataset.</div>`);
  el(LB, 'sfs-lab', 'left:52px;top:150px', 'Strategy title');
  const titleBox = el(LB, 'sfs-field', 'left:52px;top:180px;width:560px;height:70px');
  const titleTxt = el(titleBox, 'sfs-val', 'left:22px;top:17px;font-size:27px');
  el(LB, 'sfs-lab', 'left:52px;top:280px', 'Strategy principle');
  const PRIN = ['Mean Reversion', 'Trend Following', 'Pairs Trading'];
  const prinChips = []; let px = 52;
  PRIN.forEach((n, i) => { const w = [196, 206, 172][i]; prinChips.push(el(LB, 'sfs-chip', `left:${px}px;top:312px;width:${w}px;font-size:19px`, n)); px += w + 12; });
  el(LB, 'sfs-lab', 'left:680px;top:150px', 'Market');
  const mkBox = el(LB, 'sfs-field', 'left:680px;top:180px;width:270px;height:70px');
  const mkTxt = el(mkBox, 'sfs-val', 'left:22px;top:17px', 'SOL/EUR');
  el(LB, 'sfs-lab', 'left:974px;top:150px', 'Candle timeframe');
  const tfBox = el(LB, 'sfs-field', 'left:974px;top:180px;width:274px;height:70px');
  const tfTxt = el(tfBox, 'sfs-val', 'left:22px;top:17px', '4 hours');
  el(LB, 'sfs-lab', 'left:680px;top:280px', 'Data range &amp; split');
  const rangeTxt = el(LB, 'sfs-val', 'left:680px;top:312px;font-size:22px;color:#20283F', 'From 1 Jan 2024');
  const slider = el(LB, 'sfs-abs', 'left:680px;top:362px;width:568px;height:10px;border-radius:5px;background:#E6E9F3');
  const sliderFill = el(slider, 'sfs-abs', `left:0;top:0;height:10px;border-radius:5px;background:${C.indigo}`);
  const knob = el(slider, 'sfs-abs', `top:-9px;width:28px;height:28px;border-radius:50%;background:#fff;border:3px solid ${C.indigo};box-shadow:0 2px 6px rgba(32,40,63,.15)`);
  const splitTxt = el(LB, 'sfs-lab', 'left:680px;top:386px;font-size:17px');
  el(LB, 'sfs-lab', 'left:52px;top:410px', 'Features');
  const feat = [
    { name: 'Moving average crossover', detail: 'Short 50 · Long 200', x: 52 },
    { name: 'Stop-loss', detail: 'Close the trade at −8%', x: 660 },
  ].map(f => {
    const c = el(LB, 'sfs-card', `left:${f.x}px;top:444px;width:588px;height:120px;border-left:6px solid ${C.indigo}`);
    el(c, '', 'position:absolute;left:26px;top:22px;font-size:25px;font-weight:800', f.name);
    el(c, '', `position:absolute;left:26px;top:64px;font-size:20px;font-weight:600;color:${C.grey}`, f.detail);
    el(c, '', `position:absolute;right:22px;top:22px;padding:4px 12px;border-radius:999px;background:${C.indigoSoft};color:${C.indigo};font-size:15px;font-weight:800`, 'Trend Following');
    return c;
  });
  const applyBtn = el(LB, 'sfs-abs', `left:1068px;top:600px;width:180px;height:60px;border-radius:14px;background:${C.indigo};color:#fff;font-size:22px;font-weight:800;display:flex;align-items:center;justify-content:center`, 'Apply');

  // ---------- 02 Preview ----------
  const LP = layer(1500, 740);
  LP.insertAdjacentHTML('beforeend', `<div class="sfs-hdr"><i style="background:${C.teal}">02</i><b>Preview signals</b></div>
    <div class="sfs-sub">SOL/EUR · 4h candles · 11 Jul to 13 Aug 2024 · real market data</div>`);
  const PV = F.preview, PC = PV.candles;
  const CX0 = 70, CX1 = 1430, CY0 = 170, CY1 = 670, PMIN = 96, PMAX = 184;
  const cw = (CX1 - CX0) / PC.length;
  const px_ = i => CX0 + (i + .5) * cw, py = v => lerp(CY1, CY0, (v - PMIN) / (PMAX - PMIN));
  const chartSvg = svg(LP, 1500, 740, 'left:0;top:0');
  const defs = sv(chartSvg, 'defs', {});
  const clipP = sv(sv(defs, 'clipPath', { id: `${uid}clipC` }), 'rect', { x: 0, y: 0, width: 0, height: 740 });
  const clipM = sv(sv(defs, 'clipPath', { id: `${uid}clipM` }), 'rect', { x: 0, y: 0, width: 0, height: 740 });
  [100, 120, 140, 160, 180].forEach(v => {
    sv(chartSvg, 'line', { x1: CX0, x2: CX1, y1: py(v), y2: py(v), stroke: '#EEF0F6', 'stroke-width': 1.5 });
    const tx = sv(chartSvg, 'text', { x: CX1 + 14, y: py(v) + 6, fill: C.subtle, 'font-size': 16, 'font-weight': 600, 'font-family': 'Manrope' }); tx.textContent = '€' + v;
  });
  const gC = sv(chartSvg, 'g', { 'clip-path': `url(#${uid}clipC)` });
  PC.forEach(([o, h, l, c], i) => {
    const up = c >= o, col = up ? '#9FD9C4' : '#F2B8C0', x = px_(i);
    sv(gC, 'line', { x1: x, x2: x, y1: py(h), y2: py(l), stroke: col, 'stroke-width': 1.4 });
    const y0 = py(Math.max(o, c)), y1 = py(Math.min(o, c));
    sv(gC, 'rect', { x: x - cw * .32, y: y0, width: cw * .64, height: Math.max(1.2, y1 - y0), fill: col, rx: .8 });
  });
  const linePath = arr => arr.map((v, i) => (i ? 'L' : 'M') + px_(i).toFixed(1) + ' ' + py(v).toFixed(1)).join(' ');
  const gM = sv(chartSvg, 'g', { 'clip-path': `url(#${uid}clipM)` });
  sv(gM, 'path', { d: linePath(PV.ma200), fill: 'none', stroke: C.navy, 'stroke-width': 3.2, 'stroke-linejoin': 'round' });
  sv(gM, 'path', { d: linePath(PV.ma50), fill: 'none', stroke: C.indigo, 'stroke-width': 3.2, 'stroke-linejoin': 'round' });
  const legend = el(LP, 'sfs-abs', 'right:70px;top:52px;display:flex;gap:26px;font-size:18px;font-weight:700;color:#6F7890',
    `<span><b style="display:inline-block;width:26px;height:4px;border-radius:2px;background:${C.indigo};vertical-align:middle;margin-right:8px"></b>MA 50</span>
     <span><b style="display:inline-block;width:26px;height:4px;border-radius:2px;background:${C.navy};vertical-align:middle;margin-right:8px"></b>MA 200</span>`);
  // markers: [time, candle, price, colour, tag, tag above?]
  const tr = PV.trades, find = (a, r) => tr.find(x => x.action === a && (!r || x.reason === r));
  const goldI = PV.cross.find(c => c.kind === 'golden').i, deathI = PV.cross.find(c => c.kind === 'death').i;
  const longT = find('long'), shortT = find('short');
  const stops = tr.filter(x => x.action === 'exit' && x.reason === 'stop_loss');
  const MARK = [
    { t: 9.5, i: longT.i, v: longT.price, col: C.green, tag: 'Golden cross: long', dy: -78 },
    { t: 10.3, i: stops[0].i, v: stops[0].price, col: C.red, tag: 'Stop-loss 8%', dy: 62 },
    { t: 11.0, i: shortT.i, v: shortT.price, col: C.red, tag: 'Death cross: short', dy: -96, ax: 82 },
    { t: 11.5, i: stops[1].i, v: stops[1].price, col: C.red, tag: 'Stop-loss 8%', dy: -84 },
  ].map(m => {
    const x = px_(m.i), y = py(m.v);
    const ring = el(LP, 'sfs-abs', `left:${x - 13}px;top:${y - 13}px;width:26px;height:26px;border-radius:50%;background:#fff;border:5px solid ${m.col};z-index:3`);
    const stem = el(LP, 'sfs-abs', `left:${x - 1}px;top:${m.dy < 0 ? y + m.dy + 20 : y + 13}px;width:2px;height:${Math.abs(m.dy) - 33}px;background:${m.col};transform-origin:50% ${m.dy < 0 ? '100%' : '0'};z-index:2`);
    const tag = el(LP, 'sfs-tag', `left:${x}px;top:${y + m.dy - (m.dy < 0 ? 22 : -2)}px;background:${m.col};z-index:4`, m.tag);
    return { ...m, ring, stem, tag };
  });

  // ---------- 03 Backtest ----------
  const LT = layer(1300, 700);
  LT.insertAdjacentHTML('beforeend', `<div class="sfs-hdr"><i style="background:${C.amber}">03</i><b>Run backtest</b></div>
    <div class="sfs-sub">Test the strategy on history, with real trading costs.</div>`);
  const BTF = [['Starting capital', '€10,000'], ['Position size', '50% per trade'], ['Taker fee', '0.8%'], ['Slippage', '0.05%']];
  const btCards = BTF.map(([l, v], i) => {
    const c = el(LT, 'sfs-card', `left:${52 + i * 302}px;top:160px;width:286px;height:126px;background:${C.soft}`);
    el(c, 'sfs-lab', 'left:24px;top:22px', l); el(c, 'sfs-val', 'left:24px;top:56px;font-size:32px;font-weight:800', v);
    return c;
  });
  el(LT, 'sfs-lab', 'left:52px;top:330px', 'Data split');
  const splitBar = el(LT, 'sfs-abs', 'left:52px;top:366px;width:1196px;height:16px;border-radius:8px;overflow:hidden;background:#EEF0F6');
  const sbIn = el(splitBar, 'sfs-abs', `left:0;top:0;height:16px;background:${C.amber}`);
  const sbOut = el(splitBar, 'sfs-abs', `left:837px;top:0;height:16px;background:${C.pink}`);
  const sbL1 = el(LT, 'sfs-abs', 'left:52px;top:398px;font-size:19px;font-weight:700;color:#6F7890;white-space:nowrap',
    `<b style="color:${C.amber}">In-sample 70%</b> · 1 Jan 2024 to 3 Dec 2025`);
  const sbL2 = el(LT, 'sfs-abs', 'right:52px;top:398px;font-size:19px;font-weight:700;color:#6F7890;white-space:nowrap',
    `<b style="color:${C.pink}">Out-of-sample 30%</b> · to 30 Sep 2026`);
  const runBtn = el(LT, 'sfs-abs', `left:988px;top:590px;width:260px;height:64px;border-radius:14px;background:${C.amber};color:#fff;font-size:23px;font-weight:800;display:flex;align-items:center;justify-content:center`, 'Run backtest');
  const prog = el(LT, 'sfs-abs', 'left:52px;top:612px;width:900px;height:20px;border-radius:10px;background:#EEF0F6;overflow:hidden');
  const progFill = el(prog, 'sfs-abs', `left:0;top:0;height:20px;border-radius:10px;background:${C.amber}`);
  const progTxt = el(LT, 'sfs-lab', 'left:52px;top:574px;font-size:18px', 'Running backtest on 6,021 candles');

  // ---------- 04 Review ----------
  const LR = layer(1600, 780);
  LR.insertAdjacentHTML('beforeend', `<div class="sfs-hdr"><i style="background:${C.pink}">04</i><b>Review &amp; refine</b></div>
    <div class="sfs-sub">Backtest · SOL/EUR 4h · 1 Jan 2024 to 30 Sep 2026 · after fees</div>`);
  const MET = [
    { l: 'Total net profit', v: F.net, f: v => '+' + eur(v), col: C.green },
    { l: 'Max drawdown', v: F.maxDD, f: v => '−' + v.toFixed(2) + '%', col: C.red },
    { l: 'Profit factor', v: F.pf, f: v => v.toFixed(2), col: C.navy },
    { l: 'Trades', v: F.trades, f: v => Math.round(v).toString(), col: C.navy },
  ].map((m, i) => {
    const c = el(LR, 'sfs-card', `left:${52 + i * 378}px;top:140px;width:358px;height:124px`);
    el(c, 'sfs-lab', 'left:24px;top:20px', m.l);
    const ve = el(c, 'sfs-val', `left:24px;top:52px;font-size:38px;font-weight:800;color:${m.col};font-variant-numeric:tabular-nums`);
    return { ...m, c, ve, t: 18.7 + i * 0.4 };
  });
  const EX0 = 70, EX1 = 1290, EY0 = 320, EY1 = 690;
  const EQ = F.equity, EMIN = 8600, EMAX = 16600;
  const ex = i => lerp(EX0, EX1, i / (EQ.length - 1)), ey = v => lerp(EY1, EY0, (v - EMIN) / (EMAX - EMIN));
  const eqSvg = svg(LR, 1600, 780, 'left:0;top:0');
  const edefs = sv(eqSvg, 'defs', {});
  const clipE = sv(sv(edefs, 'clipPath', { id: `${uid}clipE` }), 'rect', { x: 0, y: 0, width: 0, height: 780 });
  const grad = sv(edefs, 'linearGradient', { id: `${uid}gArea`, x1: 0, x2: 0, y1: 0, y2: 1 });
  sv(grad, 'stop', { offset: 0, 'stop-color': C.amber, 'stop-opacity': .16 }); sv(grad, 'stop', { offset: 1, 'stop-color': C.amber, 'stop-opacity': 0 });
  const grad2 = sv(edefs, 'linearGradient', { id: `${uid}gArea2`, x1: 0, x2: 0, y1: 0, y2: 1 });
  sv(grad2, 'stop', { offset: 0, 'stop-color': C.pink, 'stop-opacity': .18 }); sv(grad2, 'stop', { offset: 1, 'stop-color': C.pink, 'stop-opacity': 0 });
  [10000, 12000, 14000, 16000].forEach(v => {
    sv(eqSvg, 'line', { x1: EX0, x2: EX1, y1: ey(v), y2: ey(v), stroke: v === 10000 ? '#D5DAEA' : '#EEF0F6', 'stroke-width': 1.5, 'stroke-dasharray': v === 10000 ? '6 6' : '' });
    const tx = sv(eqSvg, 'text', { x: EX0 - 12, y: ey(v) + 6, fill: C.subtle, 'font-size': 16, 'font-weight': 600, 'font-family': 'Manrope', 'text-anchor': 'end' });
    tx.textContent = '€' + (v / 1000) + 'k';
  });
  [['Jan 2024', 0], ['Jan 2025', 366], ['Jan 2026', 731]].forEach(([s, d]) => {
    const x = lerp(EX0, EX1, d / 1003);
    const tx = sv(eqSvg, 'text', { x, y: EY1 + 30, fill: C.subtle, 'font-size': 16, 'font-weight': 600, 'font-family': 'Manrope' }); tx.textContent = s;
  });
  const S = F.split;
  const pts = (a, b) => EQ.slice(a, b + 1).map((v, k) => (k ? 'L' : 'M') + ex(a + k).toFixed(1) + ' ' + ey(v).toFixed(1)).join(' ');
  const area = (a, b, id) => pts(a, b) + ` L${ex(b).toFixed(1)} ${EY1} L${ex(a).toFixed(1)} ${EY1} Z`;
  const gE = sv(eqSvg, 'g', { 'clip-path': `url(#${uid}clipE)` });
  sv(gE, 'path', { d: area(0, S, 'a'), fill: `url(#${uid}gArea)` });
  sv(gE, 'path', { d: area(S, EQ.length - 1, 'b'), fill: `url(#${uid}gArea2)` });
  sv(gE, 'path', { d: pts(0, S), fill: 'none', stroke: C.amber, 'stroke-width': 3.4, 'stroke-linejoin': 'round' });
  sv(gE, 'path', { d: pts(S, EQ.length - 1), fill: 'none', stroke: C.pink, 'stroke-width': 3.4, 'stroke-linejoin': 'round' });
  const splitLine = sv(eqSvg, 'line', { x1: ex(S), x2: ex(S), y1: EY0 - 10, y2: EY1, stroke: C.pink, 'stroke-width': 2, 'stroke-dasharray': '5 6' });
  const splitLab = el(LR, 'sfs-abs', `left:${ex(S) + 12}px;top:${EY0 - 14}px;font-size:17px;font-weight:800;color:${C.pink};white-space:nowrap`, 'Out-of-sample');
  const inLab = el(LR, 'sfs-abs', `left:${EX0 + 12}px;top:${EY0 - 14}px;font-size:17px;font-weight:800;color:${C.amber};white-space:nowrap`, 'In-sample');
  // out-of-sample callout
  const lastX = ex(EQ.length - 1), lastY = ey(EQ[EQ.length - 1]);
  const oos = el(LR, 'sfs-card', `left:${ex(S) + 36}px;top:${EY1 - 150}px;width:330px;height:118px;z-index:5;box-shadow:0 12px 30px rgba(32,40,63,.10);border-color:${C.pink}`);
  el(oos, 'sfs-lab', 'left:20px;top:16px;color:#E85DAF;font-weight:800', 'Out-of-sample');
  const oosV = el(oos, 'sfs-val', `left:20px;top:44px;font-size:34px;font-weight:800;color:${C.green}`, '+' + F.oosPct.toFixed(1) + '%');
  el(oos, '', `position:absolute;left:128px;top:54px;font-size:18px;font-weight:700;color:${C.grey};white-space:nowrap`, `while SOL fell ${Math.abs(F.solOosPct).toFixed(1)}%`);
  const feeLine = el(LR, 'sfs-abs', `left:${ex(S) + 40}px;top:${EY1 - 24}px;font-size:16px;font-weight:700;color:${C.grey};white-space:nowrap;z-index:5`, `Net result after ${eur(F.fees)} in fees`);
  // paper trading: the dashed live line after the last point
  const liveSvg = svg(LR, 1600, 780, 'left:0;top:0');
  const LIVE = [];
  for (let k = 0; k <= 40; k++) { const x = lastX + k * 6; LIVE.push([x, lastY - 6 * Math.sin(k * .45) - k * .35 + 4 * Math.sin(k * .17)]); }
  const livePath = sv(liveSvg, 'path', { d: LIVE.map((p, k) => (k ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' '), fill: 'none', stroke: C.navy, 'stroke-width': 3.2, 'stroke-dasharray': '8 8' });
  const liveClip = sv(sv(sv(liveSvg, 'defs', {}), 'clipPath', { id: `${uid}clipL` }), 'rect', { x: lastX, y: 0, width: 0, height: 780 });
  livePath.setAttribute('clip-path', `url(#${uid}clipL)`);
  const liveDot = el(LR, 'sfs-abs', `width:18px;height:18px;border-radius:50%;background:${C.navy};z-index:6`);
  const liveHalo = el(LR, 'sfs-abs', `width:18px;height:18px;border-radius:50%;border:3px solid ${C.navy};z-index:6`);
  const liveTag = el(LR, 'sfs-tag', `background:${C.navy};z-index:6`, 'Paper trading · live prices');

  // ---------- Automated ----------
  const LA = layer(800, 480);
  LA.insertAdjacentHTML('beforeend', `<div class="sfs-hdr" style="left:44px;top:36px"><i style="background:${C.navy}"><svg width="16" height="18" viewBox="0 0 16 18"><path d="M2 1 L15 9 L2 17 Z" fill="#fff"/></svg></i><b>Automated Trading</b></div>`);
  const rowK = el(LA, 'sfs-card', 'left:44px;top:130px;width:712px;height:110px;background:#F7F8FC');
  el(rowK, '', 'position:absolute;left:26px;top:20px;font-size:25px;font-weight:800', 'Kraken account');
  const kState = el(rowK, '', `position:absolute;left:26px;top:60px;font-size:19px;font-weight:700;color:${C.grey}`);
  const tog = el(rowK, 'sfs-abs', 'right:26px;top:31px;width:92px;height:48px;border-radius:24px;background:#D5DAEA');
  const togK = el(tog, 'sfs-abs', 'top:5px;left:5px;width:38px;height:38px;border-radius:50%;background:#fff;box-shadow:0 2px 6px rgba(32,40,63,.2)');
  const rowS = el(LA, 'sfs-card', 'left:44px;top:262px;width:712px;height:110px;background:#F7F8FC');
  el(rowS, '', 'position:absolute;left:26px;top:20px;font-size:25px;font-weight:800', 'SOL/EUR Golden Cross');
  el(rowS, '', `position:absolute;left:26px;top:60px;font-size:19px;font-weight:700;color:${C.grey}`, 'Live session · 4h');
  const runPill = el(rowS, 'sfs-abs', `right:26px;top:33px;height:44px;padding:0 20px 0 42px;border-radius:22px;background:${C.tealSoft};color:${C.teal};font-size:19px;font-weight:800;display:flex;align-items:center`, 'Running');
  const runDot = el(runPill, 'sfs-abs', `left:18px;top:15px;width:14px;height:14px;border-radius:50%;background:${C.teal}`);
  const illu = el(LA, 'sfs-abs', `left:44px;top:400px;font-size:16px;font-weight:700;color:${C.subtle}`, 'Illustration. No real account shown.');

  // ---------- end logo ----------
  const endG = el(cam, 'sfs-abs', 'left:0;top:0;width:1920px;height:1080px;z-index:6');
  const logoF = el(endG, 'sfs-abs', `left:0;top:0;font-size:150px;font-weight:800;color:${C.indigo};line-height:1;transform-origin:50% 60%`, 'F');
  const logoWordM = el(endG, 'sfs-mask', 'left:0;top:0;height:130px');
  const logoWord = document.createElement('span');
  logoWord.style.cssText = `font-size:112px;font-weight:500;letter-spacing:-.02em;color:${C.navy};line-height:130px`; logoWord.textContent = 'STRATFORGE';
  logoWordM.appendChild(logoWord);
  const tagline = maskText(endG, 0, 0, 'Start building your first strategy', `font-size:40px;font-weight:700;color:${C.grey};height:56px;line-height:56px`);
  tagline.parentNode.classList.add('sfs-tagline');
  const disclaimer = el(endG, 'sfs-abs', `left:0;top:968px;width:1920px;text-align:center;font-size:20px;font-weight:600;color:${C.subtle}`,
    'Backtest results. Not financial advice. Past performance is no guarantee of future results.');

  // ---------- UI overlays (outside the camera) ----------
  const pill = el(ui, 'sfs-abs', 'left:110px;top:78px;height:56px;border-radius:28px;display:flex;align-items:center;padding:0 26px 0 12px;gap:14px;box-shadow:0 8px 24px rgba(32,40,63,.12)');
  pill.classList.add('sfs-pill');
  const pillNum = el(pill, '', 'height:36px;min-width:36px;border-radius:18px;background:rgba(255,255,255,.22);color:#fff;font-size:17px;font-weight:800;display:flex;align-items:center;justify-content:center;padding:0 8px');
  const pillLabM = el(pill, '', 'position:relative;overflow:hidden;height:56px;white-space:nowrap');
  const pillLab = document.createElement('span');
  pillLab.style.cssText = 'display:inline-block;color:#fff;font-size:22px;font-weight:800;letter-spacing:.01em;line-height:56px'; pillLabM.appendChild(pillLab);
  const STEPS = [
    { t: 2.0, n: '01', l: 'Build', c: C.indigo, cap: 'Build a strategy from ready-made features. No code.' },
    { t: 8.0, n: '02', l: 'Preview', c: C.teal, cap: 'See every signal on real market data before you test it.' },
    { t: 12.0, n: '03', l: 'Backtest', c: C.amber, cap: 'Backtest with real fees, slippage and spread.' },
    { t: 16.0, n: '04', l: 'Review & refine', c: C.pink, cap: 'Check the result, including the period it never saw.' },
    { t: 24.0, n: '', l: 'Paper Trading', c: C.navy, cap: 'Test it live, without real money.' },
    { t: 27.0, n: '', l: 'Automated Trading', c: C.navy, cap: 'Automate it when you are ready.' },
  ];
  const caps = STEPS.map(s => maskText(ui, 110, 966, s.cap, 'font-size:34px;font-weight:700;color:#20283F;height:48px;line-height:48px'));

  // cursor
  const cursor = el(ui, 'sfs-abs', 'left:0;top:0;width:34px;height:46px;z-index:30;transform-origin:0 0',
    '<svg width="34" height="46" viewBox="0 0 28 40" style="overflow:visible"><path d="M2 2 L2 31 L9.5 24 L14.5 36 L19 34 L14 22.5 L24 22.5 Z" fill="#20283F" stroke="#fff" stroke-width="2" stroke-linejoin="round"/></svg>');

  // ---------- camera ----------
  // [time, zoom, cx, cy]: eased segments, zoom in log space
  const CAM = [[0, 1, 960, 540], [2.0, 1, 960, 540], [7.9, 1.03, 960, 540], [8.0, 1, 960, 540], [11.9, 1.03, 960, 540], [12.0, 1, 960, 540],
               [16.0, 1, 960, 540], [21.3, 1.0, 960, 540], [22.4, 1.45, 1300, 700], [23.9, 1.47, 1310, 700], [25.0, 1.47, 1420, 700],
               [26.3, 1.49, 1435, 700], [27.2, 1, 960, 540], [32, 1.03, 960, 520]];
  // hard resets (8.0, 12.0) happen under the hero morph; the drift is slow enough that no jump is visible
  function camAt(t) {
    let k = 0; while (k < CAM.length - 2 && t >= CAM[k + 1][0]) k++;
    const a = CAM[k], b = CAM[k + 1], p = io(inv(t, a[0], b[0]));
    const z = Math.exp(lerp(Math.log(a[1]), Math.log(b[1]), p));
    return [z, lerp(a[2], b[2], p), lerp(a[3], b[3], p)];
  }
  function punch(t) {
    let s = 0;
    for (let b = 16; b < 21; b += 2) if (t >= b) s += 0.012 * Math.exp(-(t - b) * 5);
    return s;
  }

  // ---------- seek ----------
  function seek(real, clock = 0) {
    real = clamp(real, 0, T_END);
    const t = filmTime(real);
    // background drift
    if (gridEl) gridEl.style.backgroundPosition = `${(-clock * 6) % 40}px ${(-clock * 3) % 40}px`;
    const [z0, cx, cy] = camAt(t), z = z0 * (1 + punch(t));
    cam.style.transform = `translate(${960 - cx * z}px, ${540 - cy * z}px) scale(${z})`;

    // hook words
    hookSpans.forEach((s, i) => {
      const pin = sp(t, 0.15 + i * 0.12, SNAP), pout = io(inv(t, 1.75 + i * 0.04, 2.15 + i * 0.04));
      s.style.transform = `translateY(${(1 - pin) * 110 - pout * 110}%) rotate(${(1 - pin) * 4}deg)`;
    });
    show(hook, t < 2.6 ? 1 : 0);

    // hero rect
    const [x, y, w, h, r] = heroRect(t);
    const blockIn = sp(t, 1.0, SNAP);
    const endShrink = inv(t, 30.25, 30.6);
    const sc = t < 2 ? blockIn : 1 - io(endShrink);
    Object.assign(hero.style, { left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px', borderRadius: r + 'px',
      transform: `scale(${sc})`, background: t < 29.5 ? mix(C.indigo, '#ffffff', inv(t, 2.0, 2.35)) : mix('#ffffff', C.indigo, inv(t, 30.0, 30.3)) });
    show(hero, t < 0.95 || endShrink >= 1 ? 0 : 1);

    // layers: fade in after the morph starts, out before the next one
    const vis = (a, b) => clamp(Math.min(inv(t, a, a + 0.3), 1 - inv(t, b - 0.2, b)));
    show(LB, vis(2.2, 8.0)); show(LP, vis(8.05, 12.0)); show(LT, vis(12.05, 16.0)); show(LR, vis(16.02, 27.0)); show(LA, vis(27.25, 30.0));
    const lift = (L, a) => { L.style.transform = `translateY(${(1 - sp(t, a, BOX)) * 24}px)`; };
    lift(LB, 2.15); lift(LP, 8.0); lift(LT, 12.0); lift(LR, 16.0); lift(LA, 27.2);
    LA.style.transformOrigin = '0 0'; LA.style.transform += ' scale(1.3)';

    // ----- build -----
    const TITLE = 'SOL/EUR Golden Cross';
    const n = Math.floor(clamp((t - 2.5) / 0.9) * TITLE.length);
    const caret = t > 2.4 && t < 3.9 && (Math.floor(clock * 3) % 2 === 0 || (t > 2.5 && t < 3.4));
    setHTML(titleTxt, TITLE.slice(0, n) + (caret ? `<span style="display:inline-block;width:2px;height:30px;background:${C.indigo};vertical-align:-5px;margin-left:2px"></span>` : ''));
    titleBox.style.borderColor = t > 2.4 && t < 3.6 ? C.indigo : C.line;
    prinChips.forEach((c, i) => {
      const p = sp(t, 3.45 + i * 0.1, SNAP);
      c.style.transform = `translateY(${(1 - p) * 18}px)`; show(c, p * 1.2);
      const sel = i === 1 ? sp(t, 4.0, SNAP) : 0;
      c.style.background = mix('#ffffff', C.indigo, sel); c.style.color = mix(C.grey, '#ffffff', sel); c.style.borderColor = mix(C.line, C.indigo, sel);
      if (i === 1) c.style.transform += ` scale(${1 + 0.06 * Math.sin(Math.PI * clamp((t - 4.0) / 0.3))})`;
    });
    [[mkBox, 4.5], [tfBox, 5.0]].forEach(([b, a]) => {
      const p = sp(t, a, SNAP); b.firstChild.style.transform = `translateY(${(1 - p) * 30}px)`; show(b.firstChild, p * 1.3);
      b.style.borderColor = mix(C.line, C.indigo, Math.sin(Math.PI * clamp((t - a) / 0.6)));
    });
    show(rangeTxt, sp(t, 5.3, SNAP) * 1.2);
    const sl = lerp(0.5, 0.7, sp(t, 5.45, BOX));
    sliderFill.style.width = (sl * 568) + 'px'; knob.style.left = (sl * 568 - 14) + 'px';
    setHTML(splitTxt, `In-sample ${Math.round(sl * 100)}% · Out-of-sample ${100 - Math.round(sl * 100)}%`);
    feat.forEach((c, i) => {
      const p = sp(t, 6.0 + i * 0.5, SNAP);
      c.style.transform = `translateY(${(1 - p) * -40}px)`; show(c, clamp(p * 1.4));
    });
    const press = Math.sin(Math.PI * clamp((t - 7.5) / 0.18));
    applyBtn.style.transform = `scale(${1 - 0.05 * press})`;
    applyBtn.style.background = mix(C.indigo, '#3F41C9', press);

    // ----- preview -----
    clipP.setAttribute('width', CX0 + (CX1 - CX0) * io(inv(t, 8.35, 9.3)));
    clipM.setAttribute('width', CX0 + (CX1 - CX0) * io(inv(t, 8.75, 9.6)) + 2);
    show(legend, inv(t, 8.8, 9.2));
    MARK.forEach(m => {
      const p = sp(t, m.t, SNAP), q = sp(t, m.t + 0.12, SNAP);
      m.ring.style.transform = `scale(${p})`; show(m.ring, p > 0 ? 1 : 0);
      m.stem.style.transform = `scaleY(${q})`; show(m.stem, q > 0 ? 1 : 0);
      m.tag.style.transform = `translate(-${m.ax || 50}%, ${(1 - q) * (m.dy < 0 ? 14 : -14)}px) scale(${0.9 + 0.1 * q})`; m.tag.style.transformOrigin = `${m.ax || 50}% 50%`; show(m.tag, q * 1.3);
    });

    // ----- backtest -----
    btCards.forEach((c, i) => { const p = sp(t, 12.5 + i * 0.45, SNAP); c.style.transform = `translateY(${(1 - p) * 40}px)`; show(c, p * 1.3); });
    const sb = io(inv(t, 14.35, 14.85));
    sbIn.style.width = (837 * sb) + 'px'; sbOut.style.width = (359 * io(inv(t, 14.6, 14.95))) + 'px';
    show(sbL1, inv(t, 14.5, 14.8)); show(sbL2, inv(t, 14.7, 15.0));
    const rp = Math.sin(Math.PI * clamp((t - 15.0) / 0.18));
    runBtn.style.transform = `scale(${1 - 0.05 * rp})`;
    setText(runBtn, t >= 15.05 ? 'Running…' : 'Run backtest');
    runBtn.style.background = mix(C.amber, '#8A5E1F', rp);
    show(prog, inv(t, 15.0, 15.15)); show(progTxt, inv(t, 15.05, 15.25));
    progFill.style.width = (900 * expo(inv(t, 15.05, 15.98))) + 'px';

    // ----- review -----
    clipE.setAttribute('width', EX0 - 4 + (EX1 - EX0 + 8) * io(inv(t, 16.1, 18.6)));
    const sv_ = inv(t, 17.4, 17.7);
    splitLine.style.opacity = sv_; show(splitLab, sv_); show(inLab, inv(t, 16.4, 16.7));
    MET.forEach(m => {
      const p = sp(t, m.t, SNAP), cnt = spr(t - m.t, ...HEAVY);
      m.c.style.transform = `translateY(${(1 - p) * 30}px)`; show(m.c, Math.min(p * 1.3, 1 - inv(t, 21.3, 21.8)));
      setText(m.ve, m.f(m.v * clamp(cnt, 0, 1)));
    });
    const op = sp(t, 22.2, SNAP);
    oos.style.transform = `translateY(${(1 - op) * 24}px)`;
    // paper trading
    const lp = io(inv(t, 24.2, 26.6));
    liveClip.setAttribute('width', 240 * lp + 2);
    const li = Math.min(LIVE.length - 1, Math.floor(lp * (LIVE.length - 1)));
    const [lx, ly] = LIVE[li];
    liveDot.style.left = (lx - 9) + 'px'; liveDot.style.top = (ly - 9) + 'px'; show(liveDot, inv(t, 24.1, 24.3));
    const ph = ((clock - 24.1) % 1.0 + 1) % 1.0;
    liveHalo.style.left = (lx - 9) + 'px'; liveHalo.style.top = (ly - 9) + 'px';
    liveHalo.style.transform = `scale(${1 + ph * 1.6})`; show(liveHalo, t > 24.1 ? (1 - ph) * 0.6 : 0);
    liveTag.style.left = (lx - 10) + 'px'; liveTag.style.top = (ly - 62) + 'px';
    liveTag.style.transform = `translate(-100%, ${(1 - sp(t, 24.5, SNAP)) * 12}px)`; show(liveTag, sp(t, 24.5, SNAP) * 1.3);
    show(oos, t < 24.0 ? op * 1.3 : 1 - inv(t, 24.0, 24.3));
    show(feeLine, t < 24.0 ? inv(t, 23.2, 23.5) : 1 - inv(t, 24.0, 24.3));

    // ----- automated -----
    show(kState, 1); setText(kState, t >= 28.0 ? 'Linked' : 'Not linked');
    const tg = sp(t, 28.0, SNAP);
    togK.style.left = (5 + 44 * tg) + 'px'; tog.style.background = mix('#D5DAEA', C.teal, tg);
    const rs = sp(t, 28.6, SNAP); runPill.style.transform = `scale(${0.8 + 0.2 * rs})`; show(runPill, rs * 1.3);
    runDot.style.opacity = 0.55 + 0.45 * Math.cos((clock - 28.6) * Math.PI * 2);
    show(illu, inv(t, 27.6, 27.9));
    show(rowS, sp(t, 27.55, SNAP) * 1.3); rowS.style.transform = `translateY(${(1 - sp(t, 27.55, SNAP)) * 24}px)`;

    // ----- end -----
    const fIn = sp(t, 30.45, HEAVY);
    const lw = 860, lx0 = 960 - lw / 2;
    logoF.style.left = lx0 + 'px'; logoF.style.top = '400px';
    logoF.style.transform = `scale(${fIn})`; show(logoF, t >= 30.45 ? 1 : 0);
    logoWordM.style.left = (lx0 + 120) + 'px'; logoWordM.style.top = '414px';
    rise(logoWord, sp(t, 30.65, SNAP));
    tagline.parentNode.style.left = '0'; tagline.parentNode.style.width = '1920px'; tagline.parentNode.style.textAlign = 'center'; tagline.parentNode.style.top = '590px';
    rise(tagline, sp(t, 30.9, SNAP));
    show(disclaimer, inv(t, 31.0, 31.3));
    show(endG, t > 30.3 ? 1 : 0);

    // ----- pill + captions -----
    let si = -1; STEPS.forEach((s, i) => { if (t >= s.t) si = i; });
    show(pill, Math.min(inv(t, 2.0, 2.3), 1 - inv(t, 29.8, 30.1)));
    if (si >= 0) {
      const s = STEPS[si], prev = STEPS[Math.max(0, si - 1)], cp = inv(t, s.t, s.t + 0.35);
      pill.style.background = mix(prev.c, s.c, si === 0 ? 1 : cp);
      setText(pillNum, s.n || '•'); setText(pillLab, s.l);
      rise(pillLab, sp(t, s.t, SNAP));
      pill.style.transform = `translateY(${(1 - sp(t, 2.0, SNAP)) * -20}px)`;
    }
    caps.forEach((c, i) => {
      const s = STEPS[i], end = i < STEPS.length - 1 ? STEPS[i + 1].t : 30.0;
      rise(c, sp(t, s.t + 0.45, SNAP), io(inv(t, end - 0.3, end)));
    });

    // ----- cursor -----
    const CUR = [[6.7, 1400, 1000, 0], [7.45, 1478, 855, 0], [7.5, 1478, 855, 1], [7.9, 1478, 855, 0], [8.2, 1700, 1050, 0],
                 [14.55, 1500, 1060, 0], [14.98, 1418, 838, 0], [15.0, 1418, 838, 1], [15.4, 1418, 838, 0], [15.8, 1650, 1060, 0]];
    let cv = 0, cxp = 0, cyp = 0, pr = 0;
    for (let k = 0; k < CUR.length - 1; k++) {
      const a = CUR[k], b = CUR[k + 1];
      if (t >= a[0] && t < b[0]) { const p = io(inv(t, a[0], b[0])); cxp = lerp(a[1], b[1], p); cyp = lerp(a[2], b[2], p); pr = Math.max(a[3] * (1 - p), b[3] * p); cv = 1; }
    }
    const cfade = Math.min(inv(t, 6.7, 6.9), 1 - inv(t, 8.0, 8.2)) + Math.min(inv(t, 14.55, 14.75), 1 - inv(t, 15.6, 15.8));
    cursor.style.left = cxp + 'px'; cursor.style.top = cyp + 'px'; cursor.style.transform = `scale(${1 - 0.14 * pr})`;
    show(cursor, cv ? cfade : 0);

  }

  // Real time at which each step starts, for the step rail.
  function realTime(filmT) {
    let shift = 0;
    for (const [h, extra] of HOLDS) {
      if (h < filmT) shift += extra;
    }
    return filmT + shift;
  }

  const steps = STEPS.map((s) => ({
    number: s.n,
    label: s.l,
    colour: s.c,
    caption: s.cap,
    start: realTime(s.t),
  }));

  return {
    seek,
    duration: T_END,
    steps,
    realTime,
    destroy() {
      stageEl.textContent = '';
    },
  };
}
