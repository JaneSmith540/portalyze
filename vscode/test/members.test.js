"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { suggest } = require("../members");
const catalog = require("../catalog.json");

const start = 'from portalyze import Portfolio\np = Portfolio("demo.csv")\n';
const names = (code, cells) => suggest(code, cells)?.items.map(x => x.name).sort() ?? [];

test("输入 p. 就按目录分组，完整路径和实际插入的名称分开", () => {
    const { items } = suggest(start + "p.");
    assert.deepEqual(items.slice(0, 4).map(item => item.label), [
        "p.view", "p.calculate", "p.research", "p.plot",
    ]);
    const groups = items.map(item => item.group).filter((group, i) =>
        i === 0 || group !== items[i - 1].group
    );
    assert.deepEqual(groups, ["功能模块", "数据预览", "账户计算", "账户与数据", "帮助"]);
    for (const item of items) assert.equal(item.label, "p." + item.name);
    assert.equal(items.find(x => x.name === "sharpe").group, "账户计算");
    assert.equal(items.find(x => x.name === "equity").group, "账户计算");
    assert.equal(items.filter(x => x.name === "equity").length, 1);
});

test("变量别名、分层和中文筛选都保留输入路径，只补一个名称", () => {
    for (const [code, path, member] of [
        ["p.夏普", "p.", "sharpe"],
        ["p.research.", "p.research.", "group_by_factor"],
        ["p.calculate.回撤", "p.calculate.", "max_drawdown"],
        ["fund = p\nfund.re", "fund.", "research"],
    ]) {
        const item = suggest(start + code).items.find(x => x.name === member);
        assert.equal(item.label, path + member);
        assert.equal(item.name, member);
    }
    const direct = suggest(start + "Portfolio('secret.csv').");
    assert.ok(direct.items.every(item => !item.label.includes("secret.csv")));
});

test("每一级只提供该对象的公开名称，方法名不含括号或调用参数", () => {
    for (const [object, type] of [
        ["p", "Portfolio"], ["p.view", "view"], ["p.calculate", "calculate"],
        ["p.research", "research"], ["p.plot", "plot"],
    ]) {
        const expected = Object.keys(catalog[type]);
        const entries = names(start + object + ".");
        assert.deepEqual(entries, expected.sort());
        for (const entry of entries) assert.match(entry, /^[a-z][a-z_]*$/);
    }
    assert.deepEqual(names(start + "p.research."), ["group_by_factor", "list"]);
    assert.deepEqual(names(start + "p.group"), []);
    assert.deepEqual(names(start + "p.sharpe."), []);
    assert.deepEqual(names(start + "p.sharpe()."), []);
});

test("用中文用途或英文前缀找功能，说明和示例独立于名称", () => {
    for (const key of ["p.夏普", "p.sha", "p.calculate.夏普", "print(p.calculate.sh"]) {
        const { items } = suggest(start + key);
        assert.equal(items.length, 1);
        assert.equal(items[0].name, "sharpe");
        assert.equal(items[0].title, "夏普比率");
        assert.equal(items[0].returns, "float | None");
        assert.match(items[0].example, /sharpe\(\)/);
    }
    assert.deepEqual(names(start + "p.回撤"), ["max_drawdown"]);
    assert.deepEqual(names(start + "p.research.分组"), ["group_by_factor"]);
    assert.deepEqual(names(start + "p.未知"), []);
});

test("识别真实导入、别名、多行构造、函数参数和对象赋值", () => {
    for (const code of [
        "import portalyze as pl\nfund = pl.Portfolio(\n  'x',\n)",
        "import portalyze\nfund = portalyze.Portfolio('x')",
        "from   portalyze import Portfolio as P\nfund = P('x')",
        "from portalyze import (Portfolio,)\nfund = Portfolio('x')",
        start + "fund = p",
        start + "fund: Portfolio",
        start + "def report(fund: Portfolio):\n    return",
    ]) {
        assert.deepEqual(names(code + (code.endsWith("return") ? " " : "\n") + "fund.夏普"), ["sharpe"]);
    }
    assert.deepEqual(names("import portalyze as pl\npl."), ["Portfolio"]);
});

test("分组和收益对象按返回类型逐级补全，兼容不同 Notebook 单元格", () => {
    const groups = 'g = p.research.group_by_factor("score", groups=5, frequency="1m")';
    assert.deepEqual(names("g.", [start, groups]), ["members", "performance", "schedule"]);
    assert.deepEqual(names("g.performance(price='x').", [start, groups]), ["daily", "periods"]);
    assert.deepEqual(names("g.", [start, groups, "g = 3"]), []);
    assert.deepEqual(names(start + "p.research.group_by_factor."), []);
});

test("从分组收益和绘图入口都能看到分组净值图的完整示例", () => {
    const chart = suggest(start + "p.plot.").items[0];
    assert.equal(chart.label, "p.plot.group_nav");
    assert.equal(chart.returns, "Path");
    assert.doesNotMatch(chart.title, /DEMO/);
    const [groups, result, plot] = chart.example.split("\n");
    assert.match(groups, /^groups = p\.research\.group_by_factor\(/);
    assert.equal(result, 'result = groups.performance(price="adj_close")');
    assert.equal(plot, "p.plot.group_nav(result)");
    const performance = suggest("groups.收益", [start, groups]).items[0];
    assert.equal(performance.name, "performance");
    assert.match(performance.description, /复权价/);
    assert.equal(performance.example, chart.example);
    assert.deepEqual(names("result.", [start, groups, result]), ["daily", "periods"]);
    assert.deepEqual(names(start + "p.plot.分层"), ["group_nav"]);
    assert.deepEqual(names(start + "p.plot.分组"), ["group_nav"]);
    assert.deepEqual(names(start + "p.plot.目录"), ["list"]);
});

test("标的价格与账户总资产共用 trend，示例只切换 asset", () => {
    for (const term of ["标的", "价格", "走势", "账户", "总资产"]) {
        assert.deepEqual(names(start + "p.plot." + term), ["trend"]);
    }
    const [chart] = suggest(start + "p.plot.trend").items;
    assert.equal(chart.returns, "Path");
    assert.deepEqual(chart.example.split("\n"), [
        'p.plot.trend(asset="STOCK_A")',
        'p.plot.trend(asset="account")',
    ]);
    assert.match(chart.description, /initial_cash/);
});

test("同名的 feature 在账户计算和绘图中分别返回 Series 和 HTML 路径", () => {
    const calculate = suggest(start + "p.特征").items[0];
    const plot = suggest(start + "p.plot.特征").items[0];
    assert.equal(calculate.label, "p.feature");
    assert.equal(calculate.returns, "Series");
    assert.equal(plot.label, "p.plot.feature");
    assert.equal(plot.returns, "Path");
    assert.doesNotMatch(plot.title, /DEMO/);
    assert.match(plot.example, /^result = p\.feature\("STOCK_A", .*\np\.plot\.feature\(result\)$/);
});

test("不根据变量名、字符串、注释或其他同名包猜测", () => {
    for (const code of [
        "p.", "from others import Portfolio\np=Portfolio('data')\np.",
        "import other as pl\np=pl.Portfolio('data')\np.",
        "# from portalyze import Portfolio\np=Portfolio('data')\np.",
        start + "# p.", start + 'print("p.', start + "s = '''line one\np.",
        start + "other.p.", start + "p.plot.不存在", start + "p.sharpe(",
        start + "def f():\n    a = p\na.",
    ]) assert.deepEqual(names(code), [], code);
});

test("变量被覆盖或类型不明时停止推荐", () => {
    for (const code of [
        "p = None\np.", "del p\np.", "import other as p\np.", "p, other = (1, 2)\np.",
        "(p, other) = [1, 2]\np.", "x = [(p := 3)]\np.", "def f(p):\n    p.",
        "for p in things:\n    p.", "with file as p:\n    p.",
        "try:\n    read()\nexcept Exception as p:\n    p.",
        "if ok:\n    p = 42\np.", "if ok:\n    x = p\nx.",
    ]) assert.deepEqual(names(start + code), [], code);
});

test("循环和模式匹配中的同名变量不冒充 Portfolio", () => {
    for (const code of [
        "[p for p in prices if p.", "any(p for _, p in prices if p.",
        "match item:\n    case p:\n        p.", "match item:\n    case str() as p:\n        p.",
    ]) assert.deepEqual(names(start + code), [], code);
    for (const code of ["[p for p in prices]\np.", "[x for x in p.", "for p in p."]) {
        assert.deepEqual(names(start + code + "sha"), ["sharpe"], code);
    }
});
