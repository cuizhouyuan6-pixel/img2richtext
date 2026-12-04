/* 富文本转换器界面逻辑。转换都由 Python（img2richtext.py）完成，这里只管显示和参数。 */
(function () {
'use strict';

// ------------------------------------------------------------ 图标（24×24 线条）
const ICONS = {
  home: '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>',
  target: '<path d="M3 8V5a2 2 0 0 1 2-2h3M16 3h3a2 2 0 0 1 2 2v3M21 16v3a2 2 0 0 1-2 2h-3M8 21H5a2 2 0 0 1-2-2v-3"/><rect x="8" y="8" width="8" height="8" rx="1"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  shield: '<path d="M12 3 4 6v6c0 5 3.4 8 8 9 4.6-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
  sliders: '<path d="M4 6h8M16 6h4M4 12h2M10 12h10M4 18h10M18 18h2"/><circle cx="14" cy="6" r="2"/><circle cx="8" cy="12" r="2"/><circle cx="16" cy="18" r="2"/>',
  monitor: '<rect x="2" y="4" width="20" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  alert: '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/>',
  layers: '<path d="m12 2 9 5-9 5-9-5z"/><path d="m3 12 9 5 9-5"/><path d="m3 17 9 5 9-5"/>',
  grid: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  droplet: '<path d="M12 3s6 6.2 6 10.5a6 6 0 0 1-12 0C6 9.2 12 3 12 3z"/>',
  trash: '<path d="M3 6h18M8 6V4h8v2M6 6l1 14a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-14"/>',
  zap: '<path d="M13 2 3 14h8l-1 8 10-12h-8z"/>',
  copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  code: '<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',
  'chevron-right': '<path d="m9 18 6-6-6-6"/>',
  'chevron-down': '<path d="m6 9 6 6 6-6"/>',
  lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  unlock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.6-1.6"/>',
  pipette: '<path d="m2 22 1-1h3l9-9"/><path d="M3 21v-3l9-9"/><path d="m15 6 3.4-3.4a2.1 2.1 0 1 1 3 3L18 9l.4.4a2.1 2.1 0 1 1-3 3l-3.8-3.8a2.1 2.1 0 1 1 3-3z"/>',
  maximize: '<path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3"/>'
};
const svg = (name, cls) => `<svg viewBox="0 0 24 24"${cls ? ` class="${cls}"` : ''}>${ICONS[name] || ''}</svg>`;
const $ = (s, r) => (r || document).querySelector(s);
const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = n => Number(n).toLocaleString('en-US');
const fmtBytes = n => n < 1024 ? n + ' B' : (n / 1024).toFixed(n < 102400 ? 1 : 0) + ' KB';
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

function hydrate(root) {
  $$('[data-icon]', root).forEach(el => {
    if (el.tagName === 'I') {
      const t = document.createElement('template');
      t.innerHTML = svg(el.dataset.icon, el.className);
      el.replaceWith(t.content.firstChild);
    } else el.innerHTML = svg(el.dataset.icon);
  });
}

// ------------------------------------------------------------ 和 Python 通话
const TOKEN = window.APP_TOKEN || '';
function bridgeReady() {
  return new Promise(resolve => {
    if (TOKEN || (window.pywebview && window.pywebview.api)) return resolve();
    window.addEventListener('pywebviewready', () => resolve(), { once: true });
  });
}
async function call(name, ...args) {
  if (TOKEN) {
    const r = await fetch('/api/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Token': TOKEN }, body: JSON.stringify(args) });
    return r.json();
  }
  return window.pywebview.api[name](...args);
}

// ------------------------------------------------------------ 状态
const S = {
  cfg: null, items: [], sel: null, res: null, tab: 'art', sources: {}, costs: null, saved: {}, picking: false, busy: false,
  limit: 65534, desktop: false, levels: [2, 3, 4, 6, 8, 16], aspects: ['16:9'], seq: 0, fold: false, dragging: false, version: ''
};
const mode = () => S.cfg.mode;
const opt = () => S.cfg[S.cfg.mode];
const item = id => S.items.find(i => i.id === id);
const MODES = {
  general: { name: '通用图片', eyebrow: 'GENERAL IMAGE', sub: '按字号和行高排版，每格一个 █，贴进任何 TextMeshPro 文本都能用。' },
  hint: { name: 'hint图标', eyebrow: 'HINT ICON', sub: '给 SCP:SL 的 Hint 用：每行单独定位，透明处直接跳过，位置按 1080 高的画布给。' }
};
const WIDTHS = { wide: '宽屏布局', std: '标准布局', compact: '紧凑布局', narrow: '窄屏布局' };

// ------------------------------------------------------------ 提示条
let toastTimer;
function toast(text, bad) {
  const el = $('#toast');
  el.className = bad ? 'bad' : '';
  el.innerHTML = svg(bad ? 'alert' : 'check') + '<span>' + esc(text) + '</span>';
  requestAnimationFrame(() => el.classList.add('show'));
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), bad ? 4200 : 2600);
}

// ------------------------------------------------------------ 配置
let saveTimer;
function saveSoon() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => call('save_config', S.cfg).catch(() => {}), 500);
}

// ------------------------------------------------------------ 缩放和布局档位
function layout() {
  const z = S.cfg ? S.cfg.ui_scale / 100 : 1;
  const w = window.innerWidth / z, h = window.innerHeight / z;
  const html = document.documentElement;
  html.dataset.w = w >= 1560 ? 'wide' : w >= 1240 ? 'std' : w >= 1000 ? 'compact' : 'narrow';
  html.dataset.h = h >= 820 ? 'tall' : h >= 660 ? 'mid' : 'short';
  fitStage();
  const info = $('#win-info');
  if (info) info.textContent = `${window.innerWidth} × ${window.innerHeight} · ${WIDTHS[html.dataset.w]}`;
}
function setZoom(value, quiet) {
  const v = clamp(Math.round(value), 50, 200);
  S.cfg.ui_scale = v;
  document.documentElement.style.setProperty('--z', v / 100);
  $('#zoom-value').textContent = v + '%';
  const range = $('#zoom-range'), box = $('#zoom-number');
  if (range && document.activeElement !== range) range.value = v;
  if (box && document.activeElement !== box) box.value = v;
  $$('#zoom-presets button').forEach(b => b.classList.toggle('active', +b.dataset.z === v));
  layout();
  if (!quiet) saveSoon();
}
const fitZoom = () => setZoom(clamp(Math.floor(window.innerWidth / 1440 * 20) * 5, 50, 200));

function closePopover() {
  const p = $('.popover');
  if (p) p.remove();
}
function openDisplay(anchor) {
  if ($('.popover')) return closePopover();
  const z = S.cfg.ui_scale / 100;
  const el = document.createElement('div');
  el.className = 'popover';
  el.innerHTML = `
    <section>
      <h3>界面缩放 <span>Ctrl + 滚轮 · Ctrl + 0 还原</span></h3>
      <div class="scale-row"><input type="range" id="zoom-range" min="50" max="200" step="5" value="${S.cfg.ui_scale}">
        <span class="unit" data-unit="%"><input type="number" id="zoom-number" min="50" max="200" step="1" value="${S.cfg.ui_scale}"></span></div>
      <div class="preset-grid" id="zoom-presets">${[75, 90, 100, 110, 125, 150].map(v => `<button data-z="${v}">${v}%</button>`).join('')}</div>
      <p class="pop-note"><button class="text-link" id="zoom-fit" style="display:inline-flex">${svg('maximize')}按窗口宽度自动选一个</button></p>
    </section>
    ${S.desktop ? `<section>
      <h3>窗口大小 <span id="win-info"></span></h3>
      <div class="size-list" id="win-sizes">
        <button data-w="1180" data-h="720">紧凑<small>1180 × 720</small></button>
        <button data-w="1440" data-h="900">标准<small>1440 × 900</small></button>
        <button data-w="1680" data-h="1000">宽屏<small>1680 × 1000</small></button>
        <button data-max="1">最大化<small>占满屏幕</small></button>
      </div>
      <p class="pop-note">窗口可以随意拖大拖小，界面会在宽屏、标准、紧凑、窄屏四种布局间自动切换；关闭时记住大小。</p>
    </section>` : ''}
    <section>
      <h3>主题色</h3>
      <div class="theme-row" id="themes">
        <button data-theme="indigo"><i style="background:#3b3a8f"></i>靛蓝</button>
        <button data-theme="graphite"><i style="background:#242529"></i>石墨</button>
      </div>
    </section>`;
  document.body.appendChild(el);
  const r = anchor.getBoundingClientRect();
  // getBoundingClientRect 是缩放后的屏幕坐标，定位用的是缩放前的坐标
  el.style.top = (r.bottom / z + 8) + 'px';
  el.style.left = Math.max(8, Math.min(window.innerWidth / z - 300, r.right / z - 292)) + 'px';
  if (r.top > window.innerHeight / 2) { el.style.top = 'auto'; el.style.bottom = ((window.innerHeight - r.top) / z + 8) + 'px'; el.style.left = (r.left / z) + 'px'; }
  $$('#themes button', el).forEach(b => b.classList.toggle('active', b.dataset.theme === S.cfg.theme));
  $('#zoom-range', el).addEventListener('input', e => setZoom(+e.target.value));
  $('#zoom-number', el).addEventListener('change', e => setZoom(+e.target.value || 100));
  $('#zoom-fit', el).addEventListener('click', fitZoom);
  el.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.z) setZoom(+b.dataset.z);
    else if (b.dataset.theme) { S.cfg.theme = b.dataset.theme; applyTheme(); saveSoon(); $$('#themes button', el).forEach(x => x.classList.toggle('active', x === b)); }
    else if (b.dataset.max) call('window_max');
    else if (b.dataset.w) call('window_size', +b.dataset.w, +b.dataset.h);
  });
  setZoom(S.cfg.ui_scale, true);
}
const applyTheme = () => { document.documentElement.dataset.theme = S.cfg.theme === 'graphite' ? 'graphite' : 'indigo'; };

// ------------------------------------------------------------ 设置面板
const num = (key, o) => `<span class="unit${o.wide ? ' wide' : ''}" data-unit="${o.unit || ''}"><input type="number" data-key="${key}" min="${o.min}" max="${o.max}" step="${o.step || 1}"></span>`;
const pills = (key, list, full) => `<div class="pills${full ? ' full' : ''}" data-pills="${key}">${list.map(([v, l]) => `<button data-v='${JSON.stringify(v)}'>${l}</button>`).join('')}</div>`;
const sw = (key, invert) => `<button class="switch" data-switch="${key}"${invert ? ' data-invert="1"' : ''}></button>`;
const row = (label, ctl, id) => `<div class="row"${id ? ` id="${id}"` : ''}><span class="label">${label}</span><div class="ctl">${ctl}</div></div>`;

function buildSettings() {
  const hint = mode() === 'hint';
  const gridRow = row('网格', `${num('cols', { min: 1, max: 600, unit: '列' })}<span class="times">×</span>${num('rows', { min: 1, max: 600, unit: '行' })}<button class="lock" id="lock" title="锁定图片长宽比：行数按图片比例自动算"></button>`);
  const size = hint ? `
    <section class="panel"><div class="panel-head"><h2>尺寸</h2></div><div class="set-body">
      ${gridRow}
      ${row('显示宽度', num('width', { min: 4, max: 3000, unit: 'px', wide: 1 }))}
      <p class="hint-line" id="size-note"></p>
    </div></section>
    <section class="panel"><div class="panel-head"><h2>位置</h2><span class="text-link">1080 高的画布</span></div><div class="set-body">
      ${row('水平基准', pills('anchor', [['left', '左边'], ['center', '中线'], ['right', '右边']]))}
      ${row('<span id="x-label">离左边</span>', num('x', { min: -3000, max: 4000, unit: 'px', wide: 1 }))}
      ${row('顶边离屏幕顶', num('y', { min: -500, max: 1500, unit: 'px', wide: 1 }))}
      ${row('屏幕比例', `<select data-key="aspect">${S.aspects.map(a => `<option>${a}</option>`).join('')}</select>`, 'aspect-row')}
      <p class="hint-line">在「屏幕位置」页里可以直接拖动图标。</p>
    </div></section>` : `
    <section class="panel"><div class="panel-head"><h2>尺寸</h2></div><div class="set-body">
      ${gridRow}
      ${row('字号', num('size', { min: 0.1, max: 400, step: 0.5, unit: '%' }))}
      ${row('行高', num('lineheight', { min: 1, max: 400, unit: '%' }))}
      ${row('整体上移', num('voffset', { min: 0, max: 99999, unit: '格', wide: 1 }))}
      <p class="hint-line" id="size-note"></p>
    </div></section>`;
  const colour = `
    <section class="panel"><div class="panel-head"><h2>颜色</h2>${pills('gray', [[false, '彩色'], [true, '灰度']])}</div><div class="set-body">
      <div class="row"><span class="label">每通道档数</span><span class="text-link">档数越少越省字节</span></div>
      <div class="levels" id="levels"></div>
    </div></section>`;
  const bg = `
    <section class="panel"><div class="panel-head"><h2>去背景</h2>${pills('bg_mode', [['off', '关闭'], ['auto', '自动'], ['color', '指定']])}</div><div class="set-body">
      ${row('背景色', `<span class="colour-btn" id="bg-swatch"><input type="color" data-key="bg_color"></span><input type="text" class="hex" data-key="bg_color" maxlength="7" spellcheck="false"><button class="tool-btn" id="pick" title="到原图上点一下取色">${svg('pipette')}</button>`, 'bg-colour-row')}
      ${row('识别到的背景', '<span class="auto-chip" id="auto-chip"></span>', 'bg-auto-row')}
      <div class="row" id="bg-tol-row"><span class="label">容差</span><div class="ctl" style="flex:1;margin-left:14px"><input type="range" data-key="bg_tol" min="0" max="160" step="1"><input type="number" data-key="bg_tol" min="0" max="255" style="width:56px"></div></div>
      ${row('内部同色也去掉', sw('bg_inner'), 'bg-inner-row')}
      ${row('边缘', pills('soft', [[0, '硬边'], [1, '柔和'], [3, '细腻']]))}
      <p class="hint-line" id="bg-note"></p>
    </div></section>`;
  const more = hint ? `
      ${row('带首尾占位行', sw('anchors'))}
      <p class="hint-line">开：可以直接当一整条 Hint 发。关：只有图标这一段，拼进别的 Hint 里用。</p>
      ${row('字节预算', num('budget', { min: 1000, max: 65534, unit: 'B', wide: 1 }))}` : `
      ${row('长标签 &lt;color=#RRGGBB&gt;', sw('long_tags'))}
      ${row('每段单独闭合标签', sw('stream', true))}
      ${row('格子宽高比', num('cell_aspect', { min: 0.2, max: 5, step: 0.05, unit: '' }))}
      <p class="hint-line">游戏里图片偏扁或偏高时改「格子宽高比」，预览和锁定比例会跟着变。</p>`;
  $('#settings').innerHTML = size + colour + bg + `
    <section class="panel fold${S.fold ? ' open' : ''}" id="fold"><button class="fold-head">更多选项${svg('chevron-down')}</button><div class="set-body">${more}</div></section>`;
  syncSettings();
}

function syncSettings() {
  const o = opt(), hint = mode() === 'hint', active = document.activeElement;
  $$('#settings [data-key]').forEach(el => {
    if (el === active && el.type !== 'range' && el.type !== 'color') return;
    let v = o[el.dataset.key];
    if (el.dataset.key === 'rows' && o.ratio_lock && S.res && S.res.mode === mode()) v = S.res.rows;
    if (el.type === 'color') v = String(v).toLowerCase();
    el.value = v;
  });
  $$('#settings [data-pills]').forEach(p => $$('button', p).forEach(b => b.classList.toggle('active', JSON.parse(b.dataset.v) === o[p.dataset.pills])));
  $$('#settings [data-switch]').forEach(b => b.classList.toggle('on', b.dataset.invert ? !o[b.dataset.switch] : !!o[b.dataset.switch]));
  const lock = $('#lock');
  lock.classList.toggle('on', !!o.ratio_lock);
  lock.innerHTML = svg(o.ratio_lock ? 'lock' : 'unlock');
  $('#settings [data-key=rows]').disabled = !!o.ratio_lock;
  const bgOn = o.bg_mode !== 'off';
  $('#bg-colour-row').hidden = o.bg_mode !== 'color';
  $('#bg-auto-row').hidden = o.bg_mode !== 'auto';
  $('#bg-tol-row').hidden = !bgOn;
  $('#bg-inner-row').hidden = !bgOn;
  $('#bg-swatch').style.background = o.bg_color;
  $('#pick').classList.toggle('on', S.picking);
  $('#bg-note').textContent = bgOn ? '只去掉和图片边缘连通的那部分；图片自带的透明始终保留。' : '不去背景；图片自带的透明仍然算数。';
  if (hint) {
    $('#x-label').textContent = o.anchor === 'center' ? '中心偏移（右为正）' : o.anchor === 'right' ? '离右边' : '离左边';
    $('#aspect-row').hidden = o.anchor === 'center';
  }
  paintDerived();
}

/** 跟着转换结果变的那些小字：尺寸说明、自动识别的背景色、每档字节。 */
function paintDerived() {
  const o = opt(), r = S.res && S.res.mode === mode() ? S.res : null;
  const note = $('#size-note');
  if (!note) return;
  if (mode() === 'hint') {
    note.innerHTML = r && r.layout ? `每像素 <b>${+r.layout.pixel.toFixed(2)} px</b>，显示成 <b>${Math.round(r.layout.width)} × ${Math.round(r.layout.height)} px</b>，字号 ${+r.layout.font.toFixed(2)}。` : '宽度按 1080 高的画布算，像素是正方形。';
  } else {
    const em = o.voffset * (o.size / 100) * (o.lineheight / 100);
    note.innerHTML = o.voffset ? `上移 ${fmt(o.voffset)} 格 = <b>${em.toFixed(2)} em</b>（格数 × 字号 × 行高）。` : '上移 0：不加 voffset 标签。';
  }
  const rows = $('#settings [data-key=rows]');
  if (o.ratio_lock && r && document.activeElement !== rows) rows.value = r.rows;
  const chip = $('#auto-chip');
  chip.innerHTML = r && r.bg_colour ? `<i style="background:${r.bg_colour}"></i>${r.bg_colour}` : (r ? '边缘是透明的，不用去' : '—');
  const budget = mode() === 'hint' ? o.budget : S.limit;
  const costs = S.costs || {};
  $('#levels').innerHTML = S.levels.map(l => {
    const c = costs[l];
    return `<button data-level="${l}" class="${o.levels === l ? 'active' : ''}${c > budget ? ' over' : ''}" title="${c ? fmt(c) + ' 字节' : ''}"><b>${l} 档</b><small>${c ? fmtBytes(c) : '—'}</small></button>`;
  }).join('');
}

function onOpt(key) {
  if (key === 'bg_mode' || key === 'anchor' || key === 'ratio_lock') syncSettings();
  if (['cols', 'rows', 'ratio_lock', 'bg_mode', 'bg_color', 'bg_tol', 'bg_inner', 'soft', 'gray', 'cell_aspect', 'size', 'lineheight', 'voffset', 'stream', 'long_tags', 'anchors', 'width', 'x', 'y', 'anchor', 'aspect'].includes(key)) S.costs = key === 'levels' ? S.costs : null;
  schedule();
  saveSoon();
}

function bindSettings() {
  const root = $('#settings');
  root.addEventListener('input', e => {
    const el = e.target, key = el.dataset.key;
    if (!key) return;
    const o = opt();
    if (el.type === 'number' || el.type === 'range') {
      const v = parseFloat(el.value);
      if (!isFinite(v)) return;
      const lo = el.min === '' ? -Infinity : +el.min, hi = el.max === '' ? Infinity : +el.max;
      o[key] = clamp(['cols', 'rows', 'bg_tol', 'voffset', 'budget'].includes(key) ? Math.round(v) : v, lo, hi);
      $$(`#settings [data-key=${key}]`).forEach(x => { if (x !== el) x.value = o[key]; });
    } else if (el.type === 'color') {
      o[key] = el.value.toUpperCase();
      syncSettings();
    } else if (el.classList.contains('hex')) {
      const m = /^#?([0-9a-fA-F]{6})$/.exec(el.value.trim());
      if (!m) return;
      o[key] = '#' + m[1].toUpperCase();
      $('#bg-swatch').style.background = o[key];
    } else o[key] = el.value;
    onOpt(key);
  });
  root.addEventListener('change', e => { if (e.target.dataset.key) syncSettings(); });
  root.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    const o = opt();
    if (b.parentElement.dataset.pills) { const k = b.parentElement.dataset.pills; o[k] = JSON.parse(b.dataset.v); syncSettings(); onOpt(k); }
    else if (b.dataset.switch) { const k = b.dataset.switch; o[k] = !o[k]; syncSettings(); onOpt(k); }
    else if (b.id === 'lock') { o.ratio_lock = !o.ratio_lock; if (!o.ratio_lock && S.res) o.rows = S.res.rows; onOpt('ratio_lock'); }
    else if (b.dataset.level) { o.levels = +b.dataset.level; paintDerived(); onOpt('levels'); }
    else if (b.id === 'pick') startPick();
    else if (b.classList.contains('fold-head')) { S.fold = !S.fold; $('#fold').classList.toggle('open', S.fold); }
  });
}

// ------------------------------------------------------------ 转换和显示
let renderTimer, costTimer;
function schedule(delay) {
  clearTimeout(renderTimer);
  renderTimer = setTimeout(render, delay == null ? 90 : delay);
}
async function render() {
  if (!S.sel) { S.res = null; paint(); return; }
  const seq = ++S.seq;
  let r;
  try { r = await call('render', S.sel, mode(), opt()); } catch (err) { r = { error: '转换失败' }; }
  if (seq !== S.seq) return;
  if (!r || r.error) { toast((r && r.error) || '转换失败', true); S.res = null; }
  else S.res = r;
  paint();
  if (S.res && !S.costs) {
    clearTimeout(costTimer);
    costTimer = setTimeout(async () => {
      const id = S.sel, m = mode();
      const list = await call('costs', id, m, opt()).catch(() => []);
      if (id !== S.sel || m !== mode()) return;
      S.costs = {};
      (list || []).forEach(([l, b]) => { S.costs[l] = b; });
      paintDerived();
    }, 260);
  }
}

function paint() {
  paintStats();
  if (!S.dragging) paintStage();
  paintDerived();
  const r = S.res, badge = $('#check-badge');
  badge.hidden = !r;
  if (r) {
    badge.className = 'badge ' + (r.ok ? 'ok' : 'bad');
    badge.innerHTML = svg(r.ok ? 'check' : 'alert') + (r.ok ? '回读一致' : '校验有问题');
    badge.title = r.ok ? '把写出来的富文本读回去，和要画的图逐格相同' : r.problems.join('；');
    badge.firstChild.style.cssText = 'width:11px;height:11px';
  }
  const it = item(S.sel);
  $('#preview-name').textContent = it ? `${it.name} · ${it.w} × ${it.h}` : '';
  ['#act-copy', '#act-save', '#act-csharp'].forEach(s => { $(s).disabled = !r || S.busy; });
  $('#btn-all').disabled = !S.items.length || S.busy;
}

function paintStats() {
  const saved = S.items.filter(i => S.saved[i.id]).length;
  $('#st-images').innerHTML = S.items.length + '<small>张</small>';
  $('#st-images-foot').innerHTML = S.items.length ? (saved ? `<span class="good">已保存 ${saved} 张</span>` : '还没有保存') : '还没有图片';
  $('#list-count').textContent = S.items.length;
  const r = S.res;
  if (!r) {
    $('#st-grid').textContent = '—'; $('#st-grid-foot').textContent = '选一张图片看结果';
    $('#st-bytes').textContent = '—'; $('#st-bytes-note').textContent = 'UTF-8 字节'; $('#st-meter').className = 'meter'; $('#st-meter').firstChild.style.width = '0';
    $('#st-colours').textContent = '—'; $('#st-colours-foot').textContent = '颜色标签只在变化处写';
    $('#foot-left').textContent = S.items.length ? '' : '加入图片后，这里显示转换效果'; $('#foot-right').textContent = '';
    return;
  }
  const st = r.stats, hint = r.mode === 'hint';
  $('#st-grid').innerHTML = `${r.cols} × ${r.rows}`;
  $('#st-grid-foot').textContent = `共 ${fmt(st.cells)} 格 · 画出 ${fmt(st.visible)} 格`;
  const budget = hint ? opt().budget : S.limit, pct = st.bytes / budget;
  $('#st-bytes').innerHTML = fmtBytes(st.bytes);
  $('#st-bytes').title = fmt(st.bytes) + ' 字节（UTF-8），' + fmt(st.chars) + ' 个字符';
  const meter = $('#st-meter');
  meter.className = 'meter' + (pct > 1 ? ' over' : pct > .85 ? ' warn' : '');
  meter.firstChild.style.width = Math.min(100, pct * 100) + '%';
  $('#st-bytes-note').className = pct > 1 ? 'bad' : '';
  $('#st-bytes-note').textContent = pct > 1 ? `超出 ${fmt(st.bytes - budget)} 字节` : `${hint ? '预算' : 'Hint 上限'}的 ${Math.round(pct * 100)}%`;
  $('#st-colours').innerHTML = st.colours + '<small>色</small>';
  $('#st-colours-foot').textContent = `${fmt(st.tags)} 个标签` + (st.partial ? ` · 半透明 ${fmt(st.partial)} 格` : '');
  $('#foot-left').innerHTML = `<b>${fmt(st.bytes)}</b> 字节 · ${fmt(st.chars)} 字符 · 透明 ${fmt(st.transparent)} 格${hint ? '（已跳过，不占字节）' : ''}`;
  $('#foot-right').textContent = hint && r.layout ? `每像素 ${+r.layout.pixel.toFixed(2)} px` : `格子宽高比 ${+(+opt().cell_aspect).toFixed(2)} : 1`;
}

function paintStage() {
  const stage = $('#stage'), r = S.res;
  stage.classList.toggle('picking', S.picking && S.tab === 'source');
  $('#swatches').style.visibility = S.tab === 'art' ? 'visible' : 'hidden';
  if (!S.items.length) {
    stage.innerHTML = `<div class="empty">${svg('image')}<h3>还没有图片</h3><p>把图片拖进窗口，或点右上角的「添加图片」。<br>选中一张后，改右边的参数会马上看到效果。</p></div>`;
    return;
  }
  if (S.tab === 'source') return paintSource();
  if (!r) { stage.innerHTML = `<div class="empty">${svg('image')}<h3>正在转换…</h3></div>`; return; }
  if (S.tab === 'code') {
    const body = esc(r.head).replace(/&lt;(#[0-9A-Fa-f]+)&gt;/g, '<span class="c">&lt;$1&gt;</span>').replace(/&lt;\/?[a-z\-]+(=[^&]*)?&gt;/g, m => `<span class="t">${m}</span>`).replace(/[█■]+/g, m => `<span class="b">${m}</span>`);
    stage.innerHTML = `<pre class="code">${body}${r.length > r.head.length ? `<span class="more">…只显示前 ${fmt(r.head.length)} 个字符，全文共 ${fmt(r.length)} 个字符。点下面的「复制富文本」拿到完整内容。</span>` : ''}</pre>`;
    return;
  }
  if (S.tab === 'screen' && r.layout) {
    const L = r.layout, guide = (L.screen - 1200) / 2;
    stage.innerHTML = `<div class="stage-pad"><div class="screen" id="screen">
      <div class="textarea-guide" style="left:${guide / L.screen * 100}%;width:${1200 / L.screen * 100}%"></div>
      <div class="guide-label">虚线之间是 1200 宽的文字区 · 画布 ${Math.round(L.screen)} × 1080</div>
      <div class="icon-box" id="icon-box" title="拖动改位置"><img src="${r.png}" draggable="false"></div>
      <div class="coords" id="coords"></div></div></div>`;
    placeIcon(L);
    fitStage();
    return;
  }
  stage.innerHTML = `<div class="stage-pad"><div class="art bg-${S.cfg.preview_bg}" id="art"><img src="${r.png}" draggable="false" alt=""></div></div>`;
  fitStage();
}

function placeIcon(L) {
  const box = $('#icon-box');
  if (!box) return;
  box.style.left = L.left / L.screen * 100 + '%';
  box.style.top = L.top / 1080 * 100 + '%';
  box.style.width = L.width / L.screen * 100 + '%';
  box.style.height = L.height / 1080 * 100 + '%';
  $('#coords').textContent = `左 ${Math.round(L.left)} · 顶 ${Math.round(L.top)} · ${Math.round(L.width)} × ${Math.round(L.height)}`;
}

/** 按预览区大小摆放结果图：尽量整数倍放大，像素边缘才干净。 */
function fitStage() {
  const stage = $('#stage'), r = S.res;
  if (!stage || !r) return;
  const w = stage.clientWidth - 36, h = stage.clientHeight - 36;
  if (w <= 0 || h <= 0) return;
  const art = $('#art'), screen = $('#screen');
  if (art) {
    const ca = r.mode === 'general' ? (+opt().cell_aspect || 1) : 1;
    let s = Math.min(w / (r.cols * ca), h / r.rows);
    if (s >= 2 && Math.floor(s) / s >= .8) s = Math.floor(s);      // 整数倍不会浪费太多地方时才取整
    art.style.width = Math.max(1, Math.round(r.cols * ca * s)) + 'px';
    art.style.height = Math.max(1, Math.round(r.rows * s)) + 'px';
  }
  if (screen && r.layout) {
    const ratio = r.layout.screen / 1080, sw2 = Math.min(w, h * ratio);
    screen.style.width = Math.floor(sw2) + 'px';
    screen.style.height = Math.floor(sw2 / ratio) + 'px';
  }
}

async function paintSource() {
  const stage = $('#stage'), id = S.sel;
  if (!id) return;
  if (!S.sources[id]) {
    stage.innerHTML = `<div class="empty">${svg('image')}<h3>正在读原图…</h3></div>`;
    const src = await call('source', id).catch(() => null);
    if (!src) return;
    S.sources = { [id]: src };
    if (S.sel !== id || S.tab !== 'source') return;
  }
  stage.innerHTML = `${S.picking ? `<div class="pick-tip">${svg('pipette')}在图上点一下背景，取那里的颜色（Esc 取消）</div>` : ''}<div class="stage-pad"><img class="source-img" id="source-img" src="${S.sources[id].url}" draggable="false" alt=""></div>`;
}

function startPick() {
  if (!S.sel) return toast('先选一张图片', true);
  S.picking = !S.picking;
  if (S.picking) setTab('source'); else paintStage();
  syncSettings();
}
async function pickAt(e) {
  const img = $('#source-img');
  if (!img || !S.picking) return;
  const b = img.getBoundingClientRect();
  const u = (e.clientX - b.left) / b.width, v = (e.clientY - b.top) / b.height;
  if (u < 0 || u > 1 || v < 0 || v > 1) return;
  const c = await call('pick_colour', S.sel, u, v);
  if (c === '') return toast('这里本来就是透明的，换个有颜色的地方点', true);
  if (!c) return;
  const o = opt();
  o.bg_mode = 'color'; o.bg_color = c;
  S.picking = false; S.costs = null;
  setTab('art');
  syncSettings(); schedule(0); saveSoon();
  toast('背景色设为 ' + c);
}

function setTab(tab) {
  S.tab = tab;
  if (tab !== 'source') S.picking = false;
  $$('#tabs button[data-tab]').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  paintStage();
  const pick = $('#pick');
  if (pick) pick.classList.toggle('on', S.picking);
}

// 「屏幕位置」里拖动图标
function bindDrag() {
  const stage = $('#stage');
  let start = null;
  stage.addEventListener('pointerdown', e => {
    const box = e.target.closest('#icon-box');
    if (!box || !S.res || !S.res.layout) return;
    const L = S.res.layout, rect = $('#screen').getBoundingClientRect();
    start = { x: e.clientX, y: e.clientY, left: L.left, top: L.top, k: L.screen / rect.width };
    S.dragging = true;
    box.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  stage.addEventListener('pointermove', e => {
    if (!start) return;
    const L = S.res.layout, o = opt();
    L.left = Math.round(clamp(start.left + (e.clientX - start.x) * start.k, -L.width / 2, L.screen - L.width / 2));
    L.top = Math.round(clamp(start.top + (e.clientY - start.y) * start.k, -L.height / 2, 1080 - L.height / 2));
    o.x = Math.round(o.anchor === 'center' ? L.left + L.width / 2 - L.screen / 2 : o.anchor === 'right' ? L.screen - L.left - L.width : L.left);
    o.y = L.top;
    placeIcon(L);
    $$('#settings [data-key=x]').forEach(el => { el.value = o.x; });
    $$('#settings [data-key=y]').forEach(el => { el.value = o.y; });
  });
  const end = () => {
    if (!start) return;
    start = null; S.dragging = false;
    schedule(0); saveSoon();
  };
  stage.addEventListener('pointerup', end);
  stage.addEventListener('pointercancel', end);
  stage.addEventListener('click', e => { if (S.picking && S.tab === 'source') pickAt(e); });
}

// ------------------------------------------------------------ 图片列表
function paintList() {
  const list = $('#list'), has = S.items.length > 0;
  list.hidden = !has; $('#dropzone').hidden = has; $('#list-foot').hidden = !has; $('#btn-clear').hidden = !has;
  list.innerHTML = S.items.map(i => {
    const sv = S.saved[i.id];
    const small = sv ? (sv.ok ? `<small class="saved"><span class="dot"></span>已保存 · ${fmtBytes(sv.bytes)}${sv.over ? ' · 超预算' : ''}</small>` : `<small class="failed"><span class="dot"></span>${esc(sv.error || '有问题')}</small>`) : `<small>${i.w} × ${i.h}</small>`;
    return `<div class="item${i.id === S.sel ? ' selected' : ''}" data-id="${i.id}" title="${esc(i.name)}" role="button" tabindex="0">
      <span class="thumb"><img src="${i.thumb}" alt=""></span><span class="item-text"><strong>${esc(i.name)}</strong>${small}</span>
      <button class="remove" data-remove="${i.id}" title="移出列表">${svg('x')}</button></div>`;
  }).join('');
}
function select(id) {
  if (id === S.sel) return;
  S.sel = id; S.costs = null; S.res = null; S.picking = false;
  paintList();
  if (S.tab === 'source') paintStage();
  schedule(0);
}
function onAdded(result) {
  const added = (result && result.added) || [], failed = (result && result.failed) || [];
  added.forEach(i => { if (!item(i.id)) S.items.push(i); });
  if (added.length && !S.sel) S.sel = added[0].id;
  else if (added.length === 1) S.sel = added[0].id;
  paintList(); paintStats();
  if (added.length) { S.costs = null; schedule(0); }
  if (failed.length) toast(`${failed.length} 个文件读不了：${failed.slice(0, 3).join('、')}`, true);
  else if (added.length) toast(`加入 ${added.length} 张图片`);
  else toast('没有新的图片（已经在列表里，或不是支持的格式）', true);
}
async function removeItems(ids) {
  await call('remove', ids);
  S.items = S.items.filter(i => !ids.includes(i.id));
  ids.forEach(id => { delete S.saved[id]; });
  if (ids.includes(S.sel)) { S.sel = S.items.length ? S.items[0].id : null; S.res = null; S.costs = null; }
  paintList(); schedule(0);
}
async function addFiles() {
  if (S.desktop) return onAdded(await call('pick_files'));
  $('#file-input').click();
}
function uploadFiles(files) {
  const list = Array.from(files || []);
  if (!list.length) return;
  const total = { added: [], failed: [] };
  let left = list.length;
  list.forEach(f => {
    const reader = new FileReader();
    reader.onload = async () => {
      const r = await call('upload', f.name, reader.result).catch(() => ({ added: [], failed: [f.name] }));
      total.added.push(...r.added); total.failed.push(...r.failed);
      if (--left === 0) onAdded(total);
    };
    reader.readAsDataURL(f);
  });
}

// ------------------------------------------------------------ 输出
function paintOutdir() {
  const d = (S.cfg.outdir || '').trim();
  const el = $('#outdir-text');
  el.textContent = d ? '‎输出到 ' + d : '输出到每张图片旁边的 richtext_out 文件夹';
  el.title = d || '';
  $('#sw-preview').classList.toggle('on', !!S.cfg.preview);
  $('#btn-outdir-reset').hidden = !d;
}
async function saveOne(id) {
  const r = await call('save', id, mode(), opt(), S.cfg.outdir, S.cfg.preview).catch(e => ({ ok: false, error: '保存失败' }));
  const budget = mode() === 'hint' ? opt().budget : S.limit;
  S.saved[id] = { ok: !!r.ok, bytes: r.bytes || 0, over: (r.bytes || 0) > budget, error: r.error || (r.problems || []).join('；'), folder: r.folder };
  return r;
}
async function act(kind) {
  if (!S.sel || S.busy) return;
  if (kind === 'save') {
    const r = await saveOne(S.sel);
    paintList(); paintStats();
    return r.ok ? toast(`已保存 ${r.file}（${fmt(r.bytes)} 字节）`) : toast(r.error || '保存了，但校验有问题', true);
  }
  const r = await call('copy', S.sel, mode(), opt(), kind === 'csharp' ? 'csharp' : 'text').catch(() => ({ ok: false }));
  if (!r.ok) return toast('复制失败，剪贴板可能被别的程序占着', true);
  toast(kind === 'csharp' ? `已复制成 C# 字符串（${fmt(r.chars)} 个字符）` : `已复制富文本（${fmt(r.bytes)} 字节）`);
}
async function convertAll() {
  if (!S.items.length || S.busy) return;
  S.busy = true;
  const label = $('#btn-all span'), n = S.items.length;
  let bad = 0, over = 0;
  paint();
  for (let k = 0; k < n; k++) {
    label.textContent = `正在转换 ${k + 1} / ${n}`;
    const id = S.items[k].id;
    const r = await saveOne(id);
    if (!r.ok) bad++; else if (S.saved[id].over) over++;
    paintList(); paintStats();
  }
  label.textContent = '全部转换';
  S.busy = false;
  paint();
  if (bad) toast(`转完 ${n} 张，其中 ${bad} 张有问题`, true);
  else toast(`已保存 ${n} 张` + (over ? `，${over} 张超过字节预算` : ''), over > 0);
}

// ------------------------------------------------------------ 模式和说明
function setMode(m) {
  S.cfg.mode = m === 'hint' ? 'hint' : 'general';
  const info = MODES[S.cfg.mode];
  $$('#nav-mode button').forEach(b => b.classList.toggle('active', b.dataset.mode === S.cfg.mode));
  $('#crumb').textContent = info.name; $('#eyebrow').textContent = info.eyebrow; $('#title').textContent = info.name; $('#subtitle').textContent = info.sub;
  $('#tab-screen').hidden = S.cfg.mode !== 'hint';
  if (S.tab === 'screen' && S.cfg.mode !== 'hint') S.tab = 'art';
  $$('#tabs button[data-tab]').forEach(b => b.classList.toggle('active', b.dataset.tab === S.tab));
  $('#act-csharp').hidden = false;
  S.costs = null; S.res = null; S.picking = false;
  buildSettings();
  schedule(0);
}

function openHelp() {
  const root = $('#overlay-root');
  root.innerHTML = `<div class="overlay"><div class="modal" role="dialog" aria-label="使用说明">
    <div class="modal-head"><h2><span class="tag">V${esc(S.version)}</span>使用说明</h2><button class="icon-btn" data-close>${svg('x')}</button></div>
    <div class="modal-body">
      <h3>怎么用</h3>
      <ul><li>把图片或文件夹拖进窗口，或点「添加图片」。</li><li>左边选一张，右边改参数，中间马上看到效果和字节数。</li><li>「复制富文本」直接贴进游戏或插件；「全部转换」把列表里的图都存成文件。</li></ul>
      <h3>通用图片</h3>
      按 <code>&lt;size=N%&gt;&lt;line-height=N%&gt;</code> 排版，每格一个 █，每行格数相同，居中显示也不会错位。透明的格子是全透明的 █。和旧版 V1.2 的排版方式一样，但颜色标签改成了短写法 <code>&lt;#RGB&gt;</code>，同样的图大约小四成。
      <h3>hint图标</h3>
      给 SCP:SL 的 Hint 用。每行 <code>&lt;line-height=0&gt;</code> 加自己的 <code>&lt;voffset&gt;</code>，<code>&lt;mspace&gt;</code> 固定格宽，透明处用 <code>&lt;space&gt;</code> 跳过，不占字节。位置按 1080 高的画布填，「屏幕位置」页里可以直接拖。单条 Hint 上限 65534 字节，「体积」卡片会提示占了多少。
      <h3>去背景</h3>
      「自动」取图片四边最常见的颜色；「指定」可以点吸管到原图上取色。容差越大去得越多。默认只去和边缘连通的部分，图案里面的同色区域会保留。
      <h3>显示</h3>
      右上角可以调界面缩放（50%–200%，也可以按住 Ctrl 滚滚轮）和窗口大小。窗口变窄时布局会自动换成紧凑或窄屏样式。
      <h3>命令行</h3>
      <code>python img2richtext.py 图片 --mode hint --bg auto</code>；旧参数都还能用，<code>--legacy</code> 输出和 V1.2 完全相同的内容。
    </div>
    <div class="modal-footer"><button class="btn dark" data-close>知道了</button></div></div></div>`;
  root.onclick = e => { if (e.target.classList.contains('overlay') || e.target.closest('[data-close]')) root.innerHTML = ''; };
}

// ------------------------------------------------------------ 事件
function bind() {
  $('#nav-mode').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { setMode(b.dataset.mode); saveSoon(); } });
  $('#nav-help').addEventListener('click', openHelp);
  $('#nav-folder').addEventListener('click', async () => { if (!await call('open_folder', S.sel, S.cfg.outdir)) toast('还没有输出文件夹，先保存一张', true); });
  $('#btn-add').addEventListener('click', addFiles);
  $('#btn-add2').addEventListener('click', addFiles);
  $('#btn-add-folder').addEventListener('click', async () => onAdded(await call('pick_folder')));
  $('#btn-all').addEventListener('click', convertAll);
  $('#btn-clear').addEventListener('click', () => removeItems(S.items.map(i => i.id)));
  $('#file-input').addEventListener('change', e => { uploadFiles(e.target.files); e.target.value = ''; });
  $('#list').addEventListener('click', e => {
    const rm = e.target.closest('[data-remove]');
    if (rm) return removeItems([rm.dataset.remove]);
    const it = e.target.closest('.item');
    if (it) select(it.dataset.id);
  });
  $('#tabs').addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.tab) setTab(b.dataset.tab);
    else if (b.dataset.bg) { S.cfg.preview_bg = b.dataset.bg; paintSwatches(); paintStage(); saveSoon(); }
  });
  $('#act-copy').addEventListener('click', () => act('copy'));
  $('#act-save').addEventListener('click', () => act('save'));
  $('#act-csharp').addEventListener('click', () => act('csharp'));
  $('#sw-preview').parentElement.addEventListener('click', () => { S.cfg.preview = !S.cfg.preview; paintOutdir(); saveSoon(); });
  $('#btn-outdir').addEventListener('click', async () => {
    const d = S.desktop ? await call('pick_outdir') : prompt('输出文件夹的完整路径：', S.cfg.outdir || '');
    if (d) { S.cfg.outdir = d; paintOutdir(); saveSoon(); }
  });
  $('#btn-outdir-reset').addEventListener('click', () => { S.cfg.outdir = ''; paintOutdir(); saveSoon(); });
  $('#zoom-in').addEventListener('click', () => setZoom(S.cfg.ui_scale + 10));
  $('#zoom-out').addEventListener('click', () => setZoom(S.cfg.ui_scale - 10));
  $('#zoom-value').addEventListener('click', e => openDisplay(e.currentTarget.parentElement));
  $('#btn-display').addEventListener('click', e => openDisplay(e.currentTarget));
  $('#btn-display-side').addEventListener('click', e => openDisplay(e.currentTarget));
  document.addEventListener('pointerdown', e => { if ($('.popover') && !e.target.closest('.popover') && !e.target.closest('#btn-display,#btn-display-side,.zoomer')) closePopover(); });

  window.addEventListener('resize', layout);
  window.addEventListener('wheel', e => { if (e.ctrlKey) { e.preventDefault(); setZoom(S.cfg.ui_scale + (e.deltaY < 0 ? 5 : -5)); } }, { passive: false });
  window.addEventListener('keydown', e => {
    const typing = /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName);
    if (e.ctrlKey && (e.key === '=' || e.key === '+')) { e.preventDefault(); setZoom(S.cfg.ui_scale + 10); }
    else if (e.ctrlKey && e.key === '-') { e.preventDefault(); setZoom(S.cfg.ui_scale - 10); }
    else if (e.ctrlKey && e.key === '0') { e.preventDefault(); setZoom(100); }
    else if (e.key === 'Escape') { closePopover(); $('#overlay-root').innerHTML = ''; if (S.picking) { S.picking = false; setTab('art'); syncSettings(); } }
    else if (!typing && (e.key === 'ArrowDown' || e.key === 'ArrowUp') && S.items.length) {
      e.preventDefault();
      const k = S.items.findIndex(i => i.id === S.sel) + (e.key === 'ArrowDown' ? 1 : -1);
      select(S.items[clamp(k, 0, S.items.length - 1)].id);
      const el = $('.item.selected'); if (el) el.scrollIntoView({ block: 'nearest' });
    } else if (!typing && e.key === 'Delete' && S.sel) removeItems([S.sel]);
  });

  // 拖放：桌面窗口里路径由 Python 那边接；浏览器模式把文件内容传上去
  const veil = $('#veil');
  let depth = 0;
  window.addEventListener('dragenter', e => { if (e.dataTransfer && Array.from(e.dataTransfer.types).includes('Files')) { depth++; veil.classList.add('show'); } });
  window.addEventListener('dragleave', () => { depth = Math.max(0, depth - 1); if (!depth) veil.classList.remove('show'); });
  window.addEventListener('dragover', e => e.preventDefault());
  window.addEventListener('drop', e => {
    e.preventDefault(); depth = 0; veil.classList.remove('show');
    if (!S.desktop && e.dataTransfer) uploadFiles(e.dataTransfer.files);
  });
  bindSettings();
  bindDrag();
}
const paintSwatches = () => $$('#swatches button').forEach(b => b.classList.toggle('active', b.dataset.bg === S.cfg.preview_bg));

// ------------------------------------------------------------ 启动
async function start() {
  hydrate(document);
  await bridgeReady();
  const st = await call('state');
  S.cfg = st.config; S.limit = st.limit; S.levels = st.levels; S.aspects = st.aspects; S.desktop = !!st.desktop; S.version = st.version;
  S.items = st.items || [];
  if (S.items.length) S.sel = S.items[0].id;
  if (!S.cfg.ui_scale) S.cfg.ui_scale = 100;
  const want = /tab=(\w+)/.exec(location.hash || '');
  if (want) S.tab = want[1];
  $('#ver-line').textContent = 'V' + st.version + ' · 本机运行';
  $('#ver-foot').textContent = 'V' + st.version;
  $('#btn-add-folder').hidden = !S.desktop;
  applyTheme();
  bind();
  setZoom(S.cfg.ui_scale, true);
  setMode(S.cfg.mode);
  paintSwatches(); paintOutdir(); paintList(); paint();
}
window.app = { onAdded, state: S };
start();
})();
