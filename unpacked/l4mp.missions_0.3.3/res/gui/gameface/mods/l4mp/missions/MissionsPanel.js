// L4mp Missions 0.3.3 (test). Shows the personal missions the game reports as active. Read only.
// Own block on the right of the garage; the "-" button folds it into a small badge; the choice is remembered.
(function () {
    'use strict';
    const ID = 'l4mp-ms-block', STYLE_ID = 'l4mp-ms-style', FEATURE = 'l4mp_missions_panel';
    const T = {
        en: { ttl: 'Missions', suits: 'Suitable', lvl: 'Tier', dv: 'Different vehicles' },
        pl: { ttl: 'Misje', suits: 'Pasuje', lvl: 'Poziom', dv: 'R\u00f3\u017cne pojazdy' },
        de: { ttl: 'Missionen', suits: 'Geeignet', lvl: 'Stufe', dv: 'Verschiedene Fahrzeuge' },
        ru: { ttl: '\u041c\u0438\u0441\u0441\u0438\u0438', suits: '\u041f\u043e\u0434\u0445\u043e\u0434\u0438\u0442', lvl: '\u0423\u0440\u043e\u0432\u0435\u043d\u044c', dv: '\u0420\u0430\u0437\u043d\u044b\u0435 \u043c\u0430\u0448\u0438\u043d\u044b' },
        et: { ttl: 'Missioonid', suits: 'Sobib', lvl: 'Tase', dv: 'Erinevate s\u00f5idukitega' }
    };
    // The word between alternative missions, in the game's language.
    const OR_W = { en: 'OR', et: 'V\u00d5I', de: 'ODER', pl: 'LUB', ru: '\u0418\u041b\u0418', fr: 'OU', es: 'O', it: 'O', pt: 'OU', cs: 'NEBO', sk: 'ALEBO', tr: 'VEYA', uk: '\u0410\u0411\u041e', sv: 'ELLER', fi: 'TAI', hu: 'VAGY', ro: 'SAU', bg: '\u0418\u041b\u0418', lt: 'ARBA', lv: 'VAI', nl: 'OF', da: 'ELLER', no: 'ELLER', nb: 'ELLER', el: '\u0389' , zh: '\u6216', ko: '\ub610\ub294', ja: '\u307e\u305f\u306f' };
    const FONT = "Roboto,'Liberation Sans Narrow',Arial,sans-serif";
    let data = null, lastText = '', folded = false, open = {}, timer = null, lastKey = '';
    try { folded = window.localStorage.getItem('l4mp_ms_folded') === '1'; } catch (e) {}

    // Up to 900 px page height the small compact panel is used (own sizes, text never below 13 px); above that the earlier panel.
    // Each condition of the mission on its own lines; between two different conditions the word OR (a mission with more than one condition lets the player pick one).
    function textHtml(text, lang) {
        if (!text) return '';
        const parts = String(text).split(/\n+/).map(x => strip(x)).filter(x => x);
        let o = '';
        parts.forEach((x, i) => { if (i) o += '<div class="or">' + esc(OR_W[lang] || OR_W.en) + '</div>'; o += '<div class="tx">' + esc(x) + '</div>'; });
        return o;
    }
    function compact() { return window.innerHeight <= 900; }
    function scale() {
        if (compact()) return 0.92;
        const f = window.innerHeight / 1440;
        return (f > 0.2 && f < 8) ? Math.max(0.85, f) : 1;
    }
    // Space the garage keeps free at the bottom (tank filter + tank carousel), measured from screenshots at 768/900/1080/1440 px height.
    function bottomClear() {
        const h = window.innerHeight, T = [[768, 222], [900, 266], [1080, 289], [1440, 335]];
        if (h <= T[0][0]) return T[0][1] * h / T[0][0];
        for (let i = 1; i < T.length; i++) {
            if (h <= T[i][0]) { const a = T[i - 1], b = T[i]; return a[1] + (b[1] - a[1]) * (h - a[0]) / (b[0] - a[0]); }
        }
        return T[3][1] * h / T[3][0];
    }
    function lscale() { const f = window.innerHeight / 1440; return (f > 0.2 && f < 8) ? f : 1; }
    const strip = s => String(s == null ? '' : s).replace(/<[^>]*>/g, '');
    const px = (n, f) => Math.max(1, Math.round(n * f)) + 'px';
    const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

    function bridge() {
        try {
            const ids = window.subViews.ids();
            let found = null;
            ids.forEach(id => {
                const sv = window.subViews.get(id);
                if (!found && sv && sv.model && sv.model.L4mpMissionsModel) found = sv.model.L4mpMissionsModel;
            });
            return found;
        } catch (e) { return null; }
    }
    function read() {
        const b = bridge();
        if (!b) return false;
        let t = '';
        try { t = String(b.payload); } catch (e) { return false; }
        if (t === lastText) return false;
        lastText = t;
        try { data = JSON.parse(t); } catch (e) { data = null; }
        if (!uiLoaded && data && data.ui) {
            uiLoaded = true;
            if (data.ui.pos) pos = data.ui.pos;
            if (data.ui.bf) bf = data.ui.bf;
        }
        return true;
    }
    function cssCompact(f) {
        const p = n => px(n, f), t = n => Math.max(13, Math.round(n * f)) + 'px';
        const F = "Roboto,'Liberation Sans Narrow',Arial,sans-serif;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility";
        return `#${ID}{position:fixed;right:${p(50)};top:${px(770, lscale())};width:${p(232)};z-index:10000;font-family:${F};color:#ffffff;user-select:none;pointer-events:auto}
#${ID} .blk{background:rgba(8,11,24,.80);text-shadow:0 1px 1px rgba(0,0,0,.75);border-top:1px solid rgba(255,255,255,.28);border-bottom:1px solid rgba(255,255,255,.28);box-sizing:border-box;padding:${p(5)} 0 ${p(3)} 0;margin-bottom:${p(6)}}
#${ID} .hd{display:flex;align-items:center;padding:0 ${p(8)};height:${p(24)};margin-bottom:${p(3)}}
#${ID} .tag{flex:none;width:${p(20)};height:${p(20)};background:#0d0f14;border:1px solid #3a3f50;color:#6df07f;font-weight:700;font-size:${t(13)};text-align:center;line-height:${p(20)};margin-right:${p(7)}}
#${ID} .ttl{font-size:${t(14)};font-weight:700;color:#ffffff;flex-grow:1;min-width:0;letter-spacing:0}
#${ID} .opn{font-size:${t(14)};color:#ffcf7a;font-weight:700;white-space:nowrap;letter-spacing:0}
#${ID} .mn{flex:none;width:${p(18)};height:${p(18)};border:1px solid rgba(255,255,255,.4);text-align:center;line-height:${p(17)};font-size:${t(14)};color:#f0e9da;cursor:pointer;margin-left:${p(7)}}
#${ID} .it{border-top:1px solid rgba(255,255,255,.14);cursor:pointer}
#${ID} .ln{display:flex;align-items:center;height:${p(24)};padding:0 ${p(8)} 0 ${p(7)};border-left:${p(3)} solid transparent}
#${ID} .it.sel .ln{border-left-color:#ffb04f;background:rgba(255,176,79,.12)}
#${ID} .nm{flex:1 1 0;min-width:0;font-size:${t(14)};font-weight:700;color:#ffffff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;letter-spacing:0}
#${ID} .vs{flex:none;display:flex;align-items:center;margin-left:${p(6)}}
#${ID} .vs i,#${ID} .vi i{display:block;box-sizing:border-box;width:${p(11)};height:${p(11)};margin-left:${p(3)};border:1px solid rgba(255,255,255,.7)}
#${ID} .vs i:first-child{margin-left:0}
#${ID} i.ok{background:#5df07a;border-color:#5df07a}
#${ID} .pg{flex:none;font-size:${t(14)};color:#ffcf7a;font-weight:700;margin-left:${p(8)};min-width:${p(30)};text-align:right;letter-spacing:0}
#${ID} .ar{flex:none;width:0;height:0;margin-left:${p(8)};border-style:solid;border-color:transparent transparent transparent #e8e1d3;border-width:${p(5)} 0 ${p(5)} ${p(7)}}
#${ID} .it.sel .ar{border-color:#ffb04f transparent transparent transparent;border-width:${p(7)} ${p(5)} 0 ${p(5)};margin-left:${p(7)};margin-right:${p(-1)}}
#${ID} .dt{display:none;padding:${p(3)} ${p(8)} ${p(7)} ${p(9)};border-left:${p(3)} solid #ffb04f;background:rgba(255,176,79,.07)}
#${ID} .it.sel .dt{display:block}
#${ID} .tx{font-size:${t(14)};line-height:${p(17)};color:#ffffff;font-weight:400}
#${ID} .or{font-size:${t(13)};line-height:${p(17)};color:#ffcf7a;font-weight:700;text-align:center;letter-spacing:1px;border-top:1px solid rgba(255,255,255,.18);margin:${p(2)} 0 ${p(1)} 0;padding-top:${p(1)}}
#${ID} .vh{margin-top:${p(5)}}
#${ID} .lb{display:flex;align-items:center;font-size:${t(14)};color:#e6ecf6;line-height:${p(19)};font-weight:400}
#${ID} .lb b{margin-left:${p(8)};color:#ffcf7a;font-weight:700}
#${ID} .vi{display:flex;margin-left:${p(8)}}
#${ID} .vi i{margin-left:0;margin-right:${p(3)}}
#${ID} .vr{display:flex;align-items:center;min-height:${p(18)};font-size:${t(14)};color:#ffffff;font-weight:400}
#${ID} .vr i{flex:none;display:block;box-sizing:border-box;width:${p(11)};height:${p(11)};margin-right:${p(7)};border:1px solid rgba(255,255,255,.7)}
#${ID} .chip{display:flex;align-items:center;padding:0 ${p(8)};height:${p(30)};cursor:pointer;font-size:${t(14)};font-weight:700;color:#ffffff;background:rgba(10,14,30,.70);border-top:1px solid rgba(255,255,255,.28);border-bottom:1px solid rgba(255,255,255,.28)}
#${ID} .chip .tag{margin-right:${p(7)}}
#${ID} .chip .ar{border:0;width:auto;height:auto;color:#d3dbe8;font-size:${t(14)};margin-left:${p(8)}}`;
    }
    function css(f) {
        if (compact()) return cssCompact(f);
        const p = n => px(n, f);
        return `#${ID}{position:fixed;right:${p(50)};top:${px(770, lscale())};width:${p(317)};z-index:10000;font-family:${FONT};color:#ece6da;user-select:none;pointer-events:auto}
#${ID} .blk{background:rgba(12,16,34,.5);text-shadow:0 1px 2px rgba(0,0,0,.85),0 0 3px rgba(0,0,0,.6);border-top:1px solid rgba(255,255,255,.25);border-bottom:1px solid rgba(255,255,255,.25);box-sizing:border-box;padding:${p(8)} 0;margin-bottom:${p(6)}}
#${ID} .hd{display:flex;align-items:center;padding:0 ${p(12)};margin-bottom:${p(6)}}
#${ID} .tag{flex:none;width:${p(24)};height:${p(24)};background:#111;border:1px solid #3a3f50;color:#58e06a;font-weight:bold;font-size:${p(15)};text-align:center;line-height:${p(24)};margin-right:${p(8)}}
#${ID} .ttl{font-size:${p(17)};font-weight:bold;color:#f3ecdf;flex-grow:1;min-width:0}
#${ID} .opn{font-size:${p(16)};color:#f0b45c;font-weight:bold;white-space:nowrap}
#${ID} .mn{flex:none;width:${p(22)};height:${p(22)};border:1px solid rgba(255,255,255,.35);text-align:center;line-height:${p(21)};font-size:${p(17)};color:#e8e1d3;cursor:pointer;margin-left:${p(8)}}
#${ID} .it{border-top:1px solid rgba(255,255,255,.12);cursor:pointer}
#${ID} .ln{display:flex;align-items:center;min-height:${p(30)};padding:0 ${p(12)} 0 ${p(9)};border-left:${p(3)} solid transparent}
#${ID} .it.sel .ln{border-left-color:#f0a34a;background:rgba(240,163,74,.10)}
#${ID} .ch{flex:none;width:${p(12)};font-size:${p(14)};color:#b9c3d6;text-align:center;margin-right:${p(8)}}
#${ID} .nm{flex:1 1 0;min-width:0;font-size:${p(17)};font-weight:bold;color:#f3ecdf;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#${ID} .nm small{font-size:${p(15)};font-weight:normal;color:#b9c3d6;margin-left:${p(6)}}
#${ID} .pg{flex:none;font-size:${p(16)};color:#f0b45c;font-weight:bold;margin-left:${p(8)}}
#${ID} .dt{display:none;padding:${p(2)} ${p(12)} ${p(8)} ${p(9)};border-left:${p(3)} solid #f0a34a;background:rgba(240,163,74,.06)}
#${ID} .it.sel .dt{display:block}
#${ID} .tx{font-size:${p(16)};line-height:1.25;color:#e8e1d3}
#${ID} .or{font-size:${p(15)};line-height:${p(20)};color:#f0b45c;font-weight:700;text-align:center;letter-spacing:1px;border-top:1px solid rgba(255,255,255,.18);margin:${p(4)} 0 ${p(3)} 0;padding-top:${p(2)}}
#${ID} .sb{font-size:${p(15)};line-height:1.25;color:#b9c3d6;margin-top:${p(4)}}
#${ID} .chip{display:flex;align-items:center;padding:0 ${p(12)};height:${p(34)};cursor:pointer;font-size:${p(16)};font-weight:bold;color:#f3ecdf;background:rgba(12,16,34,.5);border-top:1px solid rgba(255,255,255,.25);border-bottom:1px solid rgba(255,255,255,.25)}
#${ID} .chip .ar{color:#b9c3d6;font-size:${p(14)};margin-left:${p(8)}}
#${ID} .vs{flex:none;display:flex;align-items:center;margin-left:${p(8)}}
#${ID} .vs i{display:block;box-sizing:border-box;width:${p(12)};height:${p(12)};margin-left:${p(4)};border:1px solid rgba(255,255,255,.55)}
#${ID} .vs i:first-child{margin-left:0}
#${ID} i.ok{background:#58e06a;border-color:#58e06a}
#${ID} .vh{margin-top:${p(6)}}
#${ID} .lb{display:flex;align-items:center;height:${p(20)};font-size:${p(15)};color:#b9c3d6}
#${ID} .lb b{margin-left:${p(8)};font-size:${p(16)};color:#f0b45c}
#${ID} .vi{display:none}
#${ID} .vr{display:flex;align-items:center;height:${p(22)};font-size:${p(16)};color:#e8e1d3}
#${ID} .vr i{flex:none;display:block;box-sizing:border-box;width:${p(12)};height:${p(12)};margin:0 ${p(8)} 0 ${p(12)};border:1px solid rgba(255,255,255,.55)}
#${ID} .vr.fr{color:#b9c3d6}`;
    }
    let pos = null, drag = null, uiLoaded = false;
    function saveUi() {
        try { window.localStorage.setItem('l4mp_ms_pos', JSON.stringify(pos)); window.localStorage.setItem('l4mp_ms_bf', JSON.stringify(bf)); } catch (x) {}
        const b = bridge();
        if (b) { try { b.onAction({ action: 'ui', ui: JSON.stringify({ pos: pos, bf: bf }) }); } catch (x) {} }
    }
    try { pos = JSON.parse(window.localStorage.getItem('l4mp_ms_pos') || 'null'); } catch (e) { pos = null; }
    function applyPos(root) {
        if (!pos) return;
        const x = Math.min(Math.max(0, pos.x * window.innerWidth), window.innerWidth - 60);
        const y = Math.min(Math.max(0, pos.y * window.innerHeight), window.innerHeight - 40);
        root.style.right = 'auto'; root.style.left = x + 'px'; root.style.top = y + 'px';
    }
    let bf = {}, auto = {};
    try { bf = JSON.parse(window.localStorage.getItem('l4mp_ms_bf') || '{}') || {}; } catch (e) { bf = {}; }
    function render(again) {
        let root = document.getElementById(ID);
        const lines = data && data.lines ? data.lines : [];
        if (!lines.length || (data && data.vis === false)) { if (root) root.style.display = 'none'; return; }
        const f = scale(), tr = T[data.lang] || T.en;
        let st = document.getElementById(STYLE_ID);
        if (!st) { st = document.createElement('style'); st.id = STYLE_ID; document.head.appendChild(st); }
        const c = css(f); if (st.textContent !== c) st.textContent = c;
        if (!root) {
            root = document.createElement('div'); root.id = ID;
            root.addEventListener('mousedown', e => {
                e.stopPropagation();
                const hd = e.target.closest ? e.target.closest('.hd') : null;
                if (hd && !(e.target.closest('.mn')) && e.button === 0) {
                    const r = root.getBoundingClientRect();
                    drag = { dx: e.clientX - r.left, dy: e.clientY - r.top, moved: false };
                }
            }, true);
            root.addEventListener('dblclick', e => {
                if (e.target.closest && e.target.closest('.hd')) {
                    pos = null;
                    saveUi();
                    lastKey = ''; render();
                }
            });
            root.addEventListener('click', onClick);
            document.body.appendChild(root);
            try { console.log('[L4mp] Missions page size ' + window.innerWidth + 'x' + window.innerHeight); } catch (e) {}
        }
        root.style.display = 'block'; root.style.visibility = popoverWas ? 'hidden' : '';
        root.style.top = ''; root.style.left = ''; root.style.right = '';
        applyPos(root);
        let h = '';
        if (folded) {
            h = '<div class="chip" data-a="unfold"><span class="tag">L4</span><span>' + esc(tr.ttl) + '</span><span class="ar">\u25b8</span></div>';
        } else {
            lines.forEach((ln, li) => {
                const isF = !!(bf[ln.id] === undefined ? auto[ln.id] : bf[ln.id]);
                h += '<div class="blk"><div class="hd"><span class="tag">L4</span><span class="ttl">' + esc(tr.ttl) + '</span><span class="opn">' + esc(ln.name) + '</span><span class="mn" data-a="bfold" data-l="' + esc(ln.id) + '">' + (isF ? '+' : '\u2013') + '</span></div>';
                (isF ? [] : (ln.chains || [])).forEach(ch => {
                    const k = ln.id + ':' + ch.id, sel = !!open[k], q = ch.q || {}, cp = compact();
                    const vs = q.vs && typeof q.vs === 'object' ? q.vs : null;
                    let sq = '', vh = '';
                    if (vs) {
                        const u = Array.isArray(vs.u) ? vs.u : [], tot = Math.max(u.length, parseInt(vs.t, 10) || 0), arr = [];
                        for (let i = 0; i < tot; i++) arr.push(i < u.length);
                        sq = '<span class="vs">' + arr.map(x => '<i' + (x ? ' class="ok"' : '') + '></i>').join('') + '</span>';
                        vh = '<div class="vh"><div class="lb">' + esc(tr.dv) + '<span class="vi">' + arr.map(x => '<i' + (x ? ' class="ok"' : '') + '></i>').join('') +
                            '</span><b>' + u.length + (vs.t ? ' / ' + tot : '') + '</b></div>';
                        if (cp) u.forEach(n => { if (n) vh += '<div class="vr"><i class="ok"></i>' + esc(n) + '</div>'; });
                        else for (let i = 0; i < tot; i++) vh += '<div class="vr' + (i < u.length ? '' : ' fr') + '"><i' + (i < u.length ? ' class="ok"' : '') + '></i>' + (i < u.length ? esc(u[i] || '') : '?') + '</div>';
                        vh += '</div>';
                    }
                    h += '<div class="it' + (sel ? ' sel' : '') + '" data-k="' + esc(k) + '"><div class="ln"><span class="nm">' + esc(ch.name) +
                        (!cp && q.name ? '<small>' + esc(q.name) + '</small>' : '') + '</span>' + sq + '<span class="pg">' + esc(ch.done) + '/' + esc(ch.total) + '</span>' + (cp ? '<span class="ar"></span>' : '') + '</div>';
                    h += '<div class="dt">' + textHtml(q.text, data.lang) + vh +
                        (!cp && (q.lvl || ch.name) ? '<div class="sb">' + esc(tr.suits) + ': ' + esc(ch.name) + (q.lvl ? ' \u00b7 ' + esc(q.lvl) : '') + '</div>' : '') + '</div></div>';
                });
                h += '</div>';
            });
        }
        if (root.getAttribute('data-h') !== h) { root.setAttribute('data-h', h); root.innerHTML = h; }
        // Keep the panel above the game's reward box: fold the last blocks (not chosen by the player) until it fits.
        try {
            if (!folded && again !== 2 && !pos) {
                const limit = window.innerHeight - bottomClear(), r = root.getBoundingClientRect();
                if (r.bottom > limit) {
                    for (let i = lines.length - 1; i > 0; i--) {
                        const id = lines[i].id;
                        if (bf[id] === undefined && !auto[id]) { auto[id] = true; render(1); return; }
                    }
                    // nothing left to fold: move the panel up (but stay below the game's MoE / event panels)
                    root.style.top = Math.max(585 * lscale(), limit - r.height) + 'px';
                }
            }
        } catch (e) {}
    }
    function onClick(e) {
        const t = e.target.closest ? e.target.closest('[data-a],[data-k]') : null;
        if (!t) return;
        e.stopPropagation();
        const a = t.getAttribute('data-a');
        if (a === 'bfold') {
            const l = t.getAttribute('data-l'), cur = bf[l] === undefined ? !!auto[l] : bf[l];
            bf[l] = !cur;
            saveUi();
        } else if (a === 'fold' || a === 'unfold') {
            folded = a === 'fold';
            try { window.localStorage.setItem('l4mp_ms_folded', folded ? '1' : '0'); } catch (x) {}
        } else {
            const k = t.getAttribute('data-k'), was = !!open[k]; if (compact()) open = {}; open[k] = !was;
            const b = bridge(); if (b) { try { b.onAction({ action: 'refresh' }); } catch (x) {} }
        }
        render();
    }
    // The garage tank filter (and other pop-ups drawn inside this page) is a "...Popover..." element added to the page.
    // While one is open the panel steps aside (measured in the game log: FilterPopover_popover / Popover_decoration).
    let popoverWas = false;
    function popoverOpen() {
        try { return !!document.querySelector('[class*="FilterPopover_popover"]'); } catch (e) { return false; }
    }
    function applyPopover() {
        const open = popoverOpen();
        if (open === popoverWas) return;
        popoverWas = open;
        try { console.error('[L4mp] Missions panel filter-popup ' + (open ? 'open (hidden)' : 'closed (shown)')); } catch (e) {}
        const root = document.getElementById(ID);
        if (root) root.style.visibility = open ? 'hidden' : '';
    }
    setInterval(applyPopover, 120);
    function tick() {
        applyPopover();
        try {
            const key = window.innerWidth + 'x' + window.innerHeight;
            const changed = read();
            if (changed || key !== lastKey) { lastKey = key; render(); }
        } catch (e) { console.error('[L4mp] Missions panel', e); }
    }
    window.addEventListener('mousemove', e => {
        if (!drag) return;
        const root = document.getElementById(ID); if (!root) return;
        drag.moved = true;
        const x = e.clientX - drag.dx, y = e.clientY - drag.dy;
        pos = { x: x / window.innerWidth, y: y / window.innerHeight };
        applyPos(root);
    }, true);
    window.addEventListener('mouseup', () => {
        if (drag && drag.moved && pos) saveUi();
        drag = null;
    }, true);
    window.addEventListener('resize', () => { lastKey = ''; tick(); });
    timer = setInterval(tick, 700); tick();
    window.addEventListener('unload', () => { clearInterval(timer); [ID, STYLE_ID].forEach(i => { const el = document.getElementById(i); if (el) el.remove(); }); });
})();
