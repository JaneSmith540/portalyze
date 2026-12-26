"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { suggest, plotSignature } = require("../members");
const catalog = require("../catalog.json");

const start = 'from portalyze import Portfolio\np = Portfolio("demo.csv")\n';
const names = (code, cells) => suggest(code, cells)?.items.map(x => x.name).sort() ?? [];

test("绘图模块和绘图结果分别提示成员，中文搜索指向同一个入口", () => {
    for (const word of ["价格", "账户", "总资产", "特征", "分层", "散点"]) {
        assert.ok(names(start + "p." + word).includes("plot"));
    }
    const [plot] = suggest(start + "p.plot").items;
    assert.match(plot.example, /groups\.performance\(price="adj_close"\)/);
    assert.match(plot.example, /fig = p\.plot\(fit\)/);
    assert.match(plot.guidance, /fig\.show/);
    assert.deepEqual(names(start + "p.plot."), ["list"]);
    const result = ["path", "save", "show"];
    assert.deepEqual(names(start + "p.plot(data)."), result);
    assert.deepEqual(names("chart.", [start, "draw = p.plot", "chart = draw(asset='account')"]), result);
    const [save] = suggest(start + "fig = p.plot(data)\nfig.另存").items;
    assert.match(save.guidance, /fig\.save/);
    assert.deepEqual(names(start + "p.plot(data).save('x')."), []);
});

test("包入口使用导入别名，方法、属性和研究结果都可继续查用法", () => {
    const top = suggest("import portalyze as pt\npt.").items;
    const example = top.find(item => item.name === "Portfolio").example;
    assert.match(example, /pt\.Portfolio\("factors\.csv"\)/);
    assert.match(example, /pt\.Portfolio\(.*timestamp="月份", asset="代码", price="收盘价"/);
    assert.match(top.find(item => item.name === "list").example, /^pt\.list\(/);
    const [shortcut] = suggest(start + "p.夏普").items;
    assert.match(shortcut.guidance, /p\.calculate\.sharpe/);
    assert.match(shortcut.description, /initial_cash/);
    assert.match(shortcut.example, /end_time/);
    assert.doesNotMatch(shortcut.example, /p\.calculate\./);
    assert.deepEqual(names(start + "p.plot.equity"), []);
    assert.deepEqual(names(start + "p.plot.report"), []);
    assert.match(suggest(start + "p.equity").items[0].guidance, /p\.calculate\.equity/);
    const groups = start + "g = p.research.group_by_factor('score', groups=5, frequency='1m')\n";
    assert.match(suggest(groups + "g.performance").items[0].guidance, /result\.daily/);
    const result = groups + "r = g.performance(price='adj_close')\n";
    assert.match(suggest(result + "r.daily").items[0].description, /forward_return/);
    assert.match(suggest(result + "r.periods").items[0].guidance, /result\.periods/);
});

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
    assert.deepEqual(names(start + "p.research."), [
        "factor_regression", "group_by_factor", "list", "rolling_factor_regression",
    ]);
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
    assert.deepEqual(names("import portalyze as pl\npl."), ["Portfolio", "list"]);
});

test("分组和收益对象按返回类型逐级补全，兼容不同 Notebook 单元格", () => {
    const groups = 'g = p.research.group_by_factor("score", groups=5, frequency="1m")';
    assert.deepEqual(names("g.", [start, groups]), ["members", "performance", "schedule"]);
    assert.deepEqual(names("g.performance(price='x').", [start, groups]), ["daily", "periods"]);
    assert.deepEqual(names("g.", [start, groups, "g = 3"]), []);
    assert.deepEqual(names(start + "p.research.group_by_factor."), []);
});

test("因子回归提示两种调用示例，按结果类型补全属性", () => {
    for (const key of ["回归", "单因子回归", "多因子回归", "factor_reg", "散点"]) {
        const [method] = suggest(start + "p.research." + key).items;
        assert.equal(method.name, "factor_regression");
        assert.match(method.example, /factor="MARKET"/);
        assert.match(method.example, /fit\.summary\(\)/);
        assert.match(method.example, /fit\.risk_decomposition\(\)/);
        assert.match(method.example, /p\.plot\(fit\)/);
        assert.match(method.example, /factor=\["MARKET", "SMB", "HML"\]/);
        assert.match(method.guidance, /fit\.beta/);
    }
    const code = start + 'model = p.research.factor_regression("STOCK_A", ["MARKET", "SMB"])\n';
    assert.deepEqual(names(code + "model."), [
        "adj_r_squared", "alpha", "beta", "nobs", "r_squared", "risk_decomposition", "summary",
    ]);
    const [risk] = suggest(code + "model.风险分解").items;
    assert.equal(risk.kind, "method");
    assert.equal(risk.example, "fit.risk_decomposition()");
    assert.equal(risk.returns, "DataFrame");
    const [summary] = suggest(code + "model.显著性").items;
    assert.equal(summary.kind, "method");
    assert.equal(summary.example, "fit.summary()");
    assert.equal(summary.returns, "DataFrame");
    assert.match(summary.description, /双侧/);
    const [beta] = suggest(code + "model.系数").items;
    assert.match(beta.guidance, /pl\.list\("fit\.beta"\)/);
    assert.match(beta.description, /字典/);
});

test("滚动回归中英文提示展示窗口和画图示例，保留全样本入口", () => {
    assert.deepEqual(names(start + "p.research.回归"), ["factor_regression", "rolling_factor_regression"]);
    for (const key of ["滚动回归", "rolling"]) {
        const [method] = suggest(start + "p.research." + key).items;
        assert.equal(method.name, "rolling_factor_regression");
        assert.equal(method.returns, "DataFrame");
        assert.match(method.example, /window="3d", min_periods=3/);
        assert.match(method.example, /p\.plot\(rolling\["beta"\]\)/);
    }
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

test("绘图参数提示支持两种调用方式、变量别名和 Notebook", () => {
    const result = plotSignature("fund.plot(", [start, "fund = p"]);
    assert.match(result.signatures[0].documentation, /单因子.*散点图和拟合线/);
    assert.deepEqual(result.signatures.map(s => s.label), [
        "fund.plot(data, *, path=None) -> Figure",
        "fund.plot(*, asset, column=None, path=None) -> Figure",
    ]);
    for (const [args, form, key] of [
        ["", 0, "data"], ["g.performance(price='x'), ", 0, "path"],
        ["asset=", 1, "asset"], ['asset="a,b",\n  ', 1, "column"],
        ['asset="account", ', 1, "path"], ['asset="STOCK_A", path=', 1, "path"],
    ]) {
        const help = plotSignature(start + "p.plot(" + args);
        assert.equal(help.activeSignature, form);
        assert.equal(help.signatures[form].parameters[help.activeParameter], key);
    }
});

test("绘图参数提示不干扰其他库、已重绑变量、嵌套调用或注释字符串", () => {
    for (const code of [
        "p = df\np.plot(", "df.plot(", "other.p.plot(", "p.plot.report(",
        "p.plot()", "p.plot(fn(", "p.plot(df, # comment,", '# p.plot(', 's = "p.plot(',
    ]) assert.equal(plotSignature(start + code), undefined, code);
});
