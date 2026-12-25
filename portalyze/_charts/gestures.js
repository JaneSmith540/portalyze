// 鼠标、触控与标注。一次手势只提交一个撤销步骤。
function pointTip(e, text) {
    readout.textContent = text;
    readout.hidden = false;
    place(readout, e.clientX + 16, e.clientY - 38);
}
// 鼠标按下时确定操作对象。移动过程中即使越过其他曲线也保持原来的对象。
function target(e) {
    const div = e.target.closest(".figure");
    if (tool === "hand" || space || e.button === 1 || !div) return { mode: "pan" };
    const idx = Number(div.dataset.idx);
    if (tool === "point") {
        const data = e.target.closest("[data-hit]")?.dataset;
        return { mode: tool, idx, item: data?.hit, obs: data?.obs };
    }
    if (tool !== "select") return { mode: tool, idx };
    const p = e.target.closest("[data-resize],[data-legend],[data-float],[data-axis],[data-tick],[data-hit]");
    if (p) {
        for (const key of ["resize", "legend", "float", "axis", "tick", "hit"]) {
            if (p.dataset[key] !== undefined)
                return { mode: key, idx, item: p.dataset[key], obs: p.dataset.obs };
        }
    }
    return { mode: e.altKey ? "domain" : "move", idx };
}
function nearest(g, a, b, hit, obs) {
    if (isRegression) {
        // 散点的横坐标可能重复。直接命中时使用原始行号，否则在附近按像素距离选点。
        if (!g.ids.includes(0)) return null;
        const k = 0;
        if (obs !== undefined) return { i: +obs, k, point: g.point(k, +obs) };
        let best = null,
            distance = (14 / zoom) ** 2;
        for (let i = 0; i < g.dates.length; i++) {
            const point = g.point(k, i),
                [x, y] = point;
            if (x < g.left || x > g.right || y < g.top || y > g.bottom) continue;
            const d = (x - a) ** 2 + (y - b) ** 2;
            if (d < distance) {
                best = { i, k, point };
                distance = d;
            }
        }
        return best;
    }
    const i = bound(Math.round(g.ix(a)), 0, g.dates.length - 1);
    // 只在有观测值的曲线中选点，优先使用鼠标点中的曲线。
    const ids = (hit === undefined ? g.ids : [Number(hit)]).filter((k) => g.values[k][i] !== null);
    if (!ids.length) return null;
    const dist = (j) => Math.abs(g.point(j, i)[1] - b);
    const k = ids.reduce((best, j) => (dist(j) < dist(best) ? j : best));
    return { i, k, point: g.point(k, i) };
}
function sizeFrom(f, d, dx, dy, lock) {
    const o = d.start,
        c = d.item;
    let w = o.w + (c.includes("e") ? dx : c.includes("w") ? -dx : 0);
    let h = o.h + (c.includes("s") ? dy : c.includes("n") ? -dy : 0);
    if (lock) {
        const ratio = bound(
            Math.abs(w / o.w - 1) >= Math.abs(h / o.h - 1) ? w / o.w : h / o.h,
            Math.max(300 / o.w, 200 / o.h),
            Math.min(6000 / o.w, 4500 / o.h),
        );
        w = o.w * ratio;
        h = o.h * ratio;
    }
    f.w = bound(Math.round(w), 300, 6000);
    f.h = bound(Math.round(h), 200, 4500);
    f.x = o.x + (c.includes("w") ? o.w - f.w : 0);
    f.y = o.y + (c.includes("n") ? o.h - f.h : 0);
}
function limitRange(g, axis, candidate) {
    const [l, h] = g.auto[axis],
        span = h - l;
    const full = axis === "x" && !isRegression,
        min = full ? Math.min(span, 1) : span / 5000;
    const len = bound(candidate[1] - candidate[0], min, span * (full ? 3 : 40));
    const edge = full
        ? bound(candidate[0], l - len * 0.8, h - len * 0.2)
        : bound(candidate[0], l - span * 40, h + span * 40);
    return [edge, edge + len];
}
function shiftScale(g, key, rate, center) {
    const from = key === "x" ? g.xr : g.yr;
    return limitRange(
        g,
        key,
        from.map((v) => center + (v - center) * rate),
    );
}
function resizeRange(g, key, pixel, delta) {
    const isX = key === "x",
        span = isX ? g.pw : g.ph,
        from = isX ? g.xr : g.yr;
    const start = isX ? pixel - g.left : g.bottom - pixel,
        high = start >= span / 2;
    const ref = high ? 0 : span;
    const factor = bound((start + (isX ? delta : -delta) - ref) / (start - ref), 0.075, 16);
    return shiftScale(g, key, 1 / factor, high ? from[0] : from[1]);
}
function rangeLabel(g, key) {
    if (isRegression || key === "y") return (key === "x" ? g.xr : g.yr).map(valLabel).join(" – ");
    return [Math.ceil(g.xr[0]), Math.floor(g.xr[1])]
        .map((i) => g.dates[bound(i, 0, g.dates.length - 1)])
        .join(" – ");
}
function regressionTip(e, label, x, y) {
    pointTip(e, `${label} · ${doc.xLabel} ${valLabel(x)} · ${doc.yLabel} ${valLabel(y)}`);
}
function hover(e) {
    if (drag) return;
    readout.hidden = true;
    hint();
    const t = target(e),
        p = locate(e);
    if (t.idx === undefined) return;
    const f = sheets[t.idx],
        g = graphs[t.idx];
    if (t.mode === "axis") return hint("沿轴平移 · 垂直移轴 · 拖数字缩放");
    if (t.mode === "tick") return hint("拖动调整范围 · 双击复位");
    if (t.mode === "resize") return hint("拖动改变尺寸 · Shift 保持比例");
    if (t.mode === "legend" || t.mode === "float") return hint("拖动移位 · 点击编辑");
    if (t.mode === "hit" || t.mode === "point") {
        if (isRegression && t.mode === "hit" && t.item === "1") {
            const x = g.ix(p.x - f.x);
            return regressionTip(e, f.lines[1].name, x, doc.alpha + doc.beta * x);
        }
        const point = nearest(g, p.x - f.x, p.y - f.y, t.item, t.obs);
        if (!point) return;
        const { i, k } = point;
        if (isRegression) return regressionTip(e, g.dates[i], doc.xValues[i], g.values[k][i]);
        pointTip(e, `${g.dates[i]}   ${f.lines[k].name}  ${valLabel(g.values[k][i])}`);
    }
}
function choose(i) {
    if (i !== active) {
        hidePanel();
        active = i;
    }
    selected = true;
    syncUI();
}
canvas.addEventListener("pointerdown", (e) => {
    if (drag || e.button > 1) return;
    const t = target(e);
    if (t.idx !== undefined) choose(t.idx);
    if (document.activeElement !== document.body) document.activeElement.blur();
    if (!inspector.hidden) hidePanel(false);
    const f = current(),
        p = locate(e);
    drag = {
        ...t,
        ptr: e.pointerId,
        sx: e.clientX,
        sy: e.clientY,
        ox,
        oy,
        old: snapshot(),
        start: clone(f),
        g: graphs[active],
        a: p.x - f.x,
        b: p.y - f.y,
        moved: false,
    };
    readout.hidden = true;
    canvas.setPointerCapture(e.pointerId);
    canvas.style.cursor = t.mode === "pan" ? "grabbing" : getComputedStyle(e.target).cursor;
    document.body.classList.add("drag");
    e.preventDefault();
});
canvas.addEventListener("pointermove", (e) => {
    if (!drag) return hover(e);
    const d = drag;
    if (e.pointerId !== d.ptr) return;
    const mx = e.clientX - d.sx,
        my = e.clientY - d.sy;
    if (!d.moved && Math.hypot(mx, my) < 3) return;
    d.moved = true;
    const dx = mx / zoom,
        dy = my / zoom,
        f = current(),
        g = d.g,
        from = d.start,
        j = d.item;
    let info = "";
    switch (d.mode) {
        case "pan":
            ox = d.ox + mx;
            oy = d.oy + my;
            view();
            return;
        case "zoom": {
            const el = $("#rubber");
            el.hidden = false;
            Object.assign(el.style, {
                left: Math.min(e.clientX, d.sx) + "px",
                top: Math.min(e.clientY, d.sy) + "px",
                width: Math.abs(mx) + "px",
                height: Math.abs(my) + "px",
            });
            return;
        }
        case "resize":
            sizeFrom(f, d, dx, dy, e.shiftKey || f.lock);
            info = `${f.w} × ${f.h} px`;
            break;
        case "move":
        case "hit":
            f.x = Math.round(from.x + dx);
            f.y = Math.round(from.y + dy);
            Object.assign(holder(active).style, { left: f.x + "px", top: f.y + "px" });
            return;
        case "domain":
            f.xa.range = limitRange(
                g,
                "x",
                g.xr.map((v) => v - (dx / g.pw) * (g.xr[1] - g.xr[0])),
            );
            f.ya.range = limitRange(
                g,
                "y",
                g.yr.map((v) => v + (dy / g.ph) * (g.yr[1] - g.yr[0])),
            );
            break;
        case "axis": {
            const a = f[j + "a"];
            const across = j === "x" ? dy : dx,
                along = j === "x" ? dx : dy;
            d.along ??= Math.abs(along) > Math.abs(across);
            if (d.along) {
                const domain = j === "x" ? g.xr : g.yr;
                const shift = (j === "x" ? -along / g.pw : along / g.ph) * (domain[1] - domain[0]);
                a.range = limitRange(
                    g,
                    j,
                    domain.map((v) => v + shift),
                );
            } else {
                a.pos = bound(from[j + "a"].pos + across / (j === "x" ? g.ph : g.pw), 0, 1);
                info = `${j.toUpperCase()}   ${Math.round((j === "x" ? 1 - a.pos : a.pos) * 100)}%`;
            }
            break;
        }
        case "tick":
            f[j + "a"].range = resizeRange(g, j, j === "x" ? d.a : d.b, j === "x" ? dx : dy);
            break;
        case "legend": {
            const p = g.objects.legend;
            f.legend.u = bound(p.x + dx, 0, f.w - p.w) / f.w;
            f.legend.v = bound(p.y + dy, 0, f.h - p.h) / f.h;
            break;
        }
        case "float": {
            const p = g.objects[j],
                x = bound(p.x + dx, 0, f.w),
                y = bound(p.y + dy, 0, f.h);
            if (j === "x" || j === "y") {
                const a = f[j + "a"];
                a.tx = x / f.w;
                a.ty = y / f.h;
            } else {
                const i = Number(j.slice(1)),
                    n = f.notes[i];
                if (n.day) {
                    const q = g.point(n.k, g.dates.indexOf(n.day));
                    n.x = x - q[0];
                    n.y = y - q[1];
                } else {
                    n.x = x / f.w;
                    n.y = y / f.h;
                }
            }
            break;
        }
        default:
            return;
    }
    renderOne(active);
    if (d.mode === "tick" || d.along) info = rangeLabel(graphs[active], j);
    if (info) pointTip(e, info);
    if (d.mode === "resize") syncUI();
});
function release() {
    drag = null;
    canvas.style.cursor = "";
    document.body.classList.remove("drag");
    $("#rubber").hidden = true;
    readout.hidden = true;
    hint();
}
function cancelDrag() {
    if (!drag) return;
    ({ sheets, active } = drag.old);
    ox = drag.ox;
    oy = drag.oy;
    release();
    render();
    view();
}
function newText(d, e) {
    const f = current(),
        g = d.g;
    const isPoint = d.mode === "point";
    const n = { x: d.a / f.w, y: d.b / f.h, text: "", size: f.fs, color: f.ya.color };
    if (isPoint) {
        const q = nearest(g, d.a, d.b, d.item, d.obs);
        if (
            !q ||
            q.point[0] < g.left ||
            q.point[0] > g.right ||
            q.point[1] < g.top ||
            q.point[1] > g.bottom
        ) {
            notify(isRegression ? "请靠近观测点标注" : "请点图中有数据的曲线");
            return;
        }
        n.day = g.dates[q.i];
        n.k = q.k;
        n.color = f.lines[q.k].color;
        const value = valLabel(g.values[q.k][q.i]);
        n.text = isRegression ? `(${valLabel(doc.xValues[q.i])}, ${value})` : value;
        n.x = d.a > f.w * 0.68 ? -58 : 58;
        n.y = d.b < g.top + 52 ? 46 : -46;
    }
    f.notes.push(n);
    renderOne(active);
    setTool("select");
    const index = f.notes.length - 1;
    editText = { before: d.old, index };
    editor.hidden = false;
    editor.value = n.text;
    editor.placeholder = isPoint ? "标注" : "输入文字";
    editor.style.fontFamily = fonts[f.font];
    editor.style.fontSize = bound(f.fs * zoom, 12, 28) + "px";
    place(editor, e.clientX - 8, e.clientY + 10);
    editor.focus();
    editor.select();
}
function finishText(drop = false) {
    if (!editText) return;
    const { before, index } = editText,
        n = current().notes[index];
    editText = null;
    editor.hidden = true;
    if (drop || !editor.value.trim()) current().notes.pop();
    else n.text = editor.value.trim();
    commit(before);
    renderOne(active);
}
editor.addEventListener("blur", () => finishText());
editor.addEventListener("keydown", (e) => {
    if (e.isComposing) return;
    if (e.key === "Escape" || e.key === "Enter") {
        e.preventDefault();
        e.stopPropagation();
        finishText(e.key === "Escape");
    }
});
canvas.addEventListener("pointerup", (e) => {
    if (!drag || drag.ptr !== e.pointerId) return;
    const d = drag,
        { mode, item, g } = d,
        f = current();
    release();
    if (mode === "pan") {
        if (!d.moved && tool === "select") {
            selected = false;
            syncUI();
        }
        return;
    }
    if (mode === "zoom") {
        const p = locate(e),
            a = bound(d.a, g.left, g.right),
            b = bound(d.b, g.top, g.bottom);
        const c = bound(p.x - f.x, g.left, g.right),
            v = bound(p.y - f.y, g.top, g.bottom);
        if (Math.abs(a - c) * zoom > 8)
            f.xa.range = limitRange(g, "x", [g.ix(Math.min(a, c)), g.ix(Math.max(a, c))]);
        if (Math.abs(b - v) * zoom > 8)
            f.ya.range = limitRange(g, "y", [g.iy(Math.max(b, v)), g.iy(Math.min(b, v))]);
        if (!d.moved) {
            f.xa.range = shiftScale(g, "x", 0.6, g.ix(a));
            f.ya.range = shiftScale(g, "y", 0.6, g.iy(b));
        }
        commit(d.old);
        renderOne(active);
        setTool("select");
        return;
    }
    if (d.moved && !["text", "point"].includes(mode)) {
        commit(d.old);
        return;
    }
    if (mode === "text" || mode === "point") return newText(d, e);
    if (mode === "axis" || mode === "tick") showPanel("axis" + item.toUpperCase(), e);
    if (mode === "float") showPanel(item.length === 1 ? "axis" + item.toUpperCase() : item, e);
    if (mode === "legend") showPanel("legend", e);
    if (mode === "hit") showPanel("line" + item, e);
});
canvas.addEventListener("pointerleave", () => {
    if (!drag) {
        readout.hidden = true;
        hint();
    }
});
canvas.addEventListener("pointercancel", cancelDrag);
let lastTarget = null,
    wheelOld = null,
    wheelTimer;
canvas.addEventListener("pointerdown", (e) => {
    if (drag) lastTarget = { mode: drag.mode, item: drag.item };
});
canvas.addEventListener("dblclick", (e) => {
    if (!lastTarget || tool !== "select") return;
    const { mode, item } = lastTarget;
    if (mode === "axis" || mode === "tick") {
        hidePanel();
        change((f) => resetAxis(f, item));
    } else if (mode === "move") {
        change((f) => resetView(f));
        notify("已恢复坐标范围");
    } else if (mode === "pan") fit();
});
function resetAxis(f, k) {
    const a = f[k + "a"];
    a.pos = k === "x" ? 1 : 0;
    a.range = a.tx = a.ty = null;
}
function endWheel() {
    if (wheelOld) {
        commit(wheelOld);
        wheelOld = null;
    }
}
canvas.addEventListener(
    "wheel",
    (e) => {
        e.preventDefault();
        if (drag) return;
        const t = target(e);
        readout.hidden = true;
        const scale = Math.exp(bound(-e.deltaY * 0.0015, -0.45, 0.45));
        if (t.mode === "axis" || t.mode === "tick") {
            choose(t.idx);
            wheelOld ??= snapshot();
            clearTimeout(wheelTimer);
            const f = current(),
                g = graphs[active],
                p = locate(e);
            f[t.item + "a"].range = shiftScale(
                g,
                t.item,
                1 / scale,
                t.item === "x" ? g.ix(p.x - f.x) : g.iy(p.y - f.y),
            );
            renderOne(active);
            wheelTimer = setTimeout(endWheel, 220);
            if (!inspector.hidden) showPanel(openKey);
        } else scaleTo(zoom * scale, e.clientX, e.clientY - canvas.getBoundingClientRect().top);
    },
    { passive: false },
);
window.addEventListener("blur", () => {
    cancelDrag();
    space = false;
    setTool(tool);
});
