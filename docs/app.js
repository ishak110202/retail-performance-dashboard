/* Retail performance dashboard. Reads window.DATA from data.js (written by src/build_dashboard.py). */
(() => {
const $ = (id) => document.getElementById(id);
const D = window.DATA, WEEKS = D.weeks;
const named = (rows, keys) => rows.map((r) => Object.fromEntries(keys.map((k, i) => [k, r[i]])));
const weekly = named(D.weekly, ['week', 'territory', 'category', 'gross', 'disc', 'net', 'cogs', 'gp', 'inv', 'oos', 'days', 'units']);
const stores = named(D.stores, ['week', 'store', 'territory', 'format', 'net', 'target']);
const risk = named(D.risk, ['id', 'sku', 'category', 'territory', 'status', 'reason', 'value', 'onHand', 'onOrder', 'daily', 'cover', 'toStock', 'disc', 'margin']).filter((r) => r.status !== 'Healthy');
const TERR = [...new Set(weekly.map((r) => r.territory))].sort(), CATS = [...new Set(weekly.map((r) => r.category))].sort();
const STATUS = {'Stockout': 'var(--stockout)', 'Stockout risk': 'var(--stockrisk)', 'Overstock': 'var(--over)', 'Outlier': 'var(--outlier)'};
const START = {tab: 'overview', weeks: 13, territory: '', category: '', status: '', metric: 'net', store: '', q: '', sort: 'value', asc: false};
const S = {...START};

// ---------- state in the link, so a filtered view can be shared
const LINKED = ['tab', 'weeks', 'territory', 'category', 'status'];
const readHash = () => { const h = new URLSearchParams(location.hash.slice(1)); for (const k of LINKED) S[k] = h.get(k) ?? START[k];
  S.weeks = [4, 13, 52, 77].includes(+S.weeks) ? +S.weeks : 13; if (!$(S.tab)?.matches('section')) S.tab = 'overview'; if (!TERR.includes(S.territory)) S.territory = ''; if (!CATS.includes(S.category)) S.category = ''; if (!STATUS[S.status]) S.status = ''; };
const set = (o) => { Object.assign(S, o); const h = new URLSearchParams(); for (const k of LINKED) if (String(S[k]) !== String(START[k])) h.set(k, S[k]); history.replaceState(null, '', h.size ? '#' + h : location.pathname + location.search); render(); };

// ---------- formats
const M = '−';
const money = (v) => v == null ? '–' : (v < 0 ? M : '') + '₹' + (Math.abs(v) >= 1e6 ? d3.format('.1f')(Math.abs(v) / 1e6) + 'M' : Math.abs(v) >= 1e3 ? d3.format('.0f')(Math.abs(v) / 1e3) + 'K' : d3.format('.0f')(Math.abs(v)));
const rupees = (v) => '₹' + d3.format(',.0f')(v);
const pct = (v) => v == null || !isFinite(v) ? '–' : d3.format('.1%')(v);
const sign = (s) => s.replace('-', M);
const spct = (v) => v == null || !isFinite(v) ? '–' : sign(d3.format('+.1%')(v));
const n1 = d3.format('.1f');
const date = (w, f = '%-d %b %Y') => d3.utcFormat(f)(new Date(w));
const endOf = (w) => new Date(Date.parse(w) + 6 * 864e5);

// ---------- KPI maths
const span = () => { const i = WEEKS.length - S.weeks; return {now: WEEKS.slice(i), ly: i >= 52 ? WEEKS.slice(i - 52, i - 52 + S.weeks) : []}; };
const total = (rows, weeks) => { const k = new Set(weeks), t = {n: weeks.length, gross: 0, disc: 0, net: 0, cogs: 0, gp: 0, inv: 0, oos: 0, days: 0};
  for (const r of rows) if (k.has(r.week)) for (const f of ['gross', 'disc', 'net', 'cogs', 'gp', 'inv', 'oos', 'days']) t[f] += r[f];
  return {...t, margin: t.gp / t.net, discount: t.disc / t.gross, invdays: t.inv * 7 / t.cogs, turnover: t.cogs * 52 / t.inv, avail: 1 - t.oos / t.days}; };
const inTerr = (r) => !S.territory || r.territory === S.territory, inCat = (r) => !S.category || r.category === S.category;

// ---------- drawing helpers
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const tip = $('tip');
const showTip = (ev, head, ...lines) => { tip.replaceChildren(el('b', {textContent: head}), ...lines.filter(Boolean).map((t) => el('div', {textContent: t}))); tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight; tip.style.left = Math.max(8, ev.clientX + 16 + w > innerWidth ? ev.clientX - w - 16 : ev.clientX + 16) + 'px'; tip.style.top = Math.max(8, Math.min(innerHeight - h - 8, ev.clientY - h / 2)) + 'px'; };
const hideTip = () => { tip.hidden = true; };
const canvas = (id, label, h) => { const box = $(id); box.replaceChildren(); if (h) box.style.height = h + 'px'; const W = Math.max(240, box.clientWidth), H = box.clientHeight; return {W, H, svg: d3.select(box).append('svg').attr('width', W).attr('height', H).attr('role', 'img').attr('aria-label', label)}; };
const textWidth = (sel) => d3.max(sel.nodes(), (n) => n.getComputedTextLength()) || 0;

function lineChart(id, label, weeks, series, fmt, lines, dots) {
  const {svg, W, H} = canvas(id, label), m = {t: 12, r: 10, b: 26, l: 50};
  const X = weeks.map((w) => new Date(w)), x = d3.scaleUtc(d3.extent(X), [m.l, W - m.r]);
  const y = d3.scaleLinear([0, (d3.max(series, (s) => d3.max(s.values)) || 1) * 1.06], [H - m.b, m.t]).nice(4);
  svg.append('g').selectAll('line').data(y.ticks(4)).join('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', y).attr('y2', y).style('stroke', 'var(--grid)');
  svg.append('g').selectAll('text').data(y.ticks(4)).join('text').attr('x', m.l - 8).attr('y', y).attr('dy', '.32em').attr('text-anchor', 'end').text(fmt);
  const step = Math.max(1, Math.ceil((weeks.length - 1) / Math.max(1, Math.floor((W - m.l) / 90))));
  svg.append('g').selectAll('text').data(d3.range(0, weeks.length, step)).join('text').attr('x', (i) => x(X[i])).attr('y', H - 6).attr('text-anchor', (i) => i === 0 ? 'start' : i === weeks.length - 1 ? 'end' : 'middle').text((i) => date(weeks[i], weeks.length > 26 ? '%b %y' : '%-d %b'));
  for (const s of series) { const pts = s.values.map((v, i) => [X[i], v]);
    if (s.area) svg.append('path').attr('d', d3.area((p) => x(p[0]), y(0), (p) => y(p[1]))(pts)).style('fill', s.color).attr('opacity', .1);
    svg.append('path').attr('d', d3.line((p) => x(p[0]), (p) => y(p[1])).defined((p) => p[1] != null)(pts)).attr('fill', 'none').attr('stroke-width', s.w || 2).attr('stroke-dasharray', s.dash || null).attr('stroke-linejoin', 'round').style('stroke', s.color); }
  if (dots) svg.append('g').selectAll('circle').data(dots).join('circle').attr('cx', (i) => x(X[i])).attr('cy', (i) => y(series[0].values[i])).attr('r', 5.5).attr('stroke-width', 2).style('fill', 'var(--bad)').style('stroke', 'var(--card)');
  const rule = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).style('stroke', 'var(--mute)').attr('visibility', 'hidden');
  svg.on('pointermove pointerdown', (ev) => { const px = d3.pointer(ev, svg.node())[0], i = d3.leastIndex(X, (d) => Math.abs(x(d) - px)); rule.attr('visibility', null).attr('x1', x(X[i])).attr('x2', x(X[i])); showTip(ev, 'Week of ' + date(weeks[i]), ...lines(i)); }).on('pointerleave', () => { rule.attr('visibility', 'hidden'); hideTip(); });
}

// diverging bars around 100% of target
function targetBars(id, label, rows, opt = {}) {
  const row = opt.row || 40, {svg, W} = canvas(id, label, rows.length * row + 26), bar = Math.min(20, row - 8);
  const names = svg.append('g').selectAll('text').data(rows).join('text').attr('y', (r, i) => i * row + row / 2).attr('dy', '.32em').text((r) => r.name).attr('class', (r) => r.name === opt.on ? 'v' : null);
  const L = textWidth(names) + 14, dev = rows.map((r) => r.att - 1), lo = Math.min(-.02, d3.min(dev)), hi = Math.max(.02, d3.max(dev));
  const x = d3.scaleLinear([lo, hi], [L + 52, W - 56]);
  svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', 0).attr('y2', rows.length * row).style('stroke', 'var(--mute)');
  svg.append('text').attr('x', x(0)).attr('y', rows.length * row + 18).attr('text-anchor', 'middle').text('100% of target');
  svg.append('g').selectAll('rect').data(rows).join('rect').attr('x', (r) => Math.min(x(0), x(r.att - 1))).attr('width', (r) => Math.max(1.5, Math.abs(x(r.att - 1) - x(0)))).attr('y', (r, i) => i * row + (row - bar) / 2).attr('height', bar).attr('rx', 4).style('fill', (r) => r.att < 1 ? 'var(--bad)' : 'var(--main)').attr('opacity', (r) => opt.on && r.name !== opt.on ? .5 : 1);
  svg.append('g').selectAll('text').data(rows).join('text').attr('class', 'v').attr('x', (r) => x(r.att - 1) + (r.att < 1 ? -7 : 7)).attr('text-anchor', (r) => r.att < 1 ? 'end' : 'start').attr('y', (r, i) => i * row + row / 2).attr('dy', '.32em').text((r) => pct(r.att));
  const hit = svg.append('g').selectAll('rect').data(rows).join('rect').attr('width', W).attr('height', row).attr('y', (r, i) => i * row).attr('fill', 'transparent').on('pointermove', (ev, r) => showTip(ev, r.name, r.note, 'Net sales ' + money(r.net), 'Target ' + money(r.target), (r.net < r.target ? 'Below' : 'Above') + ' by ' + money(Math.abs(r.net - r.target)))).on('pointerleave', hideTip);
  if (opt.pick) hit.style('cursor', 'pointer').attr('tabindex', 0).attr('role', 'button').attr('aria-label', (r) => `${r.name}, ${pct(r.att)} of target`).on('click', (ev, r) => opt.pick(r)).on('keydown', (ev, r) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); opt.pick(r); } });
}
const attainment = (rows, key, note) => d3.groups(rows, (r) => r[key]).map(([name, v]) => { const net = d3.sum(v, (r) => r.net), target = d3.sum(v, (r) => r.target); return {name, net, target, att: net / target, note: note?.(v[0])}; });

// ---------- overview
function overview() {
  const w = span(), rows = weekly.filter((r) => inTerr(r) && inCat(r)), a = total(rows, w.now), b = w.ly.length ? total(rows, w.ly) : null;
  const now = new Set(w.now), st = stores.filter((r) => now.has(r.week) && inTerr(r)), sNet = d3.sum(st, (r) => r.net), sTgt = d3.sum(st, (r) => r.target);
  const by = d3.group(rows, (r) => r.week), per = (f) => w.now.map((k) => f(total(by.get(k), [k])));
  const rel = (k) => b && a[k] / b[k] - 1, dif = (k) => b && a[k] - b[k];
  const pt = (v) => sign(d3.format('+.1f')(v * 100)) + ' pt', num = (u) => (v) => sign(d3.format('+.1f')(v)) + u;
  // last item: 1 when up is good, -1 when down is good, 0 when neither
  const cards = [['Net sales', money(a.net), rel('net'), spct, 1, per((t) => t.net)], ['Gross sales', money(a.gross), rel('gross'), spct, 1, per((t) => t.gross)],
    ['Gross margin', pct(a.margin), dif('margin'), pt, 1, per((t) => t.margin)], ['Discount rate', pct(a.discount), dif('discount'), pt, -1, per((t) => t.discount)],
    ['Against target', S.category ? '–' : pct(sNet / sTgt), null, null, 0, S.category ? null : w.now.map((k) => { const v = st.filter((r) => r.week === k); return d3.sum(v, (r) => r.net) / d3.sum(v, (r) => r.target); })],
    ['Inventory days', n1(a.invdays), dif('invdays'), num(' days'), 0, per((t) => t.invdays)], ['Stock turnover', n1(a.turnover) + 'x', dif('turnover'), num('x'), 1, per((t) => t.turnover)], ['Availability', pct(a.avail), dif('avail'), pt, 1, per((t) => t.avail)]];
  $('kpis').replaceChildren(...cards.map(([lab, big, chg, fmt, good, vals]) => { const c = el('div', {className: 'chg'});
    if (lab === 'Against target') { const g = sNet - sTgt; S.category ? c.append('Targets are not set by category') : c.append(el('b', {className: g < 0 ? 'down' : 'up', textContent: money(Math.abs(g))}), g < 0 ? ' below target' : ' above target'); }
    else if (chg == null) c.append('No full prior year to compare');
    else c.append(el('b', {className: !good || Math.abs(chg) < 5e-4 ? '' : chg * good > 0 ? 'up' : 'down', textContent: fmt(chg)}), ' vs last year');
    return el('div', {className: 'kpi'}, el('div', {className: 'lab', textContent: lab}), el('div', {className: 'big', textContent: big}), c, el('div', {className: 'spark'})); }));
  document.querySelectorAll('#kpis .spark').forEach((box, i) => { const v = cards[i][5]; if (!v) return; const W = box.clientWidth, x = d3.scaleLinear([0, v.length - 1], [2, W - 6]), y = d3.scaleLinear(d3.extent(v), [28, 5]);
    const s = d3.select(box).append('svg').attr('height', 34).attr('aria-hidden', 'true'); s.append('path').attr('d', d3.line((d, j) => x(j), (d) => y(d))(v)).attr('fill', 'none').attr('stroke-width', 1.75).style('stroke', 'var(--last)'); s.append('circle').attr('cx', x(v.length - 1)).attr('cy', y(v.at(-1))).attr('r', 3.5).style('fill', 'var(--main)'); });

  const f = risk.filter((r) => inTerr(r) && inCat(r)), lost = d3.sum(f.filter((r) => r.status.startsWith('Stockout')), (r) => r.value), exc = d3.sum(f.filter((r) => r.status === 'Overstock'), (r) => r.value);
  const B = (t) => el('b', {textContent: t});
  $('lead').replaceChildren(...(S.category ? ['Net sales were ', B(money(a.net)), ' at a ', B(pct(a.margin)), ' gross margin. '] : ['Net sales were ', B(money(a.net)), ', ', B(pct(Math.abs(sNet / sTgt - 1)) + (sNet < sTgt ? ' below' : ' above') + ' target'), '. ']),
    'Low stock puts ', B(money(lost)), ' of sales at risk, and ', B(money(exc)), ' is tied up in excess stock.');

  const net = w.now.map((k) => total(by.get(k), [k]).net), ly = w.now.map((k) => { const i = WEEKS.indexOf(k) - 52; return i >= 0 ? total(by.get(WEEKS[i]), [WEEKS[i]]).net : null; });
  const tg = d3.rollup(st, (v) => d3.sum(v, (r) => r.target), (r) => r.week), tgt = S.category ? [] : w.now.map((k) => tg.get(k)), hasLy = ly.some((v) => v != null);
  const key = (cls, t) => el('span', {}, el('i', {className: cls}), t);
  $('trend-key').replaceChildren(key('k-main', 'Net sales'), ...(S.category ? [] : [key('k-target', 'Target')]), ...(hasLy ? [key('k-last', 'Same week last year')] : []));
  const series = [{values: net, color: 'var(--main)', w: 3, area: true}]; if (hasLy) series.unshift({values: ly, color: 'var(--last)'}); if (!S.category) series.splice(-1, 0, {values: tgt, color: 'var(--ink)', w: 1.5, dash: '4 4'});
  lineChart('trend', 'Weekly net sales against target and last year', w.now, series, money, (i) => ['Net sales ' + money(net[i]), !S.category && 'Target ' + money(tgt[i]), ly[i] != null && 'Last year ' + money(ly[i])]);

  const top = f.filter((r) => r.value > 0).slice(0, 5);
  $('act').replaceChildren(...top.map((r) => { const i = el('i'); i.style.background = STATUS[r.status]; const b = el('button', {type: 'button', onclick: () => drill(r.id)}, i, el('b', {textContent: `${r.sku}, ${r.territory}`}), el('span', {textContent: r.reason}), el('em', {textContent: money(r.value)})); return el('li', {}, b); }), ...(top.length ? [] : [el('li', {className: 'sub', textContent: 'Nothing at risk for these filters.'})]));
  heat(w);
  const rowsT = attainment(stores.filter((r) => now.has(r.week)), 'territory').sort((p, q) => q.att - p.att);
  targetBars('attain', 'Net sales as a share of target by territory', rowsT, {row: 46, on: S.territory, pick: (r) => set({territory: S.territory === r.name ? '' : r.name})});
}

function heat(w) {
  const css = getComputedStyle(document.documentElement), c = (n) => css.getPropertyValue(n).trim(), box = $('heat');
  const cell = d3.rollup(weekly, (v) => { const a = total(v, w.now); return {...a, yoy: w.ly.length ? a.net / total(v, w.ly).net - 1 : null}; }, (r) => r.territory, (r) => r.category);
  const all = TERR.flatMap((t) => CATS.map((k) => cell.get(t).get(k)[S.metric])), fmt = {net: money, yoy: spct, margin: pct, invdays: n1}[S.metric];
  box.replaceChildren(); box.style.gridTemplateColumns = `74px repeat(${CATS.length}, minmax(62px, 1fr))`;
  if (all.some((v) => v == null)) { box.style.gridTemplateColumns = '1fr'; box.append(el('div', {textContent: 'YoY needs a period of 4 or 13 weeks, because the data covers 77 weeks.'})); return; }
  const [lo, hi] = d3.extent(all), m = Math.max(Math.abs(lo), Math.abs(hi)), seq = d3.interpolateRgb(c('--soft'), c('--main')), col = S.metric === 'yoy' ? (v) => v < 0 ? d3.interpolateRgb(c('--grid'), c('--bad'))(-v / m) : d3.interpolateRgb(c('--grid'), c('--main'))(v / m) : (v) => seq(hi === lo ? 0 : (v - lo) / (hi - lo));
  const lum = (s) => { const k = d3.rgb(s), f = (u) => { u /= 255; return u <= .04045 ? u / 12.92 : ((u + .055) / 1.055) ** 2.4; }; return .2126 * f(k.r) + .7152 * f(k.g) + .0722 * f(k.b); };
  box.append(el('div'), ...CATS.map((k) => el('div', {className: 'c', textContent: k})));
  for (const t of TERR) { box.append(el('div', {textContent: t})); for (const k of CATS) { const d = cell.get(t).get(k), on = S.territory === t && S.category === k, bg = col(d[S.metric]);
    const b = el('button', {type: 'button', textContent: fmt(d[S.metric]), className: on ? 'on' : '', onclick: () => set(on ? {territory: '', category: ''} : {territory: t, category: k})}); b.setAttribute('aria-label', `${t}, ${k}: ${fmt(d[S.metric])}`); b.setAttribute('aria-pressed', on); b.style.background = bg; b.style.color = lum(bg) > .2 ? '#1c1122' : '#fff';
    b.onpointermove = (ev) => showTip(ev, `${t}, ${k}`, 'Net sales ' + money(d.net), d.yoy != null && 'YoY ' + spct(d.yoy), 'Margin ' + pct(d.margin), 'Inventory days ' + n1(d.invdays)); b.onpointerleave = hideTip; box.append(b); } }
}

// ---------- stores
function storesPage() {
  const now = span().now, k = new Set(now), pool = stores.filter((r) => k.has(r.week) && inTerr(r)), rows = attainment(pool, 'store', (r) => `${r.territory}, ${r.format}`).sort((p, q) => q.att - p.att);
  if (!rows.some((r) => r.name === S.store)) S.store = rows.at(-1).name;
  targetBars('store-bars', 'Net sales as a share of target by store', rows, {row: 27, on: S.store, pick: (r) => { S.store = r.name; storesPage(); }});
  const r = rows.find((d) => d.name === S.store), mine = pool.filter((d) => d.store === S.store), miss = mine.filter((d) => d.net < .95 * d.target).length;
  $('store-name').textContent = S.store; $('store-sub').textContent = `${r.note}. Ranked ${rows.indexOf(r) + 1} of ${rows.length}`;
  facts('store-facts', [[money(r.net), 'Net sales'], [pct(r.att), 'Of target'], [`${miss} of ${now.length}`, 'Weeks under 95%']]);
  lineChart('store-trend', `Weekly net sales against target for ${S.store}`, now, [{values: mine.map((d) => d.target), color: 'var(--ink)', w: 1.5, dash: '4 4'}, {values: mine.map((d) => d.net), color: 'var(--main)', w: 2.5, area: true}], money, (i) => ['Net sales ' + money(mine[i].net), 'Target ' + money(mine[i].target)]);
  targetBars('formats', 'Net sales as a share of target by store format', attainment(pool, 'format').sort((p, q) => q.att - p.att), {row: 34});
}
const facts = (id, list) => $(id).replaceChildren(...list.map(([v, t]) => el('div', {}, el('b', {textContent: v}), t)));

// ---------- SKU risk
const COLS = [['sku', 'SKU', 1], ['territory', 'Territory', 1], ['category', 'Category', 1], ['status', 'Status', 1], ['reason', 'Reason', 1], ['onHand', 'On hand'], ['cover', 'Days of cover'], ['toStock', 'Days to restock'], ['value', 'Value at risk']];
let shown = [];
function riskPage() {
  const f = risk.filter((r) => inTerr(r) && inCat(r));
  $('tiles').replaceChildren(...Object.keys(STATUS).map((s) => { const v = f.filter((r) => r.status === s), val = d3.sum(v, (r) => r.value); const b = el('button', {type: 'button', onclick: () => set({status: S.status === s ? '' : s})}, dot(s), s, el('span', {className: 'big', textContent: v.length}), el('span', {textContent: s === 'Outlier' ? 'Worth a check' : money(val) + (s === 'Overstock' ? ' in excess stock' : ' of sales at risk')})); b.style.setProperty('--c', STATUS[s]); b.setAttribute('aria-pressed', S.status === s); return b; }));
  const st = Object.keys(STATUS).slice(0, 3), g = f.filter((r) => !S.status || r.status === S.status);
  $('risk-key').replaceChildren(...st.map((s) => { const i = el('i', {className: 'sq'}); i.style.background = STATUS[s]; return el('span', {}, i, s); }));
  const data = CATS.filter(inCatName).map((k) => ({k, parts: st.map((s) => d3.sum(g.filter((r) => r.category === k && r.status === s), (r) => r.value))})).map((d) => ({...d, sum: d3.sum(d.parts)})).sort((p, q) => q.sum - p.sum);
  { const {svg, W} = canvas('risk-cat', 'Value at risk by category and status', data.length * 38 + 4), t = svg.append('g').selectAll('text').data(data).join('text').attr('y', (d, i) => i * 38 + 19).attr('dy', '.32em').text((d) => d.k), L = textWidth(t) + 14, x = d3.scaleLinear([0, d3.max(data, (d) => d.sum) || 1], [L, W - 60]);
    data.forEach((d, i) => { let at = 0; d.parts.forEach((v, j) => { if (!v) return; svg.append('rect').attr('x', x(at)).attr('width', Math.max(1.5, x(at + v) - x(at) - 2)).attr('y', i * 38 + 8).attr('height', 22).attr('rx', 3).style('fill', STATUS[st[j]]); at += v; });
      svg.append('text').attr('class', 'v').attr('x', x(d.sum) + 6).attr('y', i * 38 + 19).attr('dy', '.32em').text(money(d.sum));
      svg.append('rect').attr('width', W).attr('height', 38).attr('y', i * 38).attr('fill', 'transparent').on('pointermove', (ev) => showTip(ev, d.k, ...st.map((s, j) => `${s} ${money(d.parts[j])}`))).on('pointerleave', hideTip); }); }
  { const {svg, W} = canvas('score', 'Planted problems found by detection', D.scorecard.length * 44 + 4), L = 0; D.scorecard.forEach(([name, planted, found], i) => { const y = i * 44, x = d3.scaleLinear([0, 1], [L, W]); svg.append('text').attr('y', y + 14).text(name); svg.append('text').attr('class', 'v').attr('x', W).attr('text-anchor', 'end').attr('y', y + 14).text(`${found} of ${planted}`);
      svg.append('rect').attr('y', y + 21).attr('width', W).attr('height', 9).attr('rx', 4.5).style('fill', 'var(--grid)'); svg.append('rect').attr('y', y + 21).attr('width', x(found / planted)).attr('height', 9).attr('rx', 4.5).style('fill', 'var(--main)'); }); }
  tableOnly();
}
const dot = (s) => { const d = el('i', {className: 'dot'}); d.style.background = STATUS[s]; return d; };
const inCatName = (k) => !S.category || k === S.category;
function tableOnly() {
  const q = S.q.trim().toLowerCase(); shown = risk.filter((r) => inTerr(r) && inCat(r) && (!S.status || r.status === S.status) && (!q || `${r.sku} ${r.territory} ${r.category}`.toLowerCase().includes(q))).sort((a, b) => (S.asc ? 1 : -1) * d3.ascending(a[S.sort], b[S.sort]) || b.value - a.value);
  $('table-title').textContent = `${shown.length} flagged ${shown.length === 1 ? 'SKU' : 'SKUs'}`;
  $('table').tHead.replaceChildren(el('tr', {}, ...COLS.map(([k, t, left]) => { const th = el('th', {className: left ? 'l' : ''}, el('button', {type: 'button', textContent: t, onclick: () => { S.asc = S.sort === k ? !S.asc : !!left; S.sort = k; tableOnly(); }})); if (S.sort === k) th.setAttribute('aria-sort', S.asc ? 'ascending' : 'descending'); return th; })));
  const fmt = {cover: n1, value: (v) => v ? rupees(v) : '–'};
  $('table').tBodies[0].replaceChildren(...shown.map((r) => { const tr = el('tr', {tabIndex: 0, onclick: () => drill(r.id), onkeydown: (e) => { if (e.key === 'Enter') drill(r.id); }}, ...COLS.map(([k, , left]) => { const td = el('td', {className: left ? 'l' : ''}); if (k === 'status') td.append(dot(r.status)); td.append(String((fmt[k] || String)(r[k]))); return td; })); return tr; }), ...(shown.length ? [] : [el('tr', {}, el('td', {colSpan: COLS.length, className: 'empty', textContent: 'No SKUs match. Clear the search or reset the filters.'}))]));
}
function drill(id) {
  const r = risk.find((x) => x.id === id), [u, h] = D.history[id], out = new Map((D.outliers[id] || []).map((o) => [WEEKS.indexOf(o[0]), o]));
  hideTip(); $('d-name').textContent = r.sku; $('d-sub').textContent = `${r.category}, ${r.territory}. ${r.status}: ${r.reason.toLowerCase()}`;
  facts('d-facts', [[r.value ? rupees(r.value) : '–', 'Value at risk'], [r.onHand, 'Units on hand'], [r.onOrder, 'Units on order'], [r.cover >= 999 ? '999+' : n1(r.cover), 'Days of cover'], [r.toStock, 'Days to restock'], [pct(r.margin), 'Gross margin']]);
  if (!$('drawer').open) $('drawer').showModal(); $('drawer').scrollTop = 0; $('drawer').append(tip);
  lineChart('d-units', `Units sold per week, ${r.sku}`, WEEKS, [{values: u, color: 'var(--main)'}], d3.format('~s'), (i) => ['Units sold ' + u[i], out.has(i) && `${out.get(i)[2]}: about ${Math.round(out.get(i)[1])} expected`], [...out.keys()]);
  lineChart('d-stock', `Units on hand per week, ${r.sku}`, WEEKS, [{values: h, color: STATUS[r.status], area: true}], d3.format('~s'), (i) => ['On hand ' + h[i]]);
}
$('drawer').addEventListener('close', () => { hideTip(); document.body.append(tip); });
$('drawer').addEventListener('click', (e) => { if (e.target === $('drawer')) $('drawer').close(); });
$('d-close').onclick = () => $('drawer').close();

// ---------- controls
$('f-territory').append(new Option('All territories', ''), ...TERR.map((t) => new Option(t, t)));
$('f-category').append(new Option('All categories', ''), ...CATS.map((t) => new Option(t, t)));
$('f-territory').onchange = (e) => set({territory: e.target.value});
$('f-category').onchange = (e) => set({category: e.target.value});
document.querySelectorAll('#f-weeks button').forEach((b) => { b.onclick = () => set({weeks: +b.dataset.v}); });
document.querySelectorAll('#f-metric button').forEach((b) => { b.onclick = () => set({metric: b.dataset.v}); });
document.querySelectorAll('[role=tab]').forEach((b, i, all) => { b.onclick = () => set({tab: b.getAttribute('aria-controls')}); b.onkeydown = (e) => { const d = {ArrowRight: 1, ArrowLeft: -1}[e.key]; if (d) { const n = all[(i + d + all.length) % all.length]; n.focus(); n.click(); } }; });
$('reset').onclick = () => { $('search').value = ''; set({weeks: 13, territory: '', category: '', status: '', q: ''}); };
$('search').oninput = (e) => { S.q = e.target.value; tableOnly(); };
$('export').onclick = () => { const esc = (v) => /[",\n]/.test(v) ? `"${String(v).replace(/"/g, '""')}"` : v; const csv = '\ufeff' + [COLS.map((c) => c[1]), ...shown.map((r) => COLS.map((c) => r[c[0]]))].map((r) => r.map(esc).join(',')).join('\r\n'); const url = URL.createObjectURL(new Blob([csv], {type: 'text/csv;charset=utf-8'})); const a = el('a', {href: url, download: 'flagged_skus.csv'}); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000); };
const store = {get: () => { try { return localStorage.getItem('theme'); } catch { return null; } }, set: (v) => { try { localStorage.setItem('theme', v); } catch { /* private mode */ } }};
const theme = (t) => { document.documentElement.dataset.theme = t; $('theme').textContent = t === 'dark' ? 'Light mode' : 'Dark mode'; };
theme(store.get() || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
$('theme').onclick = () => { const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'; store.set(t); theme(t); render(); };

function render() {
  hideTip();
  document.querySelectorAll('[role=tab]').forEach((b) => { const on = b.getAttribute('aria-controls') === S.tab; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; $(b.getAttribute('aria-controls')).hidden = !on; });
  document.querySelectorAll('#f-weeks button').forEach((b) => b.setAttribute('aria-pressed', +b.dataset.v === S.weeks));
  document.querySelectorAll('#f-metric button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.v === S.metric));
  $('f-territory').value = S.territory; $('f-category').value = S.category;
  const n = span().now; $('range').textContent = `${date(n[0])} to ${d3.utcFormat('%-d %b %Y')(endOf(n.at(-1)))}`;
  overview(); if (S.tab === 'stores') storesPage(); if (S.tab === 'risk') riskPage();
}
addEventListener('hashchange', () => { readHash(); render(); });
let width = innerWidth, timer; addEventListener('resize', () => { if (innerWidth === width) return; width = innerWidth; clearTimeout(timer); timer = setTimeout(render, 120); });
readHash(); render(); document.fonts?.ready.then(render);
})();
