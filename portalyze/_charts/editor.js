"use strict";
// 画布状态、工具栏、图框和历史记录。
const $ = (s) => document.querySelector(s),
    $$ = (s) => [...document.querySelectorAll(s)];
// 在插入图标和图表前保留初始页面，用于另存可编辑副本。
const pristine = "<!doctype html>\n" + document.documentElement.outerHTML;
const canvas = $("#canvas"),
    world = $("#world"),
    readout = $("#readout"),
    editor = $("#inline");
const paths = {
    pointer: "M5 3l15 10-7.2 1.3L9 21z",
    hand: "M7.8 13V6a1.7 1.7 0 0 1 3.4 0V3.8a1.7 1.7 0 0 1 3.4 0V6a1.7 1.7 0 0 1 3.4 0v2a1.7 1.7 0 0 1 3.4 0v5.5C21.4 19 18 22 13 22c-4 0-6-2-8-5.4l-2.3-4.2a1.8 1.8 0 0 1 3-2zM11.2 6v5m3.4-5v5M18 8v4",
    zoom: "M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M16 16l5 5M7.5 10h6m-3-3v6",
    text: "M4 7V4h16v3M12 4v16M8 20h8",
    point: "M5 19 17 7m-7 0h7v7M5 16a3 3 0 1 1-.1 0",
    undo: "M8 5l-6 6 6 6m-6-6h12c5 0 7 2 7 7",
    redo: "m16 5 6 6-6 6m6-6H10c-5 0-7 2-7 7",
    down: "m6 9 6 6 6-6",
    minus: "M5 12h14",
    plus: "M5 12h14M12 5v14",
    close: "m6 6 12 12M18 6 6 18",
    sliders:
        "M3 7h9m5 0h4M3 17h4m5 0h9M17 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M12 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
    size: "M4 5h16v14H4zM8 15l8-6m-5 0h5v4M8 11v4h5",
    fit: "M3 9V4h6m6 0h6v5m0 6v5h-6m-6 0H3v-5",
    grip: "M8 5v.3m8-.3v.3M8 12v.3m8-.3v.3M8 19v.3m8-.3v.3",
    copy: "M8 8h13v13H8zM3 16V3h13",
};
function icon(k) {
    return `<svg viewBox="0 0 24 24" class="icon" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="${k === "grip" ? 3 : 1.7}" stroke-linejoin="round" stroke-linecap="round"><path d="${paths[k]}"/></svg>`;
}
$$("[data-icon]").forEach((b) => {
    b.insertAdjacentHTML("afterbegin", icon(b.dataset.icon));
    if (b.title) b.setAttribute("aria-label", b.title);
});
const btn = (a) => $(`[data-act="${a}"]`);
let sheets = [fresh()],
    active = 0,
    selected = true;
let tool = "select",
    drag = null,
    space = false,
    editText = null;
let zoom = 1,
    ox = 0,
    oy = 0,
    toastTimer;
const graphs = [],
    past = [],
    future = [];
const current = () => sheets[active];
const holder = (i) => world.children[i];
const snapshot = () => clone({ sheets, active });
const corners = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];
function notify(msg, ms = 1900) {
    clearTimeout(toastTimer);
    $("#notice").hidden = false;
    $("#notice").textContent = msg;
    toastTimer = setTimeout(() => ($("#notice").hidden = true), ms);
}
if (doc.snapshot) {
    sheets = doc.snapshot.sheets;
    active = doc.snapshot.active;
} else if (innerWidth < 600) {
    Object.assign(sheets[0], { w: 480, h: 448, fs: 16 });
}
function view() {
    world.style.transform = `translate(${ox}px,${oy}px) scale(${zoom})`;
    world.style.setProperty("--inv", 1 / zoom);
    btn("actual").textContent = Math.round(zoom * 100) + "%";
    canvas.style.backgroundPosition = `${ox % 18}px ${oy % 18}px`;
}
function area() {
    const mobile = innerWidth <= 730 ? 59 : 0;
    const w = canvas.clientWidth,
        h = canvas.clientHeight - 42 - mobile;
    return { w, h, cx: w / 2, cy: mobile + h / 2 };
}
function bounds(items = sheets) {
    const x = Math.min(...items.map((s) => s.x)),
        y = Math.min(...items.map((s) => s.y));
    return {
        x,
        y,
        w: Math.max(...items.map((s) => s.x + s.w)) - x,
        h: Math.max(...items.map((s) => s.y + s.h)) - y,
    };
}
function fit() {
    dock = null;
    const a = area(),
        b = bounds();
    zoom = Math.min(1, Math.max(0.02, (a.w - 54) / b.w), Math.max(0.02, (a.h - 52) / b.h));
    ox = Math.round(a.cx - (b.x + b.w / 2) * zoom);
    oy = Math.round(a.cy - (b.y + b.h / 2) * zoom);
    view();
}
function scaleTo(value, x = area().cx, y = area().cy) {
    dock = null;
    const v = bound(value, 0.02, 5);
    ox = x - ((x - ox) * v) / zoom;
    oy = y - ((y - oy) * v) / zoom;
    zoom = v;
    view();
}
function locate(e) {
    return { x: (e.clientX - ox) / zoom, y: (e.clientY - canvas.getBoundingClientRect().top - oy) / zoom };
}
function syncUI() {
    const f = current();
    $("#dimensions").textContent = `${f.w} × ${f.h} px`;
    $("#kind").textContent = singleLine
        ? selector
        : `${selector}  ${f.lines.filter((l) => l.visible).length}/${f.lines.length}`;
    btn("kind").title = singleLine ? "调整曲线样式" : "选择" + selector;
    btn("undo").disabled = !past.length;
    btn("redo").disabled = !future.length;
    [...world.children].forEach((el, i) => el.classList.toggle("selected", selected && i === active));
    btn("style").classList.toggle("open", !inspector.hidden && openKey === "style");
}
function renderOne(i) {
    const f = sheets[i],
        g = boxFor(f);
    graphs[i] = g;
    const outer = holder(i),
        svg = outer.querySelector("svg");
    Object.assign(outer.style, { left: f.x + "px", top: f.y + "px", width: f.w + "px", height: f.h + "px" });
    svg.setAttribute("viewBox", `0 0 ${f.w} ${f.h}`);
    svg.setAttribute("aria-label", chartTitle);
    svg.innerHTML = paint(f, g, "plot" + i);
}
function render() {
    world.innerHTML = sheets
        .map(
            (f, i) =>
                `<div class="figure" data-idx="${i}"><svg class="paper" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg" role="img"></svg>${corners.map((d) => `<b data-resize="${d}" style="left:${d.includes("w") ? 0 : d.includes("e") ? 100 : 50}%;top:${d.includes("n") ? 0 : d.includes("s") ? 100 : 50}%"></b>`).join("")}</div>`,
        )
        .join("");
    sheets.forEach((_, i) => renderOne(i));
    syncUI();
}
// 撤销按一次手势记录，不在拖动的每一帧复制历史。
function commit(old) {
    if (JSON.stringify(old.sheets) !== JSON.stringify(sheets)) {
        past.push(old);
        if (past.length > 70) past.shift();
        future.length = 0;
    }
    syncUI();
}
function change(fn, all = false) {
    const old = snapshot();
    fn(current());
    commit(old);
    if (all) render();
    else renderOne(active);
}
function restore(stack, other) {
    if (!stack.length) return;
    hidePanel();
    other.push(snapshot());
    ({ sheets, active } = stack.pop());
    selected = true;
    render();
}
function duplicateFigure() {
    const old = snapshot(),
        f = clone(current());
    const beside = innerWidth > 730;
    do {
        if (beside) f.x += f.w + 54;
        else f.y += f.h + 54;
    } while (sheets.some((q) => q.x < f.x + f.w && q.x + q.w > f.x && q.y < f.y + f.h && q.y + q.h > f.y));
    sheets.push(f);
    active = sheets.length - 1;
    selected = true;
    commit(old);
    render();
    fit();
}
function removeFigure() {
    if (sheets.length < 2) {
        notify("画布上需保留一张图");
        return;
    }
    const old = snapshot();
    sheets.splice(active, 1);
    active = Math.max(0, active - 1);
    commit(old);
    hidePanel();
    render();
    fit();
}
function setTool(t) {
    tool = t;
    canvas.dataset.mode = space ? "hand" : t;
    $$("[data-tool]").forEach((b) => b.classList.toggle("active", b.dataset.tool === canvas.dataset.mode));
    $("#hint").textContent = {
        zoom: "框选放大 · 双击空白处复位",
        text: "点图中任意位置",
        point: isRegression ? "点观测值标注" : "点曲线标注",
        hand: "拖动画布",
    }[t] || "";
}
function hint(txt = "") {
    if (tool === "select") $("#hint").textContent = txt;
}
function place(el, x, y) {
    const a = bound(x, 7, innerWidth - el.offsetWidth - 7),
        b = bound(y, 7, innerHeight - el.offsetHeight - 7);
    el.style.left = a + "px";
    el.style.top = b + "px";
}
const actions = {
    undo: () => restore(past, future),
    redo: () => restore(future, past),
    minus: () => scaleTo(zoom / 1.2),
    plus: () => scaleTo(zoom * 1.2),
    actual: () => scaleTo(1),
    fit,
    duplicate() {
        hidePanel();
        duplicateFigure();
    },
};
document.addEventListener(
    "pointerdown",
    (e) => {
        endWheel();
        if (!e.target.closest("#menu,[data-act=export]")) menu.hidden = true;
        if (editText && e.target !== editor) finishText();
    },
    true,
);
document.addEventListener("click", async (e) => {
    const b = e.target.closest("button");
    if (!b || b.disabled) return;
    const d = b.dataset;
    if (d.act === "export") return exportMenu(b);
    menu.hidden = true;
    try {
        selectProperty(d);
        if (d.tool) {
            hidePanel();
            setTool(d.tool === tool ? "select" : d.tool);
        }
        if (Object.hasOwn(actions, d.act)) await actions[d.act]();
    } catch (error) {
        console.error(error);
        notify("操作没完成，请重试");
    }
});
window.addEventListener("keydown", (e) => {
    if (e.isComposing) return;
    if (e.key === "Escape") {
        if (drag) cancelDrag();
        else if (!menu.hidden) menu.hidden = true;
        else if (!inspector.hidden) hidePanel();
        else if (tool !== "select") setTool("select");
        else {
            selected = false;
            syncUI();
        }
        return;
    }
    if (drag || e.target.matches("input,select,textarea")) return;
    const key = e.key.toLowerCase(),
        mod = e.ctrlKey || e.metaKey;
    if (mod && key === "s") {
        e.preventDefault();
        saveFile();
        return;
    }
    if (e.code === "Space") {
        e.preventDefault();
        space = true;
        canvas.dataset.mode = "hand";
        return;
    }
    if (!mod && key === "f") {
        fit();
        return;
    }
    if (mod && ["z", "y", "d"].includes(key)) {
        e.preventDefault();
        endWheel();
        if (key === "d") actions.duplicate();
        else if (key === "y" || e.shiftKey) actions.redo();
        else actions.undo();
        return;
    }
    if (mod || e.altKey) return;
    const hot = { v: "select", h: "hand", z: "zoom", t: "text", n: "point" };
    if (hot[key]) {
        hidePanel();
        setTool(hot[key]);
    }
    if (key === "delete" && selected) {
        if (openKey?.startsWith("t")) actions.deleteNote();
        else removeFigure();
    }
    if (e.key.startsWith("Arrow") && selected) {
        const n = e.shiftKey ? 10 : 1;
        e.preventDefault();
        change((f) => {
            f.x += (key === "arrowright" ? 1 : key === "arrowleft" ? -1 : 0) * n;
            f.y += (key === "arrowdown" ? 1 : key === "arrowup" ? -1 : 0) * n;
        });
    }
});
window.addEventListener("keyup", (e) => {
    if (e.code === "Space") {
        space = false;
        setTool(tool);
    }
});
window.addEventListener("resize", () => {
    if (document.hidden) return;
    menu.hidden = true;
    fit();
    if (!inspector.hidden) place(inspector, inspector.offsetLeft, inspector.offsetTop);
});
