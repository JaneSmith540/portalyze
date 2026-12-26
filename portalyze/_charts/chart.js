"use strict";
// 原始数据只读。每个图框单独保存尺寸、可见曲线、坐标轴和样式。
const doc = JSON.parse(document.getElementById("payload").textContent);
const esc = (v) =>
    String(v).replace(
        /[<>&"']/g,
        (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&#39;" })[c],
    );
const bound = (v, a, b) => Math.max(a, Math.min(b, v));
const r = (n) => Math.round(n * 1000) / 1000;
const clone = (v) => JSON.parse(JSON.stringify(v));
const isNav = doc.kind === "group_nav";
const isRegression = doc.kind === "regression";
// 散点保留时间顺序，直线只连接横坐标最小和最大的两个拟合值。
const fitEnds = isRegression && doc.xValues.reduce(([lo, hi], x, i) =>
    [x < doc.xValues[lo] ? i : lo, x > doc.xValues[hi] ? i : hi], [0, 0]);
const seriesNames = doc.seriesNames;
const chartTitle = doc.title;
const dayOf = (stamp) => stamp.slice(0, 10);
document.title = "Portalyze · " + chartTitle;
const fonts = {
    classic: "Times New Roman",
    sans: "Arial",
    book: "Georgia",
    mono: "Consolas",
    cambria: "Cambria",
    calibri: "Calibri",
};
const chineseFonts = {
    auto: "自动",
    SimSun: "宋体",
    SimHei: "黑体",
    KaiTi: "楷体",
    FangSong: "仿宋",
    "Microsoft YaHei": "微软雅黑",
};
function fontFamily({ font, fontZh = "auto" }) {
    // 英文字体排在前面，中文字符再使用所选字体。自动沿用旧模板的搭配。
    const serif = ["classic", "book", "cambria"].includes(font);
    const defaultZh = serif ? '"Noto Serif CJK SC", SimSun' : '"Microsoft YaHei"';
    const zh = fontZh === "auto" ? defaultZh : `"${fontZh}"`;
    const fallback = font === "mono" ? "monospace" : serif ? "serif" : "sans-serif";
    return `"${fonts[font]}", ${zh}, ${fallback}`;
}
const themes = {
    ink: ["#191c1d", "#808488", "#262a2a", "classic", "none", 1.9],
    ocean: ["#235597", "#b17340", "#2b3744", "sans", "y", 2.1],
    pine: ["#116457", "#94846b", "#243b37", "book", "none", 2],
    slate: ["#513c73", "#419297", "#413a4d", "sans", "both", 2.2],
};
const dashes = { solid: "none", dash: "8 5", dot: "1.5 5", mixed: "10 5 2 5" };
const measure = document.createElement("canvas").getContext("2d");
function textWidth(value, px, face) {
    measure.font = `${px}px ${face}`;
    return Math.ceil(measure.measureText(value).width);
}
function freshAxis(pos, name) {
    return {
        pos,
        name,
        tx: null,
        ty: null,
        range: null,
        color: "#262a2a",
        weight: 1,
        marks: true,
        labels: true,
        density: 1,
    };
}
function groupStroke(i, theme) {
    const [a, b] = themes[theme],
        last = seriesNames.length - 1;
    if (isRegression)
        return { color: i ? b : a, dash: "solid", weight: i ? 2.3 : 3, mark: i ? "none" : "circle" };
    const end = i === 0 || i === last;
    const shade = i < last && i <= last / 2 ? b : a;
    const mix = end ? 0 : 0.18 + 0.44 * (1 - Math.abs((2 * i) / last - 1));
    const color = shade.replace(/[a-f\d]{2}/gi, (hex) =>
        Math.round(parseInt(hex, 16) * (1 - mix) + 255 * mix)
            .toString(16)
            .padStart(2, "0"),
    );
    return {
        color,
        dash: i === last ? "solid" : i === 0 ? "dash" : ["solid", "mixed", "dot", "dash"][i % 4],
        weight: end ? 2.25 : 1.45,
    };
}
function fresh() {
    const parts = doc.dates,
        first = parts[0].slice(0, 4),
        last = parts.at(-1).slice(0, 4);
    const oneDay = dayOf(parts[0]) === dayOf(parts.at(-1));
    const period = oneDay ? dayOf(parts[0]) : first === last ? first + " 年" : first + " – " + last;
    const theme = isRegression ? "ocean" : "ink";
    return {
        x: 0,
        y: 0,
        w: 980,
        h: 544,
        theme,
        font: themes[theme][3],
        fontZh: "auto",
        fs: 16,
        bg: "#ffffff",
        grid: themes[theme][4],
        border: false,
        base: false,
        lock: false,
        xa: freshAxis(1, isRegression ? doc.xLabel + " 收益率" : period),
        ya: freshAxis(0, isRegression ? doc.yLabel + " 收益率" : chartTitle),
        legend: {
            show:
                isNav ||
                (seriesNames.length <= 12 && (seriesNames.length > 1 || seriesNames[0] !== chartTitle)),
            u: null,
            v: null,
            vertical: false,
            size: 15,
            box: false,
        },
        lines: seriesNames.map((name, i) => ({
            name,
            visible: true,
            mark: "none",
            ...groupStroke(i, theme),
            fill: false,
        })),
        notes: [],
    };
}
function setTheme(f, t) {
    const [, , c, face, grid] = themes[t];
    f.theme = t;
    f.font = face;
    f.fontZh = "auto";
    f.grid = grid;
    f.xa.color = f.ya.color = c;
    f.lines.forEach((s, i) =>
        Object.assign(s, {
            fill: false,
            mark: "none",
            ...groupStroke(i, t),
        }),
    );
}
function resetView(f) {
    f.xa.range = f.ya.range = null;
}
function nice(raw) {
    const p = 10 ** Math.floor(Math.log10(Math.max(1e-12, raw)));
    return [1, 2, 2.5, 5, 10].reduce((a, b) => (Math.abs(a * p - raw) < Math.abs(b * p - raw) ? a : b)) * p;
}
function numericDomain(values) {
    let a = Infinity,
        b = -Infinity;
    for (const row of values)
        for (const val of row) {
            if (val === null) continue;
            a = Math.min(a, val);
            b = Math.max(b, val);
        }
    // 单独勾选没有有效观测的标的时保留空白坐标系。
    if (a === Infinity) a = b = 0;
    if (b - a < Math.max(1, Math.abs(a)) * 1e-10) {
        const pad = Math.max(0.01, Math.abs(a) * 0.02);
        a -= pad;
        b += pad;
    }
    if (isRegression) {
        const pad = (b - a) * 0.06;
        a -= pad;
        b += pad;
    }
    const inc = nice((b - a) / 6.8);
    let lo = Math.floor(a / inc + 1e-8) * inc,
        hi = Math.ceil(b / inc - 1e-8) * inc;
    if (hi - b < inc * 0.12) hi += inc;
    return [lo, hi];
}
function valLabel(v) {
    const text = isRegression ? +(v * 100).toPrecision(7) + "%" : isNav ? v.toFixed(4) : String(+v.toPrecision(10));
    return text.replace(/^-/, "−");
}
function numericTicks([a, b], f, span, horizontal = false) {
    const spacing = horizontal ? 5.5 / f.xa.density : 3.2 / f.ya.density;
    const step = nice((b - a) / bound(span / (f.fs * spacing), 2, 30));
    const digits = bound(
        Math.max(
            2,
            Math.ceil(-Math.log10(step)) + ((step / 10 ** Math.floor(Math.log10(step))) % 1 > 0.001 ? 1 : 0),
        ),
        0,
        10,
    );
    const first = Math.ceil(a / step - 1e-8),
        ticks = [];
    for (let i = 0; i < 65; i++) {
        const v = (first + i) * step;
        if (v > b + step * 1e-6) break;
        ticks.push([v, isRegression ? valLabel(v) : v.toFixed(digits).replace(/^-/, "−")]);
    }
    if (horizontal) {
        const face = fontFamily(f);
        const width = Math.max(...ticks.map(([, label]) => textWidth(label, f.fs, face)));
        const stride = Math.ceil((width + 10) / (span * step / (b - a)));
        if (stride > 1) return ticks.filter((_, i) => (first + i) % stride === 0);
    }
    return ticks;
}
function xTicks(dates, [a, b], w, f) {
    const start = Math.max(0, Math.ceil(a - 1e-7)),
        end = Math.min(dates.length - 1, Math.floor(b + 1e-7));
    if (start > end) return [];
    const yearly = dates[start].slice(0, 4) === dates[end].slice(0, 4);
    const intraday = dates[start].length > 10 && dayOf(dates[start]) === dayOf(dates[end]);
    const monthly = end - start > 55 && dates[start].slice(0, 7) !== dates[end].slice(0, 7);
    const ids = [];
    for (let i = start; i <= end; i++)
        if (!monthly || i === 0 || dates[i].slice(0, 7) !== dates[i - 1].slice(0, 7)) ids.push(i);
    if (!ids.length) ids.push(start);
    const step = ((yearly ? (monthly ? 3.1 : 4.2) : monthly ? 5 : 6.5) * f.fs) / f.xa.density;
    const stride = Math.max(
        1,
        Math.ceil(((b - a) * step) / w / Math.max(1, (ids.at(-1) - ids[0]) / (ids.length - 1) || 1) - 1e-6),
    );
    // 月末开头的样本中，首日与下一月的首个观测日可能只相隔一个点。
    const face = fontFamily(f);
    let rightEdge = -Infinity;
    const ticks = [];
    for (let j = 0; j < ids.length; j += stride) {
        const i = ids[j],
            s = dates[i];
        const day = dayOf(s);
        let label = yearly ? day.slice(5) : day;
        if (
            intraday ||
            (!monthly &&
                s.length > 10 &&
                (dayOf(dates[i - 1] ?? "") === day || dayOf(dates[i + 1] ?? "") === day))
        ) {
            const time = s.slice(11).split(/[Z+-]/)[0].replace(/:00$/, "");
            label = intraday ? time : label + " " + time;
        }
        if (monthly) label = yearly ? Number(s.slice(5, 7)) + "月" : s.slice(0, 7);
        label = label.replaceAll("-", ".");
        const x = ((i - a) * w) / (b - a);
        const half = textWidth(label, f.fs, face) / 2;
        if (x - half < rightEdge) continue;
        ticks.push([i, label]);
        rightEdge = x + half + 6;
    }
    return ticks;
}
function legendLayout(f, ids, face) {
    const a = f.legend,
        s = a.size;
    const labels = ids.map((k) => {
        const name = f.lines[k].name;
        if (!isRegression) return name;
        const stats = k === 0 ? `n = ${doc.dates.length}`
            : `α = ${+(doc.alpha * 100).toPrecision(4)}% · β = ${+doc.beta.toPrecision(5)}` +
              (doc.rSquared === null ? "" : ` · R² = ${doc.rSquared.toFixed(3)}`);
        const label = name + " · " + stats;
        return textWidth(label, s, face) < f.w - s * 6 ? label : name;
    });
    const widths = labels.map((label) => textWidth(label, s, face) + s * 3.2);
    const positions = [];
    let width = 0,
        x = 10,
        y = 4;
    for (const w of widths) {
        if (x > 10 && (a.vertical || x + w > f.w - 30)) {
            x = 10;
            y += s + 9;
        }
        positions.push([x, y + (s + 9) / 2]);
        width = Math.max(width, x + w + 8);
        x += w + 18;
    }
    return { w: width, h: y + s + 13, positions, labels };
}
// 回归图的 x 是因子原值，时间序列的 x 是观测下标。
function boxFor(f) {
    // ids 始终使用研究结果里的原始下标。隐藏分组只改变可见范围。
    const { dates, series: values } = doc;
    const ids = f.lines.flatMap((line, k) => (line.visible ? [k] : []));
    const n = dates.length;
    const auto = {
        x: isRegression ? numericDomain([doc.xValues]) : n === 1 ? [-0.5, 0.5] : [0, n - 1],
        y: numericDomain(ids.map((k) => values[k])),
    };
    const xr = f.xa.range || auto.x,
        yr = f.ya.range || auto.y;
    const W = f.w,
        H = f.h,
        face = fontFamily(f),
        fs = f.fs;
    const legend = legendLayout(f, ids, face);
    const above = f.legend.show;
    const legendSpace = legend.h + 14;
    const top = Math.max(bound(H * 0.086, 24, 52), above ? Math.min(H * 0.33, legendSpace) : 0);
    const bottom = H - bound(H * 0.155, Math.min(fs * 4.4, H * 0.33), Math.max(96, fs * 4.4));
    const yt = numericTicks(yr, f, bottom - top),
        digits = Math.max(0, ...yt.map((t) => textWidth(t[1], fs, face)));
    const near = bound(digits + fs * 3.5, Math.min(W * 0.11, 100), W * 0.33),
        far = bound(W * 0.043, 26, 60);
    const left = near,
        right = W - far;
    const pw = right - left,
        ph = bottom - top;
    const x = (i) => left + (pw * (i - xr[0])) / (xr[1] - xr[0]),
        y = (v) => bottom - (ph * (v - yr[0])) / (yr[1] - yr[0]);
    const ix = (a) => xr[0] + ((a - left) / pw) * (xr[1] - xr[0]),
        iy = (b) => yr[0] + ((bottom - b) / ph) * (yr[1] - yr[0]);
    const xt = isRegression ? numericTicks(xr, f, pw, true) : xTicks(dates, xr, pw, f),
        ay = top + ph * f.xa.pos,
        ax = left + pw * f.ya.pos;
    const point = (k, i) => [x(isRegression ? doc.xValues[i] : i), y(values[k][i])];
    return {
        dates,
        values,
        ids,
        legend,
        auto,
        xr,
        yr,
        W,
        H,
        face,
        fs,
        xt,
        yt,
        left,
        right,
        top,
        bottom,
        pw,
        ph,
        ax,
        ay,
        x,
        y,
        ix,
        iy,
        point,
        objects: {},
    };
}
// 编辑和导出共用 SVG。静态图省略拖动手柄、鼠标命中区等编辑元素。
function paint(f, g, id, clean = false) {
    const {
        dates,
        values,
        W,
        H,
        face,
        fs,
        xt,
        yt,
        left: L,
        right: R,
        top: T,
        bottom: B,
        pw,
        ph,
        ax,
        ay,
        x,
        y,
        point,
        objects,
    } = g;
    const px = (a, b) => `${r(a)},${r(b)}`;
    const tag = (a, k) => (clean ? "" : ` data-${a}="${k}"`);
    const seg = (a, b, c, d, color, w = 1, dash = "none") =>
        `<path d="M${px(a, b)}L${px(c, d)}" fill="none" stroke="${color}" stroke-width="${w}" stroke-dasharray="${dash}"/>`;
    const tx = (a, b, str, color = "#232726", size = fs, anchor = "middle", attrs = "") =>
        `<text x="${r(a)}" y="${r(b)}" fill="${color}" font-size="${size}" text-anchor="${anchor}"${attrs}>${esc(str)}</text>`;
    const rect = (x0, y0, w, h, extra = "") =>
        `<rect x="${r(x0)}" y="${r(y0)}" width="${r(w)}" height="${r(h)}" ${extra}/>`;
    const outline = (x0, y0, w, h) => (clean ? "" : rect(x0, y0, w, h, 'fill="transparent" class="outline"'));
    let out = `<defs><clipPath id="${id}">${rect(L, T, pw, ph)}</clipPath></defs><g font-family="${esc(face)}">${rect(0, 0, W, H, `fill="${f.bg}"`)}`;
    if (f.grid === "both" || f.grid === "x")
        for (const [i] of xt)
            out += seg(x(i), T, x(i), B, f.xa.color, 0.6).replace("<path", '<path opacity=".16"');
    if (f.grid === "both" || f.grid === "y")
        for (const [v] of yt)
            out += seg(L, y(v), R, y(v), f.ya.color, 0.6).replace("<path", '<path opacity=".16"');
    if (f.base) {
        const v = y(isNav ? 1 : 0);
        if (v >= T && v <= B) out += seg(L, v, R, v, f.ya.color, 0.85, "3 4");
    }
    if (f.border)
        out += rect(L, T, pw, ph, `fill="none" stroke="${f.xa.color}" stroke-width="${f.xa.weight}"`);
    out += `<g clip-path="url(#${id})">`;
    function marker(a, b, s) {
        const m = 2 + s.weight * 0.55;
        if (s.mark === "square") return rect(a - m, b - m, m * 2, m * 2, `fill="${s.color}"`);
        if (s.mark === "triangle")
            return `<path d="M${px(a, b - m * 1.35)}l${px(m * 1.25, m * 2.25)}h${r(-m * 2.5)}Z" fill="${s.color}"/>`;
        return `<circle cx="${r(a)}" cy="${r(b)}" r="${m}" fill="${s.mark === "open" ? f.bg : s.color}" stroke="${s.color}" stroke-width="1.3"/>`;
    }
    const first = Math.ceil(g.xr[0]),
        last = Math.floor(g.xr[1]);
    const single = first === last;
    const start = Math.max(0, single ? first : first - 1);
    const stop = Math.min(dates.length - 1, single ? last : last + 1);
    let hasData = false;
    for (const k of g.ids.slice().reverse()) {
        const s = f.lines[k],
            vals = values[k];
        if (isRegression && k === 0) {
            for (let i = 0; i < vals.length; i++) {
                const [a, b] = point(k, i);
                if (a < L || a > R || b < T || b > B) continue;
                hasData = true;
                out += `<g${tag("hit", k)}${tag("obs", i)} opacity=".78">${marker(a, b, s)}</g>`;
            }
            continue;
        }
        // 滚动窗口、停牌或不同标的观测不齐都会留下空值。线和填充都在空值处断开。
        const segments = [];
        const step = Math.max(1, Math.ceil((stop - start) / Math.max(10, pw / 36)));
        if (isRegression) segments.push("M" + fitEnds.map((i) => px(...point(k, i))).join("L"));
        for (let i = start; !isRegression && i <= stop; ) {
            if (vals[i] === null) {
                i++;
                continue;
            }
            const begin = i,
                points = [];
            while (i <= stop && vals[i] !== null) {
                points.push(px(x(i), y(vals[i])));
                i++;
            }
            const segment = "M" + points.join("L");
            segments.push(segment);
            if (s.fill && points.length > 1)
                out += `<path d="${segment}L${px(x(i - 1), B)}L${px(x(begin), B)}Z" fill="${s.color}" opacity=".085"/>`;
            if (s.mark !== "none" || points.length === 1)
                for (let j = begin; j < i; j += step)
                    out += `<g${tag("hit", k)}>${marker(x(j), y(vals[j]), s)}</g>`;
        }
        const d = segments.join("");
        if (d) hasData = true;
        out += `<path${tag("line", k)} d="${d}" fill="none" stroke="${s.color}" stroke-linejoin="round" stroke-linecap="round" stroke-width="${s.weight}" stroke-dasharray="${dashes[s.dash]}"/>`;
        if (!clean)
            out += `<path data-hit="${k}" d="${d}" stroke="transparent" stroke-width="14" fill="none"/>`;
    }
    if (!hasData) out += tx((L + R) / 2, (T + B) / 2, "所选范围内暂无数据", f.ya.color, fs);
    out += "</g>";
    for (const dir of ["x", "y"]) {
        const horizontal = dir === "x",
            a = f[dir + "a"];
        const coords = horizontal ? [L, ay, R, ay] : [ax, T, ax, B];
        out += seg(...coords, a.color, a.weight);
        if (!clean)
            out += rect(
                horizontal ? L : ax - 8,
                horizontal ? ay - 8 : T,
                horizontal ? pw : 16,
                horizontal ? 16 : ph,
                `data-axis="${dir}" fill="transparent"`,
            );
    }
    const fx = 1,
        fy = -1;
    function tick(dir, a, b, value, color, anchor) {
        const w = textWidth(value, fs, face);
        const lx = anchor === "middle" ? a - w / 2 : anchor === "end" ? a - w : a;
        return `<g${tag("tick", dir)}>${!clean ? rect(lx - 3, b - fs, w + 6, fs + 6, 'fill="transparent"') : ""}${tx(a, b, value, color, fs, anchor)}</g>`;
    }
    for (const [i, label] of xt) {
        const p = x(i),
            a = f.xa;
        if (a.marks) out += seg(p, ay, p, ay + fx * 5, a.color, a.weight);
        const hw = textWidth(label, fs, face) / 2;
        if (a.labels)
            out += tick(
                "x",
                bound(p, hw + 3, W - hw - 3),
                ay + (fx === 1 ? fs + 9 : -11),
                label,
                a.color,
                "middle",
            );
    }
    for (const [v, label] of yt) {
        const p = y(v),
            a = f.ya;
        if (a.marks) out += seg(ax, p, ax + fy * 5, p, a.color, a.weight);
        if (a.labels)
            out += tick("y", ax + fy * 11, p + fs * 0.34, label, a.color, fy === 1 ? "start" : "end");
    }
    function movable(key, value, a, b, sz, col, vertical = false, leader = null) {
        if (!value) return;
        const h = sz * 1.35,
            w = Math.min(textWidth(value, sz, face) + 6, (vertical ? H : W) - 8);
        const x0 = bound(a, (vertical ? h : w) / 2 + 3, W - (vertical ? h : w) / 2 - 3);
        const y0 = bound(b, (vertical ? w : h) / 2 + 3, H - (vertical ? w : h) / 2 - 3);
        objects[key] = { x: x0, y: y0 };
        if (leader) {
            const [cx, cy] = leader;
            out +=
                seg(cx, cy, x0, y0, col, 0.9) + `<circle cx="${r(cx)}" cy="${r(cy)}" r="3" fill="${col}"/>`;
        }
        out += `<g${tag("float", key)} transform="translate(${px(x0, y0)})${vertical ? " rotate(-90)" : ""}">`;
        if (leader) out += rect(-w / 2 - 3, -h / 2, w + 6, h, `fill="${f.bg}" opacity=".93"`);
        const fit =
            textWidth(value, sz, face) > w ? ` textLength="${w}" lengthAdjust="spacingAndGlyphs"` : "";
        out +=
            tx(0, sz * 0.34, value, col, sz, "middle", fit) + outline(-w / 2 - 2, -h / 2, w + 4, h) + "</g>";
    }
    for (const dir of ["x", "y"]) {
        const hor = dir === "x",
            a = f[dir + "a"];
        const xx = hor
            ? (L + R) / 2
            : ax +
              fy *
                  (a.labels
                      ? Math.max(0, ...yt.map((t) => textWidth(t[1], fs, face))) + fs * 1.5 + 9
                      : fs * 1.45);
        const yy = hor ? ay + fx * (a.labels ? fs * 2.65 + 7 : fs * 1.42) : (T + B) / 2;
        movable(
            dir,
            a.name,
            a.tx === null ? xx : W * a.tx,
            a.ty === null ? yy : H * a.ty,
            fs + 1,
            a.color,
            !hor,
        );
    }
    if (f.legend.show) {
        const a = f.legend,
            s = a.size;
        const { w: lw, h: lh, positions } = g.legend;
        const xx = bound(a.u === null ? (L + R - lw) / 2 : W * a.u, 1, W - lw - 1);
        const yy = bound(a.v === null ? (T - lh) / 2 - 1 : H * a.v, 1, H - lh - 1);
        objects.legend = { x: xx, y: yy, w: lw, h: lh };
        out += `<g${tag("legend", "move")} transform="translate(${px(xx, yy)})">${rect(0, 0, lw, lh, `fill="${f.bg}" opacity=".94" ${a.box ? `stroke="${f.xa.color}"` : ""}`)}`;
        g.ids.forEach((k, index) => {
            const l = f.lines[k],
                [xx0, cy] = positions[index];
            if (!isRegression || k !== 0)
                out += seg(xx0, cy, xx0 + s * 2.3, cy, l.color, l.weight, dashes[l.dash]);
            if (l.mark !== "none") out += marker(xx0 + s * 1.15, cy, l);
            out += tx(xx0 + s * 2.95, cy + s * 0.32, g.legend.labels[index], f.xa.color, s, "start");
        });
        out += outline(0, 0, lw, lh) + "</g>";
    }
    f.notes.forEach((n, i) => {
        if (n.day) {
            const j = dates.indexOf(n.day);
            if (j < 0 || !g.ids.includes(n.k)) return;
            const p = point(n.k, j);
            if (p[0] < L || p[0] > R || p[1] < T || p[1] > B) return;
            movable("t" + i, n.text, p[0] + n.x, p[1] + n.y, n.size, n.color, false, p);
        } else movable("t" + i, n.text, W * n.x, H * n.y, n.size, n.color);
    });
    return out + "</g>";
}
