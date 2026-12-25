"use strict";
// 编辑器只操作图框和视图。每次保存 HTML 都从初始页面及当前配置重新生成。
const $ = (s) => document.querySelector(s),
    $$ = (s) => [...document.querySelectorAll(s)];
const pristine = "<!doctype html>\n" + document.documentElement.outerHTML;
const canvas = $("#canvas"),
    world = $("#world"),
    inspector = $("#inspector"),
    menu = $("#menu");
const props = $("#props"),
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
    delete: "M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
};
function icon(k) {
    return `<svg viewBox="0 0 24 24" class="icon" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="${k === "grip" ? 3 : 1.7}" stroke-linejoin="round" stroke-linecap="round"><path d="${paths[k]}"/></svg>`;
}
$$("[data-icon]").forEach((b) => {
    b.insertAdjacentHTML("afterbegin", icon(b.dataset.icon));
    if (b.title) b.setAttribute("aria-label", b.title);
});
const btn = (a) => $(`[data-act="${a}"]`);
const cleanColor = (c) => typeof c === "string" && /^#[0-9a-f]{6}$/i.test(c);
// 仅读取已知样式字段。导入模板不替换数据、日期、图框位置和标注。
function styleFrom(obj) {
    if (obj?.version !== 3 || !obj.style) throw Error();
    const s = obj.style,
        f = fresh();
    function read(target, value) {
        for (const key of Object.keys(target)) {
            if (!Object.hasOwn(value, key)) continue;
            const val = value[key],
                old = target[key];
            if (old !== null && typeof old === "object" && val && typeof val === "object") read(old, val);
            else if (typeof old === "string" && typeof val === "string") {
                if (["color", "bg"].includes(key) && !cleanColor(val)) throw Error();
                target[key] = val.slice(0, 60);
            } else if (typeof old === "boolean" && typeof val === "boolean") target[key] = val;
            else if ((typeof old === "number" || old === null) && Number.isFinite(val) && key !== "range")
                target[key] = val;
        }
    }
    read(f, s);
    // 更换数据来源时保留整图设置，重建与各条曲线对应的样式。
    const sameSeries = obj.kind === doc.kind && JSON.stringify(obj.groups) === JSON.stringify(seriesNames);
    if (!sameSeries) {
        f.lines = fresh().lines;
        if (Object.hasOwn(themes, f.theme)) setTheme(f, f.theme);
    }
    if (!f.lines.some((l) => l.visible)) throw Error();
    if (!Object.hasOwn(fonts, f.font) || !["both", "none", "x", "y"].includes(f.grid)) throw Error();
    for (const a of [f.xa, f.ya]) {
        a.range = null;
        a.pos = bound(a.pos, 0, 1);
        a.weight = bound(a.weight, 0.3, 6);
        a.density = bound(a.density, 0.5, 2);
    }
    for (const l of f.lines) {
        if (
            !Object.hasOwn(dashes, l.dash) ||
            !["none", "open", "circle", "square", "triangle"].includes(l.mark)
        )
            throw Error();
        l.weight = bound(l.weight, 0.4, 8);
        l.name = l.name.slice(0, 16);
    }
    f.x = f.y = 0;
    f.notes = [];
    f.w = bound(Math.round(f.w), 300, 6000);
    f.h = bound(Math.round(f.h), 200, 4500);
    f.fs = bound(f.fs, 9, 32);
    f.legend.size = bound(f.legend.size, 9, 32);
    return f;
}
function template(f) {
    const s = clone(f);
    for (const k of ["x", "y", "notes"]) delete s[k];
    for (const a of [s.xa, s.ya]) {
        delete a.range;
        delete a.name;
    }
    return { version: 3, style: s, kind: doc.kind, groups: seriesNames };
}
let sheets = [fresh()],
    active = 0,
    selected = true;
let tool = "select",
    drag = null,
    space = false,
    dock = null,
    openKey = null,
    editText = null;
let zoom = 1,
    ox = 0,
    oy = 0,
    toastTimer,
    remembered = null;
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
const singleLine = !isNav && seriesNames.length === 1;
const selector = singleLine ? "曲线" : isNav ? "分组" : "标的";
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
    $("#hint").textContent =
        { zoom: "框选放大 · 双击空白处复位", text: "点图中任意位置", point: "点曲线标注", hand: "拖动画布" }[
            t
        ] || "";
}
function hint(txt = "") {
    if (tool === "select") $("#hint").textContent = txt;
}
const palette = ["#1d2021", "#77828c", "#21568e", "#13766a", "#b36831", "#aa4556", "#6b5798"];
const row = (...xs) => `<div class="row">${xs.join("")}</div>`;
const group = (...xs) => `<section>${xs.join("")}</section>`;
const action = (id, label, other = "") => `<button data-act="${id}" class="wide" ${other}>${label}</button>`;
const chk = (key, title, v) =>
    `<label><input type="checkbox" data-key="${key}" ${v ? "checked" : ""}>${title}</label>`;
const num = (key, label, v, min, max, step = 1) =>
    `<label class="field">${label}<input type="number" data-key="${key}" min="${min}" max="${max}" step="${step}" value="${v}" aria-label="${label}"></label>`;
const range = (key, title, v, min, max, step = 1) =>
    row(
        `<span>${title}</span>`,
        `<input type="range" data-key="${key}" min="${min}" max="${max}" step="${step}" value="${v}" aria-label="${title}"><output>${r(v)}</output>`,
    );
const select = (key, values, v) =>
    `<select data-key="${key}" aria-label="${key}">${Object.entries(values)
        .map(([a, b]) => `<option value="${a}" ${a === v ? "selected" : ""}>${b}</option>`)
        .join("")}</select>`;
const txt = (key, v, max = 40) =>
    `<input maxlength="${max}" type="text" data-key="${key}" value="${esc(v)}" aria-label="文字">`;
const swatches = (key, c) =>
    `<div class="swatches">${palette.map((b) => `<button data-col="${b}" data-for="${key}" class="swatch ${b === c ? "on" : ""}" style="background:${b}" title="${b}"></button>`).join("")}<input type="color" data-key="${key}" value="${c}" title="自定义颜色"></div>`;
function themePicker(f) {
    return `<div class="themes">${Object.entries(themes)
        .map(
            ([k, [a, b, c, face, grid, w]], i) =>
                `<button class="${f.theme === k ? "chosen" : ""}" data-theme="${k}" title="${["黑白", "靛蓝", "松绿", "紫灰"][i]}"><svg viewBox="0 0 85 36" width="89" height="36" fill="none"><path d="M5 2V32H81" stroke="${c}" stroke-width=".75"/>
    ${grid !== "none" ? '<path d="M5 12H81M5 22H81" stroke="#e0e2e3" stroke-width=".75"/>' : ""}
    <path d="M6 28l10-9 6 4 10-15 7 3 8 8 12-10 7 3 14-8" stroke="${a}" stroke-width="${w}"/>
    <path d="M6 27l9-3 9 3 10-8 14 7 13-9 7 3 12-6" stroke="${b}" stroke-width="1.55" stroke-dasharray="4 2"/></svg></button>`,
        )
        .join("")}</div>`;
}
const tone = () => row(action("groups", selector), action("legend", "图例"));
// 各类图表对象共用浮动属性面板，通过 data-key 绑定到当前图框。
function fieldPanel(key) {
    const f = current(),
        g = graphs[active];
    if (key === "groups") {
        const list = f.lines
            .map(
                (s, i) => `<div class="series-row">
      <label><input type="checkbox" data-key="lines.${i}.visible" ${s.visible ? "checked" : ""}>
      <svg width="29" height="14" aria-hidden="true"><path d="M1 7H28" fill="none" stroke="${s.color}" stroke-width="${s.weight}" stroke-dasharray="${dashes[s.dash]}"/></svg>
      <span>${esc(seriesNames[i])}</span></label>
      <button data-only="${i}" title="只看 ${esc(seriesNames[i])}">单独</button>
      <button data-series="${i}" title="调整 ${esc(seriesNames[i])} 样式">${icon("sliders")}</button>
    </div>`,
            )
            .join("");
        return [
            isNav ? "分组净值" : "选择标的",
            group(row(action("showAll", "全部"), isNav ? action("showEnds", "只看首尾") : "")) +
                `<section class="series-list">${list}</section>` +
                group(row(action("legend", "图例"), action("style", "样式"))),
        ];
    }
    if (key === "style")
        return [
            "样式",
            group(themePicker(f), tone()) +
                group(
                    row(
                        "字体",
                        select(
                            "font",
                            { classic: "Times New Roman", sans: "Arial", book: "Georgia", mono: "Consolas" },
                            f.font,
                        ),
                    ),
                    range("fs", "字号", f.fs, 9, 32),
                    row("网格", select("grid", { none: "无", y: "横线", x: "竖线", both: "横纵线" }, f.grid)),
                    row(
                        chk("border", "边框", f.border),
                        chk("base", "基线", f.base),
                        `<label>底色<input data-key="bg" type="color" value="${f.bg}"></label>`,
                    ),
                ) +
                group(
                    row(action("axisX", "X 轴"), action("axisY", "Y 轴"), action("size", "尺寸")),
                    row(action("load", "套用模板"), action("template", "保存模板")),
                ),
        ];
    if (key === "size")
        return [
            "图框",
            group(
                row(num("w", "宽", f.w, 300, 6000), num("h", "高", f.h, 200, 4500)),
                row(chk("lock", "锁定比例", f.lock), "<span>px</span>"),
                row(
                    ...[
                        [960, 540],
                        [720, 540],
                        [540, 540],
                    ].map(
                        ([w, h]) =>
                            `<button data-wh="${w}" class="wide">${w === 960 ? "16∶9" : w === 720 ? "4∶3" : "1∶1"}</button>`,
                    ),
                ),
            ) +
                group(
                    row(num("x", "X", f.x, -1e5, 1e5), num("y", "Y", f.y, -1e5, 1e5)),
                    row(
                        action("duplicate", "复制"),
                        sheets.length > 1 ? action("remove", "删除") : "",
                        action("front", "置顶"),
                    ),
                ),
        ];
    if (key === "axisX" || key === "axisY") {
        const isX = key === "axisX",
            p = isX ? "xa" : "ya",
            a = f[p];
        const digits = (n) => +n.toPrecision(9);
        const [lo, hi] = g.yr;
        const start = bound(Math.ceil(g.xr[0]), 0, g.dates.length - 1),
            end = bound(Math.floor(g.xr[1]), 0, g.dates.length - 1);
        const dateInput = (q, i) =>
            `<input type="date" data-key="${q}" value="${dayOf(g.dates[i])}" min="${dayOf(g.dates[0])}" max="${dayOf(g.dates.at(-1))}" style="max-width:161px">`;
        const interval = isX
            ? row("从", dateInput("from", start)) + row("到", dateInput("to", end))
            : row(
                  num("low", "下限", digits(lo), -1e12, 1e12, "any"),
                  num("high", "上限", digits(hi), -1e12, 1e12, "any"),
              );
        return [
            (isX ? "X" : "Y") + " 轴",
            group(
                row("轴名", txt(p + ".name", a.name, 30)),
                interval,
                row(action("axisReset", "恢复范围与位置")),
            ) +
                group(
                    swatches(p + ".color", a.color),
                    range(p + ".weight", "线宽", a.weight, 0.3, 6, 0.1),
                    range(p + ".density", "密度", a.density, 0.5, 2, 0.1),
                    row(chk(p + ".marks", "刻度线", a.marks), chk(p + ".labels", "刻度值", a.labels)),
                ),
        ];
    }
    if (key === "legend") {
        const a = f.legend;
        return [
            "图例",
            group(
                row(
                    chk("legend.show", "显示", a.show),
                    chk("legend.vertical", "纵排", a.vertical),
                    chk("legend.box", "边框", a.box),
                ),
                range("legend.size", "字号", a.size, 9, 32),
                row(action("legendReset", "恢复位置")),
            ) + group(tone()),
        ];
    }
    if (key.startsWith("line")) {
        const k = Number(key.slice(4)),
            s = f.lines[k],
            p = `lines.${k}.`;
        return [
            seriesNames[k],
            group(
                row(txt(p + "name", s.name, 16)),
                swatches(p + "color", s.color),
                range(p + "weight", "粗细", s.weight, 0.4, 8, 0.1) +
                    row(
                        "线型",
                        select(
                            p + "dash",
                            {
                                solid: "──────",
                                dash: "– – – – – –",
                                dot: "··············",
                                mixed: "– · – · – · –",
                            },
                            s.dash,
                        ),
                    ) +
                    row(
                        "标记",
                        select(
                            p + "mark",
                            {
                                none: "无",
                                circle: "●  实心",
                                open: "○  空心",
                                square: "■  方块",
                                triangle: "▲  三角",
                            },
                            s.mark,
                        ),
                    ),
                row(chk(p + "fill", "填充", s.fill)),
            ) + group(tone()),
        ];
    }
    const j = Number(key.slice(1)),
        n = f.notes[j],
        p = `notes.${j}.`;
    return [
        n.day ? "标注" : "文字",
        group(
            row(txt(p + "text", n.text, 60)),
            swatches(p + "color", n.color),
            range(p + "size", "字号", n.size, 9, 48),
            row(action("deleteNote", "删除")),
        ),
    ];
}
function hidePanel(restoreCamera = true) {
    inspector.hidden = true;
    openKey = null;
    btn("style").classList.remove("open");
    if (dock && restoreCamera) {
        [ox, oy, zoom] = dock;
        view();
    }
    dock = null;
}
function place(el, x, y) {
    const a = bound(x, 7, innerWidth - el.offsetWidth - 7),
        b = bound(y, 7, innerHeight - el.offsetHeight - 7);
    el.style.left = a + "px";
    el.style.top = b + "px";
}
function showPanel(key, at = null) {
    const old = openKey;
    openKey = key;
    selected = true;
    inspector.hidden = false;
    const [title, body] = fieldPanel(key);
    $("#grip strong").textContent = title;
    props.innerHTML = body;
    if (old !== key) props.scrollTop = 0;
    const right = innerWidth - inspector.offsetWidth - 14;
    let x = right,
        y = canvas.getBoundingClientRect().top + 16;
    if (innerWidth <= 730) {
        x = innerWidth / 2 - inspector.offsetWidth / 2;
        y = innerHeight - inspector.offsetHeight - 9;
    }
    if (remembered) [x, y] = remembered;
    if (
        at &&
        at.clientX > x - 12 &&
        at.clientX < x + inspector.offsetWidth + 12 &&
        at.clientY >= y - 10 &&
        at.clientY <= y + inspector.offsetHeight + 12
    ) {
        if (innerWidth > 730) x = at.clientX > innerWidth / 2 ? 14 : right;
        else if (at.clientY > innerHeight / 2) y = 60;
    }
    place(inspector, x, y);
    syncUI();
    if (!remembered && !old && key !== "size" && key !== "axisX" && key !== "axisY" && sheets.length === 1) {
        const f = current(),
            pad = 18;
        if (innerWidth > 730) {
            const l = x < 50 ? x + inspector.offsetWidth + pad : pad;
            const rightEdge = x < 50 ? innerWidth - pad : x - pad;
            if (
                (ox + f.x * zoom < l || ox + (f.x + f.w) * zoom > rightEdge) &&
                f.w * zoom < innerWidth * 1.04
            ) {
                dock = [ox, oy, zoom];
                const nz = Math.min(zoom, (rightEdge - l) / f.w);
                ox = (l + rightEdge) / 2 - (f.x + f.w / 2) * nz;
                oy += (f.y + f.h / 2) * (zoom - nz);
                zoom = nz;
                view();
            }
        } else {
            const head = canvas.getBoundingClientRect().top;
            const top = y < 100 ? inspector.offsetTop + inspector.offsetHeight - head + 14 : 60;
            const bottom = y < 100 ? innerHeight - head - 49 : inspector.offsetTop - head - 15;
            if (bottom - top > 100) {
                dock = [ox, oy, zoom];
                zoom = Math.min(zoom, (bottom - top) / f.h);
                ox = innerWidth / 2 - (f.x + f.w / 2) * zoom;
                oy = (top + bottom) / 2 - (f.y + f.h / 2) * zoom;
                view();
            }
        }
    }
}
function applyProp(el) {
    const key = el.dataset.key,
        f = current(),
        g = graphs[active];
    let v = el.type === "checkbox" ? el.checked : el.value;
    if (key.endsWith(".visible") && !v && g.ids.length === 1) {
        el.checked = true;
        notify("至少保留一条曲线");
        return;
    }
    if (["number", "range"].includes(el.type)) {
        if (!v || !Number.isFinite(+v)) return;
        v = bound(+v, +el.min, +el.max);
    }
    if (key === "low" || key === "high") {
        const q = g.yr.slice();
        q[key === "low" ? 0 : 1] = v;
        if (q[1] - q[0] > 1e-10 * Math.max(1, Math.abs(q[0]))) f.ya.range = q;
        else notify("上限须大于下限");
    } else if (key === "from" || key === "to") {
        if (!v) return;
        const first = key === "from" ? v : $("[data-key=from]").value,
            last = key === "to" ? v : $("[data-key=to]").value;
        const a = g.dates.findIndex((d) => dayOf(d) >= first),
            b = g.dates.findLastIndex((d) => dayOf(d) <= last);
        if (a >= 0 && b >= a) {
            const pad = a === b ? 0.5 : 0;
            f.xa.range = [a - pad, b + pad];
        } else notify("区间内没有观测日");
    } else if (key === "w" || key === "h") {
        if (f.lock) {
            const factor = bound(
                v / f[key],
                Math.max(300 / f.w, 200 / f.h),
                Math.min(6000 / f.w, 4500 / f.h),
            );
            f.w = Math.round(f.w * factor);
            f.h = Math.round(f.h * factor);
        } else f[key] = Math.round(v);
    } else {
        const keys = key.split("."),
            last = keys.pop(),
            obj = keys.reduce((a, k) => a[k], f);
        obj[last] = v;
        if (key.startsWith("lines.") || key.includes("color") || ["grid", "font", "bg"].includes(key))
            f.theme = "custom";
    }
}
let pending = null;
props.addEventListener("input", (e) => {
    const el = e.target;
    if (!["range", "color"].includes(el.type) || !el.dataset.key) return;
    pending ??= snapshot();
    applyProp(el);
    renderOne(active);
    if (el.type === "range") el.nextElementSibling.textContent = el.value;
});
props.addEventListener("change", (e) => {
    if (!e.target.dataset.key) return;
    const el = e.target,
        old = pending || snapshot();
    pending = null;
    applyProp(el);
    commit(old);
    renderOne(active);
    if (["number", "date", "color"].includes(el.type)) showPanel(openKey);
});
props.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.matches("input")) e.target.blur();
});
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
    if (tool === "point") return { mode: tool, idx, item: e.target.closest("[data-hit]")?.dataset.hit };
    if (tool !== "select") return { mode: tool, idx };
    const p = e.target.closest("[data-resize],[data-legend],[data-float],[data-axis],[data-tick],[data-hit]");
    if (p) {
        for (const key of ["resize", "legend", "float", "axis", "tick", "hit"]) {
            if (p.dataset[key] !== undefined) return { mode: key, idx, item: p.dataset[key] };
        }
    }
    return { mode: e.altKey ? "domain" : "move", idx };
}
function nearest(g, a, b, hit) {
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
    const full = axis === "x",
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
    if (key === "y") return g.yr.map((n) => valLabel(n)).join(" – ");
    return [Math.ceil(g.xr[0]), Math.floor(g.xr[1])]
        .map((i) => g.dates[bound(i, 0, g.dates.length - 1)])
        .join(" – ");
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
        const point = nearest(g, p.x - f.x, p.y - f.y, t.item);
        if (!point) return;
        const { i, k } = point;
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
        const q = nearest(g, d.a, d.b, d.item);
        if (
            !q ||
            q.point[0] < g.left ||
            q.point[0] > g.right ||
            q.point[1] < g.top ||
            q.point[1] > g.bottom
        ) {
            notify("请点图中有数据的曲线");
            return;
        }
        n.day = g.dates[q.i];
        n.k = q.k;
        n.color = f.lines[q.k].color;
        n.text = valLabel(g.values[q.k][q.i]);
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
let movePanel;
const grip = $("#grip");
grip.onpointerdown = (e) => {
    if (e.target.closest("button")) return;
    e.preventDefault();
    movePanel = [e.clientX - inspector.offsetLeft, e.clientY - inspector.offsetTop];
    grip.setPointerCapture(e.pointerId);
};
grip.onpointermove = (e) => {
    if (!movePanel) return;
    place(inspector, e.clientX - movePanel[0], e.clientY - movePanel[1]);
    remembered = [inspector.offsetLeft, inspector.offsetTop];
};
grip.onpointerup = grip.onpointercancel = () => (movePanel = null);
window.addEventListener("blur", () => {
    cancelDrag();
    space = false;
    setTool(tool);
});
function saveAs(name, value, type) {
    const a = document.createElement("a"),
        file = value instanceof Blob ? value : new Blob([value], { type });
    a.href = URL.createObjectURL(file);
    a.download = name;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 15000);
}
// SVG、PNG 和打印共用图框边界，导出尺寸独立于屏幕上的画布缩放。
function art(only = false) {
    const list = only ? [current()] : sheets;
    const { x, y, w, h } = bounds(list);
    const body = list
        .map((f, i) => {
            const g = boxFor(f);
            const description = [chartTitle, g.dates[0], g.dates.at(-1)].join(" · ");
            return `<svg x="${f.x - x}" y="${f.y - y}" width="${f.w}" height="${f.h}" viewBox="0 0 ${f.w} ${f.h}" overflow="hidden"><title>${esc(description)}</title>${paint(f, g, "out" + i, true)}</svg>`;
        })
        .join("");
    return {
        w,
        h,
        src: `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><rect width="100%" height="100%" fill="#ffffff"/>${body}</svg>`,
    };
}
async function png(only) {
    const { src, w, h } = art(only),
        factor = Math.min(3, Math.floor(15000 / Math.max(w, h)), Math.floor(Math.sqrt(4e7 / (w * h))));
    if (factor < 1) return notify("画布过大，请导出 SVG 或单张图");
    const c = document.createElement("canvas");
    c.width = w * factor;
    c.height = h * factor;
    const img = new Image();
    img.src = URL.createObjectURL(new Blob([src], { type: "image/svg+xml" }));
    try {
        await img.decode();
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        const file = await new Promise((resolve) => c.toBlob(resolve));
        if (!file) throw Error();
        saveAs("Portalyze.png", file);
    } finally {
        URL.revokeObjectURL(img.src);
    }
}
function saveFile() {
    const data = JSON.stringify({ ...doc, snapshot: snapshot() }).replaceAll("<", "\\u003c");
    saveAs(
        "Portalyze-edited.html",
        pristine.replace($("#payload").textContent, () => data),
        "text/html;charset=utf-8",
    );
}
function saveCsv() {
    const g = graphs[active];
    // 来自用户数据的名称可能含逗号、双引号或表格软件的公式前缀。
    function heading(name) {
        const safe = /^\s*[=+@-]/.test(name) ? "'" + name : name;
        return '"' + safe.replaceAll('"', '""') + '"';
    }
    const asset = doc.kind === "asset" ? heading(seriesNames[0]) : null;
    let header;
    if (doc.kind === "account") header = ["date", "equity"];
    else if (asset) header = ["timestamp", "asset", heading(doc.title)];
    else if (isNav) header = ["date", ...g.ids.map((k) => seriesNames[k] + "_nav")];
    else header = ["timestamp", ...g.ids.map((k) => heading(seriesNames[k]))];
    saveAs(
        isNav ? "Portalyze-group-nav.csv" : "Portalyze-" + doc.kind + ".csv",
        "\ufeff" +
            [
                header.join(","),
                ...g.dates.map((s, i) =>
                    (asset ? [s, asset, g.values[0][i]] : [s, ...g.ids.map((k) => g.values[k][i])]).join(","),
                ),
            ].join("\r\n"),
        "text/csv;charset=utf-8",
    );
}
window.addEventListener("beforeprint", () => {
    if ($("#printed")) return;
    const { src, w, h } = art(),
        div = document.createElement("div");
    div.id = "printed";
    div.hidden = true;
    div.innerHTML = src;
    div.firstElementChild.style.cssText = "width:100%;height:90vh;display:block";
    $("#print").textContent = `@page{size:A4 ${w >= h ? "landscape" : "portrait"};margin:12mm}`;
    document.body.append(div);
});
window.addEventListener("afterprint", () => $("#printed")?.remove());
$("#load").onchange = async (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    try {
        if (file.size > 75000) throw Error();
        const s = styleFrom(JSON.parse(await file.text()));
        change((f) => {
            const keep = { x: f.x, y: f.y, notes: f.notes };
            s.xa.name = f.xa.name;
            s.ya.name = f.ya.name;
            Object.assign(f, s, keep);
        });
        hidePanel();
        fit();
        notify("已套用样式");
    } catch {
        notify("请选择从图表导出的样式文件");
    }
};
function exportMenu(anchor) {
    if (!menu.hidden) {
        menu.hidden = true;
        return;
    }
    hidePanel();
    setTool("select");
    const item = (id, text, ext = "") =>
        `<button data-act="${id}">${text}${ext ? `<small>${ext}</small>` : ""}</button>`;
    let out = "";
    if (sheets.length > 1) out += '<div class="sub">全部图表</div>';
    out += item("svg", "矢量图", "SVG") + item("png", "高清图片", "PNG") + item("print", "打印", "PDF");
    if (sheets.length > 1)
        out +=
            '<hr><div class="sub">当前图表</div>' +
            item("oneSvg", "矢量图", "SVG") +
            item("onePng", "高清图片", "PNG");
    out +=
        item("csv", isNav ? "所选分组数据" : "曲线数据", "CSV") +
        "<hr>" +
        item("html", "保存可编辑副本", "HTML") +
        item("template", "保存样式", "JSON");
    menu.innerHTML = out;
    menu.hidden = false;
    const b = anchor.getBoundingClientRect();
    place(menu, b.right - menu.offsetWidth, b.bottom + 8);
}
function showSeries(predicate) {
    change((f) => f.lines.forEach((s, i) => (s.visible = predicate(i, f.lines.length))));
    showPanel("groups");
}
function styleAction(key) {
    return () => {
        if (!inspector.hidden && ["groups", "style", "line0"].includes(key) && openKey === key) hidePanel();
        else {
            setTool("select");
            showPanel(key);
        }
    };
}
const actions = {
    undo: () => restore(past, future),
    redo: () => restore(future, past),
    minus: () => scaleTo(zoom / 1.2),
    plus: () => scaleTo(zoom * 1.2),
    actual: () => scaleTo(1),
    fit,
    close: hidePanel,
    style: styleAction("style"),
    kind: styleAction(singleLine ? "line0" : "groups"),
    groups: styleAction(singleLine ? "line0" : "groups"),
    showAll: () => showSeries(() => true),
    showEnds: () => showSeries((i, n) => i === 0 || i === n - 1),
    size: styleAction("size"),
    legend: styleAction("legend"),
    axisX: styleAction("axisX"),
    axisY: styleAction("axisY"),
    axisReset() {
        change((f) => resetAxis(f, openKey === "axisX" ? "x" : "y"));
        showPanel(openKey);
    },
    legendReset() {
        change((f) => {
            f.legend.u = f.legend.v = null;
        });
    },
    duplicate() {
        hidePanel();
        duplicateFigure();
    },
    remove: removeFigure,
    front() {
        const old = snapshot();
        sheets.push(sheets.splice(active, 1)[0]);
        active = sheets.length - 1;
        commit(old);
        render();
    },
    deleteNote() {
        change((f) => f.notes.splice(Number(openKey.slice(1)), 1));
        hidePanel();
    },
    svg: () => saveAs("Portalyze.svg", art().src, "image/svg+xml"),
    oneSvg: () => saveAs("Portalyze.svg", art(true).src, "image/svg+xml"),
    png: () => png(false),
    onePng: () => png(true),
    csv: saveCsv,
    html: saveFile,
    print: () => window.print(),
    template: () =>
        saveAs("portalyze-style.json", JSON.stringify(template(current()), null, 2), "application/json"),
    load: () => $("#load").click(),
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
        if (d.only !== undefined) showSeries((i) => i === Number(d.only));
        if (d.series !== undefined) showPanel("line" + d.series);
        if (d.tool) {
            hidePanel();
            setTool(d.tool === tool ? "select" : d.tool);
        }
        if (d.theme) {
            change((f) => setTheme(f, d.theme));
            showPanel("style");
        }
        if (d.col) {
            const ids = d.for.split("."),
                last = ids.pop();
            change((f) => {
                ids.reduce((obj, j) => obj[j], f)[last] = d.col;
                f.theme = "custom";
            });
            showPanel(openKey);
        }
        if (d.wh) {
            change((f) => {
                f.w = Number(d.wh);
                f.h = 540;
            });
            showPanel("size");
            fit();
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
setTool("select");
render();
fit();
