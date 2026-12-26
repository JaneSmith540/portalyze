// 文件保存、打印与样式模板。
const menu = $("#menu");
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
    if (!Object.hasOwn(fonts, f.font) || !Object.hasOwn(chineseFonts, f.fontZh)) throw Error();
    if (!["both", "none", "x", "y"].includes(f.grid)) throw Error();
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
    else if (isRegression)
        header = ["timestamp", heading(doc.xLabel), ...g.ids.map((k) => heading(doc.yLabel + (k ? "_fitted" : "")))];
    else header = ["timestamp", ...g.ids.map((k) => heading(seriesNames[k]))];
    saveAs(
        isNav ? "Portalyze-group-nav.csv" : "Portalyze-" + doc.kind + ".csv",
        "\ufeff" +
            [
                header.join(","),
                ...g.dates.map((s, i) => {
                    const fields = asset ? [s, asset] : isRegression ? [s, doc.xValues[i]] : [s];
                    return [...fields, ...g.ids.map((k) => g.values[k][i])].join(",");
                }),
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
        item("csv", isNav ? "所选分组数据" : isRegression ? "回归数据" : "曲线数据", "CSV") +
        "<hr>" +
        item("html", "保存可编辑副本", "HTML") +
        item("template", "保存样式", "JSON");
    menu.innerHTML = out;
    menu.hidden = false;
    const b = anchor.getBoundingClientRect();
    place(menu, b.right - menu.offsetWidth, b.bottom + 8);
}
Object.assign(actions, {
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
});
