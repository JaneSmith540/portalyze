// 图框属性、曲线筛选和样式编辑。
const inspector = $("#inspector"),
    props = $("#props");
let dock = null,
    openKey = null,
    remembered = null;
const singleLine = !isNav && seriesNames.length === 1;
const selector = isRegression ? "图层" : singleLine ? "曲线" : isNav ? "分组" : "标的";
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
      <svg width="29" height="14" aria-hidden="true">${isRegression && i === 0
          ? `<circle cx="14" cy="7" r="3.5" fill="${s.color}"/>`
          : `<path d="M1 7H28" fill="none" stroke="${s.color}" stroke-width="${s.weight}" stroke-dasharray="${dashes[s.dash]}"/>`}</svg>
      <span>${esc(seriesNames[i])}</span></label>
      <button data-only="${i}" title="只看 ${esc(seriesNames[i])}">单独</button>
      <button data-series="${i}" title="调整 ${esc(seriesNames[i])} 样式">${icon("sliders")}</button>
    </div>`,
            )
            .join("");
        return [
            isNav ? "分组净值" : "选择" + selector,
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
        const digits = (n) => +(isRegression ? n * 100 : n).toPrecision(9);
        const [lo, hi] = isX ? g.xr : g.yr;
        const start = bound(Math.ceil(g.xr[0]), 0, g.dates.length - 1),
            end = bound(Math.floor(g.xr[1]), 0, g.dates.length - 1);
        const dateInput = (q, i) =>
            `<input type="date" data-key="${q}" value="${dayOf(g.dates[i])}" min="${dayOf(g.dates[0])}" max="${dayOf(g.dates.at(-1))}" style="max-width:161px">`;
        const dateAxis = isX && !isRegression;
        const interval = dateAxis
            ? row("从", dateInput("from", start)) + row("到", dateInput("to", end))
            : row(
                  num("low", "下限", digits(lo), -1e12, 1e12, "any"),
                  num("high", "上限", digits(hi), -1e12, 1e12, "any"),
              );
        return [
            (isX ? "X" : "Y") + (isRegression ? " 轴（%）" : " 轴"),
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
            scatter = isRegression && k === 0,
            s = f.lines[k],
            p = `lines.${k}.`;
        return [
            seriesNames[k],
            group(
                row(txt(p + "name", s.name, 16)),
                swatches(p + "color", s.color),
                range(p + "weight", scatter ? "大小" : "粗细", s.weight, 0.4, 8, 0.1),
                scatter ? "" :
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
                    ),
                isRegression && k === 1 ? "" :
                    row(
                        "标记",
                        select(
                            p + "mark",
                            {
                                ...(scatter ? {} : { none: "无" }),
                                circle: "●  实心",
                                open: "○  空心",
                                square: "■  方块",
                                triangle: "▲  三角",
                            },
                            s.mark,
                        ),
                    ),
                isRegression ? "" : row(chk(p + "fill", "填充", s.fill)),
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
        notify(isRegression ? "至少保留一个图层" : "至少保留一条曲线");
        return;
    }
    if (["number", "range"].includes(el.type)) {
        if (!v || !Number.isFinite(+v)) return;
        v = bound(+v, +el.min, +el.max);
    }
    if (key === "low" || key === "high") {
        const isX = openKey === "axisX";
        const q = (isX ? g.xr : g.yr).slice();
        q[key === "low" ? 0 : 1] = isRegression ? v / 100 : v;
        if (q[1] - q[0] > 1e-10 * Math.max(1, Math.abs(q[0]))) f[isX ? "xa" : "ya"].range = q;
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
Object.assign(actions, {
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
});
function selectProperty(d) {
    if (d.only !== undefined) showSeries((i) => i === Number(d.only));
    if (d.series !== undefined) showPanel("line" + d.series);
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
}
