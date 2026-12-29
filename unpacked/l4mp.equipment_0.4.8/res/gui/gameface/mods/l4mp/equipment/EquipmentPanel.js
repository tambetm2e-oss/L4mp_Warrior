// L4mp Equipment panel (UI test): own hexagon button in the garage vehicle menu row + own panel.
// Sizes: 1440p stays as designed; smaller/larger screens scale with window height (whole pixels, crisp text).
(function () {
    'use strict';
    const BTN_ID = 'l4mp-eq-btn', PANEL_ID = 'l4mp-eq-panel', STYLE_ID = 'l4mp-eq-style';
    const ROOT_RE = /(^|\s)VehicleMenuWidget_[0-9a-f]{6,8}(\s|$)/;
    const BTN_RE = /(^|\s)(MenuButton_[0-9a-f]{6,8})(\s|$)/;
    let FONT = "'L4mpUI',Warhelios,PFDINMax,Arial,sans-serif";
    let opened = false, lastKey = '', timer = null;
    const state = { auto: true, active: 1, saved: { '1': null, '2': null }, installed: [], items: null, sets: null };

    function scale() {
        const f = Math.max(0.62, window.innerHeight / 1440);
        return (f > 0.2 && f < 8) ? (Math.abs(f - 1) < 0.02 ? 1 : f) : 1;
    }
    const px = (n, f) => Math.max(1, Math.round(n * f)) + 'px';

    const FACE = "@font-face{font-family:'L4mpUI';font-weight:400;src:url('coui://gui/gameface/fonts/Warhelios-Regular.ttf')}" +
        "@font-face{font-family:'L4mpUI';font-weight:700;src:url('coui://gui/gameface/fonts/Warhelios-Bold.ttf')}\n";
    function css(f) {
        const p = n => px(n, f), fs = n => Math.max(14, Math.round(n * f * 1.3)) + 'px';
        return FACE + `#${PANEL_ID}{position:fixed;z-index:10001;width:${p(350)};padding:${p(14)} ${p(16)};box-sizing:border-box;background:rgba(11,17,24,.88);border:${p(1)} solid #3a4c5e;border-radius:${p(6)};color:#e8edf2;font-family:${FONT};text-rendering:geometricPrecision;-webkit-font-smoothing:antialiased;user-select:none;pointer-events:auto;display:none;box-shadow:0 ${p(6)} ${p(24)} rgba(0,0,0,.55)}
#${PANEL_ID} .eq-head{display:flex;align-items:center;border-bottom:${p(1)} solid #2f4052;padding-bottom:${p(10)};margin-bottom:${p(10)}}
#${PANEL_ID} .eq-logo{width:${p(40)};height:${p(40)};flex:none;margin-right:${p(12)}}
#${PANEL_ID} .eq-title{font-size:${fs(15)};font-weight:bold;letter-spacing:${p(1)}}
#${PANEL_ID} .eq-sub{font-size:${fs(10)};color:#8da2b5;letter-spacing:${p(1)};margin-top:${p(2)}}
#${PANEL_ID} .eq-lab{cursor:pointer;display:flex;justify-content:space-between;font-size:${fs(10)};color:#8da2b5;letter-spacing:${p(1)};margin:${p(8)} 0 ${p(5)}}
#${PANEL_ID} .eq-slots{display:flex}
#${PANEL_ID} .eq-slot img{display:block;width:100%;height:100%;object-fit:contain}
#${PANEL_ID} .eq-slot.eq-off{opacity:.55}
#${PANEL_ID} .eq-bd{position:absolute;left:${p(3)};top:${p(3)};width:${p(12)};height:${p(10)};pointer-events:none}
#${PANEL_ID} .eq-bd:before,#${PANEL_ID} .eq-bd:after{content:'';position:absolute;display:block}
#${PANEL_ID} .eq-trp:before{left:0;top:${p(1)};width:${p(10)};height:${p(2)};background:#ff4fa3;transform:skewX(-35deg)}
#${PANEL_ID} .eq-trp:after{left:0;top:${p(5)};width:${p(10)};height:${p(2)};background:#ff4fa3;transform:skewX(-35deg)}
#${PANEL_ID} .eq-trp.eq-l1:after{display:none}
#${PANEL_ID} .eq-dlx:before{left:${p(2)};top:${p(4)};width:${p(5)};height:${p(5)};box-sizing:border-box;border:solid #b47bff;border-width:${p(2)} 0 0 ${p(2)};transform:rotate(45deg)}
#${PANEL_ID} .eq-dlx:after{left:${p(2)};top:${p(0)};width:${p(5)};height:${p(5)};box-sizing:border-box;border:solid #b47bff;border-width:${p(2)} 0 0 ${p(2)};transform:rotate(45deg)}
#${PANEL_ID} .eq-exp b{position:absolute;left:${p(2)};width:${p(5)};height:${p(5)};box-sizing:border-box;border:solid #ff9a3d;border-width:${p(2)} 0 0 ${p(2)};transform:rotate(45deg)}
#${PANEL_ID} .eq-exp b:nth-child(1){top:${p(7)}}
#${PANEL_ID} .eq-exp b:nth-child(2){top:${p(4)}}
#${PANEL_ID} .eq-exp b:nth-child(3){top:${p(1)}}
#${PANEL_ID} .eq-exp:before,#${PANEL_ID} .eq-exp:after{display:none}
#${PANEL_ID} .eq-tx{display:flex;align-items:center;justify-content:center;height:100%;font-size:${fs(10)};font-weight:bold;color:#b8c8d8}
#${PANEL_ID} .eq-slot{position:relative;width:${p(40)};height:${p(40)};margin-right:${p(7)};box-sizing:border-box;border:${p(1)} solid #4a6177;border-radius:${p(4)};background:#101a24}
#${PANEL_ID} .eq-chk{white-space:nowrap;display:flex;align-items:center;margin:${p(10)} 0;font-size:${fs(14)};cursor:pointer}
#${PANEL_ID} .eq-box{width:${p(18)};height:${p(18)};box-sizing:border-box;border:${p(2)} solid #c9d4de;border-radius:${p(3)};margin-right:${p(10)};flex:none;position:relative}
#${PANEL_ID} .eq-box.on:after{content:'';position:absolute;left:${p(4)};top:${p(1)};width:${p(4)};height:${p(8)};border:solid #9be15d;border-width:0 ${p(2)} ${p(2)} 0;transform:rotate(45deg)}
#${PANEL_ID} .eq-msg{margin-top:${p(10)};min-height:${p(18)};font-size:${fs(11)};font-weight:bold;letter-spacing:${p(1)};color:#8da2b5}
#${PANEL_ID} .eq-ok{color:#9be15d}
#${PANEL_ID} .eq-warn{color:#ffd24a}
#${PANEL_ID} .eq-bad{color:#ff6b5a}
#${PANEL_ID} .eq-sv{color:#9be15d}
#${PANEL_ID} .eq-lab span{white-space:nowrap}
#${PANEL_ID} .eq-lab .eq-st{letter-spacing:0;margin-left:${p(8)}}
#${PANEL_ID} .eq-btns{display:flex;margin-top:${p(12)};padding-top:${p(12)};border-top:${p(1)} solid #2f4052}
#${PANEL_ID} .eq-b{flex:1;text-align:center;font-size:${fs(11)};letter-spacing:0;white-space:nowrap;padding:${p(8)} 0;margin-right:${p(5)};background:#1b2a38;border:${p(1)} solid #3d5266;border-radius:${p(4)};cursor:pointer}
#${PANEL_ID} .eq-b:last-child{margin-right:0}
#${PANEL_ID} .eq-act{color:#9be15d}
#${PANEL_ID} .eq-b:hover{border-color:#9be15d}`;
    }

    const LOGO = '<defs><linearGradient id="l4g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#b6f06a"/><stop offset="1" stop-color="#37a24a"/></linearGradient></defs>' +
        '<polygon points="100,8 180,54 180,146 100,192 20,146 20,54" fill="#0d1721" stroke="url(#l4g)" stroke-width="6"/>' +
        '<path d="M62 56 V132 H108" fill="none" stroke="url(#l4g)" stroke-width="16" stroke-linecap="square"/>' +
        '<path d="M132 56 V108 M132 108 H92 L132 56 M132 108 H150" fill="none" stroke="#e8edf2" stroke-width="10" stroke-linejoin="miter"/>';
    const HEXBTN = '<svg viewBox="0 0 100 100" width="100%" height="100%" style="display:block"><defs><linearGradient id="l4h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a2620"/><stop offset="1" stop-color="#14110d"/></linearGradient></defs>' +
        '<polygon class="hx" points="50,3 92,27 92,73 50,97 8,73 8,27" fill="url(#l4h)" stroke="#6f6553" stroke-width="3"/>' +
        '<g transform="translate(18 18) scale(.32)"><path d="M62 56 V132 H108" fill="none" stroke="#b6f06a" stroke-width="18" stroke-linecap="square"/>' +
        '<path d="M132 56 V108 M132 108 H92 L132 56 M132 108 H150" fill="none" stroke="#e8edf2" stroke-width="11"/></g></svg>';
    const slot = svg => '<div class="eq-slot"><svg viewBox="0 0 30 30" width="100%" height="100%">' + svg + '</svg></div>';
    const S1 = slot('<circle cx="15" cy="15" r="9" fill="none" stroke="#b58cff" stroke-width="3"/><circle cx="15" cy="15" r="3.500" fill="#b58cff"/>') +
        slot('<rect x="4" y="12" width="22" height="6" rx="3" fill="#b58cff"/>') + slot('<polygon points="15,5 25,24 5,24" fill="none" stroke="#d9b24c" stroke-width="3"/>');
    const S2 = slot('<rect x="6" y="6" width="18" height="18" rx="4" fill="none" stroke="#e0763a" stroke-width="3"/>') +
        slot('<circle cx="15" cy="15" r="9" fill="#8a8f98"/>') + slot('<polygon points="5,23 15,6 25,23" fill="#e0763a"/>');

    function findBridge() {
        let found = null;
        try {
            window.subViews.ids().forEach(id => {
                const sv = window.subViews.get(id), mi = sv && sv.model && sv.model.ModInjectModel;
                if (!found && mi && mi.name === 'l4mp_equipment_panel') found = sv.model.L4mpEqModel || null;
            });
        } catch (e) { return { err: 'no subViews: ' + e }; }
        return found ? { m: found } : { err: 'model not found' };
    }
    const MSG = {
        locked: 'Set 2 is not unlocked on this tank', no_module: 'MODULE MISSING (l4mp.equipment)', no_vehicle: 'No vehicle selected', not_ready: 'Vehicle not ready (locked, in battle or broken)',
        empty: 'Nothing installed to save', failed: 'Could not save', unknown: 'Unknown action', error: 'Error, see game.log'
    };
    let pending = null; // action waiting for overwrite confirmation
    function msg(text, kind) {
        const m = document.querySelector('#' + PANEL_ID + ' .eq-msg'); if (!m) return;
        m.textContent = text; m.className = 'eq-msg' + (kind ? ' eq-' + kind : '');
    }
    function call(action, overwrite, done) {
        const b = findBridge();
        if (!b.m) { done({ ok: false, code: 'nobridge' }); return; }
        let before = ''; try { before = String(b.m.reply); } catch (e) {}
        try { b.m.onAction({ action: action, overwrite: !!overwrite }); } catch (e) { done({ ok: false, code: 'nobridge' }); return; }
        let tries = 0;
        const poll = () => {
            let r = null;
            try { const t = String(b.m.reply); if (t !== before) r = JSON.parse(t); } catch (e) {}
            if (!r) { if (++tries < 14) setTimeout(poll, 150); else done({ ok: false, code: 'noreply' }); return; }
            done(r);
        };
        setTimeout(poll, 150);
    }
    function refresh() {
        call('status', false, r => {
            if (r.ok) { state.saved = r.saved; state.active = r.active; state.installed = r.installed || []; state.items = r.items || {}; state.sets = r.sets; paintChecks(); }
            else if (r.code === 'no_module') msg(MSG.no_module, 'bad');
        });
    }
    function send(action, overwrite) {
        msg('...', '');
        call(action, overwrite, r => {
            pending = null;
            if (r.ok) { msg('SAVED: SET ' + r.set + ' (' + r.ids.filter(x => x).length + ' items)', 'ok'); refresh(); }
            else if (r.code === 'exists') { pending = action; msg('ALREADY SAVED - press again to overwrite', 'warn'); }
            else if (r.code === 'inactive') msg('Set ' + r.active + ' is active in the game. Select the set you want to save.', 'warn');
            else if (r.code === 'nobridge') msg('NO BRIDGE', 'bad');
            else if (r.code === 'noreply') msg('NO REPLY - see game.log', 'bad');
            else msg(MSG[r.code] || 'Error', 'bad');
        });
    }

    function slotHtml(cd) {
        const it = state.items && state.items[String(cd)];
        if (!cd || !it) return '<div class="eq-slot"></div>';
        const urls = (it.urls || []).slice();
        const kinds = { trp: 'Trophy', dlx: 'Deluxe', exp: 'Experimental' };
        const kind = kinds[it.kind] ? it.kind : '';
        const label = String(it.name || '').replace(/"/g, '') + (kind ? ' (' + kinds[kind] + ')' : '');
        return '<div class="eq-slot" title="' + label + '"><img data-i="0" data-u="' + encodeURIComponent(JSON.stringify(urls)) + '" src="' + (urls[0] || '') + '">' + (kind ? '<i class="eq-bd eq-' + kind + (kind === 'trp' ? ((it.lvl || 0) >= 2 ? ' eq-l2' : ' eq-l1') : '') + '">' + (kind === 'exp' ? '<b></b>'.repeat(Math.min(3, Math.max(1, it.lvl || 1))) : '') + '</i>' : '') + '</div>';
    }
    function bindImgs(box) {
        box.querySelectorAll('img').forEach(im => {
            im.onerror = () => {
                let urls = []; try { urls = JSON.parse(decodeURIComponent(im.getAttribute('data-u'))); } catch (e) {}
                const n = (+im.getAttribute('data-i')) + 1;
                if (n < urls.length) { im.setAttribute('data-i', n); im.src = urls[n]; } else { const par = im.parentNode; im.style.display = 'none'; if (par && !par.querySelector('.eq-tx')) { const t = document.createElement('div'); t.className = 'eq-tx'; t.textContent = String(par.getAttribute('title') || '?').replace(/[^A-Za-z0-9 ]/g, '').split(' ').map(w => w.charAt(0)).join('').slice(0, 3).toUpperCase(); par.appendChild(t); } }
            };
        });
    }
    function renderSlots() {
        const p = document.getElementById(PANEL_ID); if (!p || !state.items) return;
        p.querySelectorAll('.eq-slots').forEach(box => {
            const n = box.getAttribute('data-set'), sv = state.saved && state.saved[n];
            const ids = sv ? sv : [0, 0, 0];
            const html = ids.map(slotHtml).join('');
            if (box.getAttribute('data-h') !== html) { box.setAttribute('data-h', html); box.innerHTML = html; bindImgs(box); }
        });
    }
    function ensureStyle(f) {
        let st = document.getElementById(STYLE_ID);
        if (!st) { st = document.createElement('style'); st.id = STYLE_ID; document.head.appendChild(st); }
        const c = css(f); if (st.textContent !== c) st.textContent = c;
    }
    function ensurePanel() {
        let p = document.getElementById(PANEL_ID);
        if (p) return p;
        p = document.createElement('div'); p.id = PANEL_ID;
        p.innerHTML = '<div class="eq-head"><svg class="eq-logo" viewBox="0 0 200 200">' + LOGO + '</svg><div><div class="eq-title">EQUIPMENT</div><div class="eq-sub">AUTOMATIC RETURN</div></div></div>' +
            '<div class="eq-lab" data-set="1"><span>SET 1</span><span class="eq-st"></span></div><div class="eq-slots" data-set="1">' + S1 + '</div>' +
            '<div class="eq-lab" data-set="2"><span>SET 2</span><span class="eq-st"></span></div><div class="eq-slots" data-set="2">' + S2 + '</div>' +
                        '<div class="eq-msg"></div><div class="eq-btns"><div class="eq-b">SAVE 1</div><div class="eq-b">SAVE 2</div><div class="eq-b">SAVE BOTH</div></div>';
        p.addEventListener('mousedown', e => e.stopPropagation(), true);
        p.addEventListener('click', e => {
            const l = e.target.closest ? e.target.closest('.eq-lab') : null;
            if (l) { state.active = +l.getAttribute('data-set'); paintChecks(); return; }
            const bt = e.target.closest ? e.target.closest('.eq-b') : null;
            if (bt) { const a = (bt.textContent || '').replace(/\s+/g, '_').toLowerCase(); send(a, pending === a); return; }
            const c = e.target.closest ? e.target.closest('.eq-chk') : null;
            if (c) { state[c.getAttribute('data-k')] = !state[c.getAttribute('data-k')]; paintChecks(); }
        });
        document.body.appendChild(p); paintChecks(); return p;
    }
    function paintChecks() {
        const p = document.getElementById(PANEL_ID); if (!p) return;
        renderSlots();
        p.querySelectorAll('.eq-lab').forEach(l => { const on = +l.getAttribute('data-set') === state.active; l.className = 'eq-lab' + (on ? ' eq-act' : ''); const sv = state.saved && state.saved[l.getAttribute('data-set')]; const st = l.querySelector('.eq-st'); let txt = 'NOT SAVED'; const locked = l.getAttribute('data-set') === '2' && state.sets != null && state.sets < 2; if (sv) { const n = sv.filter(x => x).length; const same = on && JSON.stringify(sv) === JSON.stringify(state.installed); txt = on && !same ? 'SAVED (CHANGED)' : 'SAVED'; } if (locked) txt = 'LOCKED'; st.textContent = txt; const nm = l.querySelector('span'); if (nm) nm.textContent = 'SET ' + l.getAttribute('data-set') + (on ? ' \u25cf' : ''); st.className = 'eq-st' + (sv ? ' eq-sv' : ''); });
        p.querySelectorAll('.eq-chk').forEach(c => c.querySelector('.eq-box').className = 'eq-box' + (state[c.getAttribute('data-k')] ? ' on' : ''));
    }
    function findRoot() {
        const all = document.querySelectorAll('[class*="VehicleMenuWidget_"]');
        for (let i = 0; i < all.length; i++) if (ROOT_RE.test(all[i].className || '')) return all[i];
        return null;
    }
    function place() {
        const b = document.getElementById(BTN_ID), p = document.getElementById(PANEL_ID);
        if (!b || !p) return;
        if (!opened) { p.style.display = 'none'; return; }
        p.style.display = 'block';
        const r = b.getBoundingClientRect(), w = p.offsetWidth, h = p.offsetHeight, f = scale();
        let left = r.left + r.width / 2 - w / 2, top = r.top - h - Math.round(10 * f);
        left = Math.max(4, Math.min(left, window.innerWidth - w - 4));
        if (top < 4) top = Math.min(r.bottom + Math.round(10 * f), window.innerHeight - h - 4);
        p.style.left = Math.round(left) + 'px'; p.style.top = Math.round(top) + 'px';
    }
    function ensureButton() {
        const root = findRoot(); if (!root) return;
                let b = document.getElementById(BTN_ID);
        const kids = Array.prototype.filter.call(root.children, el => el.id !== BTN_ID && BTN_RE.test(el.className || ''));
        const ref = kids[kids.length - 1]; if (!ref) return;
        const rr = ref.getBoundingClientRect(); if (!rr.width || !rr.height) return;
        if (!b) {
            b = document.createElement('div'); b.id = BTN_ID;
            b.className = (ref.className.match(BTN_RE) || [])[2] || '';
            b.innerHTML = HEXBTN;
            b.addEventListener('mouseenter', () => { const h = b.querySelector('.hx'); if (h) h.setAttribute('stroke', '#c9a45a'); });
            b.addEventListener('mouseleave', () => { const h = b.querySelector('.hx'); if (h && !opened) h.setAttribute('stroke', '#6f6553'); });
            b.addEventListener('click', e => { e.stopPropagation(); opened = !opened; ensurePanel(); place(); if (opened) refresh();
                const h = b.querySelector('.hx'); if (h) h.setAttribute('stroke', opened ? '#c9a45a' : '#6f6553'); });
        }
        const cs = window.getComputedStyle(ref);
        b.style.cssText = 'position:relative;flex:none;cursor:pointer;width:' + rr.width + 'px;height:' + rr.height + 'px;margin-left:' + (cs.marginLeft || '0px') + ';pointer-events:auto';
        if (b.parentNode !== root || root.lastElementChild !== b) root.appendChild(b);
    }
    function tick() {
        try {
            const f = scale(), key = f + ':' + window.innerWidth + 'x' + window.innerHeight;
            ensureButton();
            ensureStyle(f);
            if (key !== lastKey) { lastKey = key; place(); }
        } catch (e) { console.error('[L4mp] Equipment panel', e); }
    }
    document.addEventListener('mousedown', e => {
        if (!opened) return;
        const p = document.getElementById(PANEL_ID), b = document.getElementById(BTN_ID);
        if ((p && p.contains(e.target)) || (b && b.contains(e.target))) return;
        opened = false; place(); const h = b && b.querySelector('.hx'); if (h) h.setAttribute('stroke', '#6f6553');
    }, true);
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && opened) { opened = false; place(); } }, true);
    window.addEventListener('resize', () => { lastKey = ''; tick(); });
    timer = setInterval(tick, 500); tick();
    window.addEventListener('unload', () => { clearInterval(timer); ['l4mp-eq-btn', PANEL_ID, STYLE_ID].forEach(id => { const el = document.getElementById(id); if (el) el.remove(); }); });
})();
