"use strict";

const { parser } = require("@lezer/python");
const catalog = require("./catalog.json");

// 只沿已知的导入、赋值和返回类型查找。未知对象（即使名叫 p）不提供补全。
const members = new Map(Object.entries(catalog));

function lookup(node, source, names) {
    if (!node) return;
    if (node.name === "VariableName") return names.get(source.slice(node.from, node.to));
    if (node.name === "ParenthesizedExpression") {
        return lookup(node.firstChild.nextSibling, source, names);
    }
    if (node.name === "CallExpression") {
        const callee = lookup(node.firstChild, source, names);
        return callee?.callResult;
    }
    if (node.name !== "MemberExpression") return;
    const owner = lookup(node.firstChild, source, names);
    const property = node.getChild("PropertyName");
    if (!property) return;
    const key = source.slice(property.from, property.to);
    const entries = members.get(owner?.module ?? owner);
    if (!entries || !Object.hasOwn(entries, key)) return;
    const info = entries[key];
    // 可调用模块本身和调用后的返回值有不同的成员。
    if (info.callResult) return { module: info.returns, callResult: info.callResult };
    return info.kind === "method" || info.kind === "class"
        ? { callResult: info.returns } : info.returns;
}

function bindImport(node, source, names, uncertain) {
    const keyword = node.getChild("import");
    if (!keyword) return;
    const from = source.slice(node.from, keyword.from).trim().replace(/\s+/g, " ");
    const isPackage = from === "from portalyze" || from === "from portalyze.main";
    for (let part = keyword.nextSibling; part; part = part.nextSibling) {
        if (part.name === "*") names.clear();
        if (part.name !== "VariableName") continue;
        const original = source.slice(part.from, part.to);
        const dotted = part.nextSibling?.name === ".";
        while (part.nextSibling?.name === "." && part.nextSibling.nextSibling) {
            part = part.nextSibling.nextSibling;
        }
        const alias = part.nextSibling?.name === "as" && part.nextSibling.nextSibling;
        if (alias) part = alias;
        const name = alias ? source.slice(part.from, part.to) : original;
        names.delete(name);
        if (uncertain) continue;
        if (!from && original === "portalyze" && !(alias && dotted)) {
            names.set(name, "portalyze");
        } else if (isPackage && original === "Portfolio") {
            names.set(name, { callResult: "Portfolio" });
        }
    }
}

function analyze(source, names, atCursor) {
    const tree = parser.parse(source);
    const dot = atCursor && tree.resolveInner(source.length, -1);
    if (atCursor && (dot.name !== "." || dot.parent?.name !== "MemberExpression")) return;
    const text = node => source.slice(node.from, node.to);
    const typeOf = node => lookup(node, source, names);
    // 已离开的条件分支可能不会执行。遇到重绑定，只撤掉旧类型。
    let uncertain = 0;
    function bind(target, value) {
        if (target.name === "VariableName") {
            if (!value || uncertain) names.delete(text(target));
            else names.set(text(target), value);
        } else if (["ArrayExpression", "TupleExpression", "ParenthesizedExpression"].includes(target.name)) {
            for (let part = target.firstChild; part; part = part.nextSibling) bind(part);
        }
    }
    tree.iterate({
        enter(ref) {
            const node = ref.node;
            const active = atCursor && node.to === source.length;
            switch (node.name) {
                case "Body":
                    if (!active) uncertain++;
                    break;
                case "ImportStatement":
                    bindImport(node, source, names, uncertain);
                    return false;
                case "FunctionDefinition":
                case "ClassDefinition":
                    if (node.getChild("VariableName")) names.delete(text(node.getChild("VariableName")));
                    // 已结束的函数和类中的局部变量不能影响外面。
                    return active;
                case "LambdaExpression":
                    return active;
                case "ParamList":
                    for (const param of node.getChildren("VariableName")) {
                        if (param.prevSibling?.name === "AssignOp") continue;
                        const hint = param.nextSibling;
                        bind(param, hint?.name === "TypeDef" ? typeOf(hint.lastChild)?.callResult : undefined);
                    }
                    return false;
                case "NamedExpression":
                case "AssignStatement": {
                    // 赋值右侧仍能访问原来的变量，例如 p = p.calculate.
                    if (active) break;
                    const op = node.getChildren("AssignOp").at(-1);
                    const value = op ? typeOf(node.lastChild)
                        : typeOf(node.getChild("TypeDef")?.lastChild)?.callResult;
                    const unpack = node.getChild(",");
                    for (let target = node.firstChild; target; target = target.nextSibling) {
                        if (op && target.from >= op.from) break;
                        bind(target, unpack ? undefined : value);
                    }
                    break;
                }
                case "for": {
                    // 推导式的循环变量只在内部生效。迭代对象仍使用外层名称。
                    if (node.parent.name !== "ForStatement" &&
                        !(atCursor && node.parent.to === source.length)) break;
                    const targets = [];
                    let token = node.nextSibling;
                    while (token && token.name !== "in") {
                        targets.push(token);
                        token = token.nextSibling;
                    }
                    if (atCursor && token?.nextSibling?.to === source.length) break;
                    for (const target of targets) bind(target);
                    break;
                }
                case "CapturePattern":
                case "AsPattern":
                    if (node.lastChild) bind(node.lastChild);
                    break;
                case "DeleteStatement":
                case "UpdateStatement":
                    for (let child = node.firstChild; child; child = child.nextSibling) {
                        if (child.name === "UpdateOp") break;
                        bind(child);
                    }
                    break;
                case "TryStatement":
                case "WithStatement":
                    for (const alias of node.getChildren("as")) {
                        if (alias.nextSibling) bind(alias.nextSibling);
                    }
            }
        },
        leave(ref) {
            if (ref.name === "Body" && !(atCursor && ref.to === source.length)) uncertain--;
        },
    });
    if (atCursor) {
        const target = dot.parent.firstChild;
        const path = text(target);
        // 仅展示变量路径。不要把构造调用里的文件名、字符串等内容带进下拉框。
        const receiver = /^[\p{ID_Continue}.]+$/u.test(path) ? path : "";
        const type = typeOf(target);
        return { owner: type?.module ?? type, receiver };
    }
}

// 用目录中的标准变量名查询帮助。即使用户将 p 改名为 fund，也能直接查到同一条目。
function guidance(owner, name, entry) {
    const roots = { portalyze: "pl", Portfolio: "p", FactorGroups: "groups", FactorPerformance: "result", FactorRegression: "fit", Figure: "fig" };
    const path = (roots[owner] || "p." + owner) + "." + name;
    const result = entry.callResult ?? entry.returns;
    const next = members.get(result);
    const tips = [];
    if (next && entry.kind !== "class") {
        const keys = Object.keys(next).filter(key => key !== "list");
        const target = roots[result] || path;
        tips.push("下一步  " + keys.map(key => target + "." + key).join(" · "));
    }
    if (entry.alternate) tips.push("同一方法  " + entry.alternate);
    tips.push('查看用法  pl.list("' + path + '")');
    return tips.join("\n");
}

function suggest(before, previousCells = []) {
    const match = /\.([\p{ID_Continue}]*)$/u.exec(before);
    if (!match) return;
    const prefix = match[1];
    const names = new Map();
    for (const cell of previousCells) analyze(cell, names, false);
    const target = analyze(before.slice(0, match.index + 1), names, true);
    const entries = members.get(target?.owner);
    if (!entries) return;
    const items = [];
    for (const [name, entry] of Object.entries(entries)) {
        if (name.startsWith(prefix.toLowerCase()) || entry.title.includes(prefix)) {
            const label = target.receiver ? target.receiver + "." + name : name;
            const example = target.owner === "portalyze" && target.receiver
                ? entry.example.replace(/\bpl\./g, target.receiver + ".") : entry.example;
            items.push({ name, label, ...entry, example, guidance: guidance(target.owner, name, entry) });
        }
    }
    return { prefix, items };
}

function plotSignature(before, previousCells = []) {
    const cursor = parser.parse(before).resolveInner(before.length, -1);
    if (["Comment", "String", "FormatString", ")"].includes(cursor.name)) return;
    const args = cursor.name === "ArgList" ? cursor : cursor.parent;
    if (args?.name !== "ArgList" || args.parent.name !== "CallExpression") return;
    const name = args.parent.firstChild.getChild("PropertyName");
    if (!name || before.slice(name.from, name.to) !== "plot") return;
    // 复用点号补全的作用域和类型判断，避免为 pandas 等对象的 plot 弹出提示。
    const member = suggest(before.slice(0, name.to), previousCells)?.items
        .find(entry => entry.name === "plot" && entry.returns === "plot");
    if (!member) return;

    const signatures = [
        {
            label: member.label + "(data, *, path=None) -> Figure",
            documentation: "传入特征 Series、时间索引的单列 DataFrame 或 groups.performance() 的结果。传入单因子回归结果 fit 可画散点图和拟合线。path 可指定 HTML 路径。",
            parameters: ["data", "path"],
        },
        {
            label: member.label + "(*, asset, column=None, path=None) -> Figure",
            documentation: 'asset="account" 画日末现金加持仓市值，需初始现金。asset="STOCK_A" 默认画 price，可用 column 换列。path 可指定 HTML 路径。',
            parameters: ["asset", "column", "path"],
        },
    ];
    // 只看当前调用的参数，忽略字符串、下标和嵌套调用中的逗号。
    const assignments = args.getChildren("AssignOp");
    const keys = assignments.map(op => before.slice(op.prevSibling.from, op.prevSibling.to));
    const value = assignments[keys.indexOf("asset")]?.nextSibling;
    const account = value && ['"account"', "'account'"].includes(before.slice(value.from, value.to));
    const activeSignature = keys.some(key => key === "asset" || key === "column") ? 1 : 0;
    const parameters = signatures[activeSignature].parameters;
    const comma = args.getChildren(",").at(-1);
    const activeParameter = assignments.at(-1)?.from >= (comma?.to ?? 0)
        ? parameters.indexOf(keys.at(-1))
        : parameters.findIndex((key, index) =>
            (!comma || index > 0) && !keys.includes(key) && !(account && key === "column")
        );
    return { signatures, activeSignature, activeParameter: Math.max(0, activeParameter) };
}

module.exports = { suggest, plotSignature };
