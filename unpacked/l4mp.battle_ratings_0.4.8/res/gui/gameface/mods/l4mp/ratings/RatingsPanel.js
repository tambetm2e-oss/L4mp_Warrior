// L4mp Ratings: garage WN8 / WNX lettering. Own code, no third-party script.
// Reads the JSON string that the Python side writes to model.l4mpRatings.payload and draws two lines.
// Size follows the screen height: 1.8 % of the height (26 px at 1440p, 19.4 px at 1080p, 52 px at 2880p).
(function () {
    'use strict';
    var FEATURE_PROP = 'l4mpRatings';
    var drag = null;
    var root = null, callbackId = null, last = null, panel = null, lines = [], data = null;

    function ensureStyle() {
        if (document.getElementById('l4mp-ratings-style')) return;
        var st = document.createElement('style');
        st.id = 'l4mp-ratings-style';
        st.textContent =
            "@font-face{font-family:'L4mpDejaVuBold';font-weight:bold;" +
            "src:url('coui://gui/gameface/mods/l4mp/ratings/DejaVuSans-Bold.ttf');}" +
            '#l4mp-ratings{position:fixed;z-index:9000;pointer-events:auto;display:none;' +
            "font-family:'L4mpDejaVuBold','DejaVu Sans',Verdana,Arial,sans-serif;font-weight:bold;white-space:nowrap;}" +
            '#l4mp-ratings .l4mp-line{display:block;}';
        document.head.appendChild(st);
    }

    function outline(px) {
        // thin dark outline from 8 text shadows (about 1.2 px at 1440p)
        var o = Math.max(1, Math.round(px)), c = 'rgba(8,10,14,0.95)', out = [], i, a;
        var d = [[-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]];
        for (i = 0; i < d.length; i++) {
            a = d[i];
            out.push((a[0] * o) + 'px ' + (a[1] * o) + 'px 0 ' + c);
        }
        out.push('0 ' + (o * 2) + 'px ' + (o * 3) + 'px rgba(0,0,0,0.55)');
        return out.join(',');
    }

    function send(args) {
        var m = model();
        if (m && typeof m.onMove === 'function') m.onMove(args);
    }

    function put(x, y) {
        var r = panel.getBoundingClientRect();
        x = Math.max(0, Math.min(x, Math.max(0, window.innerWidth - r.width)));
        y = Math.max(0, Math.min(y, Math.max(0, window.innerHeight - r.height)));
        panel.style.left = Math.round(x) + 'px';
        panel.style.top = Math.round(y) + 'px';
    }

    function down(e) {
        if (e.button !== 0 || drag) return;
        var r = panel.getBoundingClientRect();
        drag = { dx: e.clientX - r.left, dy: e.clientY - r.top };
        e.preventDefault(); e.stopPropagation();
    }

    function move(e) {
        if (!drag) return;
        put(e.clientX - drag.dx, e.clientY - drag.dy);
        e.preventDefault(); e.stopPropagation();
    }

    function up(e) {
        if (!drag || e.button !== 0) return;
        put(e.clientX - drag.dx, e.clientY - drag.dy);
        drag = null;
        var r = panel.getBoundingClientRect(), h = window.innerHeight || 1080;
        if (data) { data.x = r.left / h; data.y = r.top / h; }
        send({ x: r.left / h, y: r.top / h });
        e.preventDefault(); e.stopPropagation();
    }

    function reset(e) {
        drag = null;
        send({ reset: true });
        e.preventDefault(); e.stopPropagation();
    }

    function layout() {
        if (drag) return;
        if (!panel || !data) return;
        var h = window.innerHeight || 1080, font = h * 0.018;
        panel.style.left = Math.round((data.x || 0) * h) + 'px';
        panel.style.top = Math.round((data.y || 0) * h) + 'px';
        panel.style.fontSize = font.toFixed(1) + 'px';
        panel.style.lineHeight = (font * 1.3).toFixed(1) + 'px';
        panel.style.textShadow = outline(h / 1100);
    }

    function render() {
        ensureStyle();
        if (!panel) {
            panel = document.createElement('div');
            panel.id = 'l4mp-ratings';
            panel.title = 'Drag to move. Double-click resets the position.';
            document.body.appendChild(panel);
            panel.addEventListener('mousedown', down, true);
            panel.addEventListener('dblclick', reset, true);
            document.addEventListener('mousemove', move, true);
            document.addEventListener('mouseup', up, true);
        }
        if (!data || !data.show || !data.lines || !data.lines.length) {
            panel.style.display = 'none';
            return;
        }
        while (lines.length < data.lines.length) {
            var el = document.createElement('span');
            el.className = 'l4mp-line';
            panel.appendChild(el);
            lines.push(el);
        }
        for (var i = 0; i < lines.length; i++) {
            var row = data.lines[i];
            if (!row) { lines[i].style.display = 'none'; continue; }
            lines[i].style.display = 'block';
            lines[i].textContent = row.l + ' ' + row.v;
            lines[i].style.color = row.c || '#eef4fa';
        }
        layout();
        panel.style.display = 'block';
    }

    function model() {
        try {
            var view = root === null ? null : window.subViews.get(root);
            return view && view.model && view.model[FEATURE_PROP];
        } catch (e) { return null; }
    }

    function sync() {
        var m = model();
        if (!m) { data = null; render(); return; }
        var value = m.payload;
        if (value === last) return;
        last = value;
        try { data = JSON.parse(value); } catch (e) { data = null; console.error('[L4mp] bad ratings payload', e); }
        render();
    }

    function detach() {
        if (callbackId !== null) {
            try { viewEnv.removeDataChangedCallback(callbackId, root); } catch (e) {}
            callbackId = null;
        }
        root = null; last = null; data = null; render();
    }

    function rebind() {
        var next = null, ids = window.subViews.ids(), i, view;
        for (i = 0; i < ids.length; i++) {
            view = window.subViews.get(ids[i]);
            if (view && view.model && view.model[FEATURE_PROP]) next = ids[i];
        }
        if (next !== root) {
            detach();
            root = next;
            if (root !== null) callbackId = viewEnv.addDataChangedCallback('model.' + FEATURE_PROP + '.payload', root, false);
        }
        sync();
    }

    function changed() { if (root === null || !model()) rebind(); else sync(); }

    engine.whenReady.then(function () {
        engine.on('viewEnv.onDataChanged', changed);
        engine.on('subViews.onAdded', rebind);
        engine.on('subViews.onRemoved', rebind);
        window.addEventListener('resize', layout);
        rebind();
    });
})();
