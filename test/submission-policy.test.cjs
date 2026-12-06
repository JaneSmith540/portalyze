const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const {
  validateIssue,
  validatePullRequest,
  enforceSubmission,
} = require('../.github/scripts/submission-policy.cjs');

const bugSections = {
  'Portalyze 版本或提交': '0.1.0 / 1234abc',
  '运行环境': 'Python 3.11 / Windows 11',
  '问题描述': '宇宙表包含缺失值时，统计结果与手算结果不一致。',
};

const prSections = {
  背景: 'Related #12；缺失值导致宇宙表统计结果不一致。',
  变更: '统一缺失值处理，并同步输入说明。',
  验证: '使用三行虚构数据与手算结果对照，结果一致。',
};

function sectionsBody(sections, level) {
  return Object.entries(sections)
    .map(([heading, content]) => `${'#'.repeat(level)} ${heading}\n\n${content}`)
    .join('\n\n');
}

function bug(overrides = {}) {
  return {
    title: '[Bug] 缺失值处理结果不一致',
    body: sectionsBody(bugSections, 3),
    ...overrides,
  };
}

function pr(overrides = {}) {
  return {
    title: 'fix(metrics): 修正缺失值处理',
    body: sectionsBody(prSections, 2),
    base: { ref: 'main' },
    head: { ref: 'fix/missing-values' },
    draft: false,
    ...overrides,
  };
}

test('Bug 表单的必填信息齐全时通过，非必填字段可以缺省', () => {
  assert.deepEqual(validateIssue(bug()), []);
  assert.deepEqual(validateIssue(bug({ title: '[bUg] 缺失值处理结果不一致' })), []);
});

test('Bug 的每项必填信息均不能缺失', async (t) => {
  for (const heading of Object.keys(bugSections)) {
    await t.test(heading, () => {
      const sections = { ...bugSections };
      delete sections[heading];
      assert.ok(validateIssue(bug({ body: sectionsBody(sections, 3) })).length > 0);
    });
  }
});

test('Feature 只要求使用场景，不强制 Bug 的版本和环境', () => {
  assert.deepEqual(validateIssue({
    title: '[feature] 添加宇宙表汇总图',
    body: '### 使用场景与问题\n\n目前需要手工汇总宇宙表，希望可以比较每期结果。',
  }), []);
  assert.ok(validateIssue({
    title: '[Feature] 添加宇宙表汇总图',
    body: '### 建议的做法（可选）\n\n新增图表。',
  }).length > 0);
});

test('Issue 必须有受支持的类型和实际标题', () => {
  for (const title of ['', '[Bug]', '[Bug]   ', '[Bug] ...', '[Question] 怎么使用', '发现问题']) {
    assert.ok(validateIssue(bug({ title })).length > 0, title);
  }
});

test('Issue 空正文、注释和 GitHub 未回答占位不能代替必填内容', () => {
  for (const body of ['', '<!-- ### Portalyze 版本或提交\n0.1.0 -->']) {
    assert.ok(validateIssue(bug({ body })).length > 0);
  }
  for (const placeholder of ['', '_No response_', '<!-- 请填写问题 -->', 'TODO']) {
    assert.ok(validateIssue(bug({
      body: sectionsBody({ ...bugSections, 问题描述: placeholder }, 3),
    })).length > 0, placeholder);
  }
});

test('Issue 可选日志里的 No response 不影响已经填好的必填项', () => {
  assert.deepEqual(validateIssue(bug({
    body: `${sectionsBody(bugSections, 3)}\n\n### 报错与日志（可选）\n\n_No response_`,
  })), []);
});

test('Issue 代码块内的伪造章节不能充当实际表单字段', () => {
  const body = `\`\`\`markdown\n${sectionsBody(bugSections, 3)}\n\`\`\``;
  assert.ok(validateIssue(bug({ body })).length > 0);
});

test('规范 PR 支持 scope、破坏性变更标记及所有约定类型', () => {
  for (const type of ['feat', 'fix', 'docs', 'test', 'refactor', 'chore']) {
    for (const title of [`${type}: 调整宇宙表分析说明`, `${type}(universe)!: 调整输入约定`]) {
      assert.deepEqual(validatePullRequest(pr({ title }), 'main'), [], title);
    }
  }
});

test('默认分支从仓库配置获取，fork 的任务分支可以正常提交', () => {
  assert.deepEqual(validatePullRequest(pr({
    base: { ref: 'trunk' },
    head: { ref: 'feature/universe-summary', repo: { full_name: 'contributor/portalyze' } },
  }), 'trunk'), []);
});

test('来源分支支持所有约定前缀，目标或来源错误时拒绝', () => {
  for (const prefix of ['feature', 'fix', 'docs', 'chore', 'test', 'refactor']) {
    assert.deepEqual(validatePullRequest(pr({ head: { ref: `${prefix}/universe-summary` } }), 'main'), []);
  }
  assert.deepEqual(validatePullRequest(pr({ head: { ref: 'docs/宇宙表说明' } }), 'main'), []);
  assert.ok(validatePullRequest(pr({ base: { ref: 'release' } }), 'main').length > 0);
  for (const ref of ['main', 'feature/', 'random/universe-summary']) {
    assert.ok(validatePullRequest(pr({ head: { ref } }), 'main').length > 0, ref);
  }
});

test('PR 标题必须满足约定格式，scope 和说明不能只留空格', () => {
  for (const title of [
    '', '更新一下', 'docs:', 'docs:   ', 'docs: ...', 'docs( ): 更新说明',
    'WIP docs: 更新说明', 'unknown: 更新说明', 'docs:更新说明',
  ]) {
    assert.ok(validatePullRequest(pr({ title }), 'main').length > 0, title);
  }
});

test('PR 的背景、变更、验证均需要真实内容', async (t) => {
  for (const heading of Object.keys(prSections)) {
    await t.test(heading, () => {
      const sections = { ...prSections };
      delete sections[heading];
      assert.ok(validatePullRequest(pr({ body: sectionsBody(sections, 2) }), 'main').length > 0);
      sections[heading] = '';
      assert.ok(validatePullRequest(pr({ body: sectionsBody(sections, 2) }), 'main').length > 0);
    });
  }
});

test('未填写的真实 PR 模板不能通过检查', () => {
  const template = readFileSync(path.join(__dirname, '../.github/PULL_REQUEST_TEMPLATE.md'), 'utf8');
  assert.ok(validatePullRequest(pr({ body: template }), 'main').length > 0);
});

test('注释或 fenced code 中的章节标题不能伪造完整 PR', () => {
  const validBody = sectionsBody(prSections, 2);
  for (const body of [
    `<!--\n${validBody}\n-->`,
    `\`\`\`markdown\n${validBody}\n\`\`\``,
    `~~~markdown\n${validBody}\n~~~`,
    `## 背景\n\n已说明背景。\n\n\`\`\`markdown\n## 变更\n改动说明\n## 验证\n验证结果\n\`\`\``,
  ]) {
    assert.ok(validatePullRequest(pr({ body }), 'main').length > 0, body);
  }
});

test('PR 章节的占位文字、注释或未勾选清单不能代替说明', () => {
  for (const placeholder of ['TODO', '_No response_', '<!-- 请填写验证 -->', '- [ ] 待补充']) {
    assert.ok(validatePullRequest(pr({
      body: sectionsBody({ ...prSections, 验证: placeholder }, 2),
    }), 'main').length > 0, placeholder);
  }
});

test('真实章节内的代码块可以作为验证依据', () => {
  assert.deepEqual(validatePullRequest(pr({
    body: sectionsBody({ ...prSections, 验证: '执行结果：\n\n```text\n3 个用例通过\n```' }, 2),
  }), 'main'), []);
});

test('文档 PR 可以说明未执行代码测试的原因', () => {
  assert.deepEqual(validatePullRequest(pr({
    title: 'docs: 补充宇宙表说明',
    head: { ref: 'docs/universe-guide' },
    body: sectionsBody({
      背景: '补充尚未解释的宇宙表概念。',
      变更: '增加 README 说明及规范链接。',
      验证: '未执行代码测试，本次仅修改文档，已手动检查链接。',
    }, 2),
  }), 'main'), []);
});

test('Draft PR 也检查格式，不会以草稿身份绕过规则', () => {
  assert.deepEqual(validatePullRequest(pr({ draft: true }), 'main'), []);
  assert.ok(validatePullRequest(pr({ draft: true, body: '' }), 'main').length > 0);
});

const marker = '<!-- portalyze-submission-policy -->';

function enforcementHarness(kind, snapshots, comments = []) {
  const calls = [];
  let reads = 0;
  const listComments = async () => { throw new Error('Comments should be paginated'); };
  async function read(args) {
    calls.push({ operation: 'read', args });
    const snapshot = snapshots[Math.min(reads++, snapshots.length - 1)];
    if (snapshot instanceof Error) throw snapshot;
    return { data: structuredClone(snapshot) };
  }
  const rest = {
    pulls: {
      get: read,
      update: async (args) => { calls.push({ operation: 'close-pr', args }); },
    },
    issues: {
      get: read,
      listComments,
      update: async (args) => { calls.push({ operation: 'close-issue', args }); },
      createComment: async (args) => {
        calls.push({ operation: 'create-comment', args });
        return { data: { id: 456, body: args.body } };
      },
      updateComment: async (args) => { calls.push({ operation: 'update-comment', args }); },
    },
  };
  const github = {
    rest,
    paginate: async (endpoint, args) => {
      assert.equal(endpoint, listComments);
      calls.push({ operation: 'paginate-comments', args });
      return structuredClone(comments);
    },
  };
  const context = {
    eventName: kind,
    repo: { owner: 'JaneSmith540', repo: 'portalyze' },
    payload: {
      repository: { default_branch: 'main' },
      [kind === 'issues' ? 'issue' : 'pull_request']: { number: 42 },
    },
  };
  const core = {
    info: (message) => calls.push({ operation: 'info', message }),
    warning: (message) => calls.push({ operation: 'warning', message }),
    setFailed: (message) => calls.push({ operation: 'failed', message }),
  };
  return { github, context, core, calls };
}

function operations(harness, operation) {
  return harness.calls.filter(call => call.operation === operation);
}

test('违规的 open Issue 和 PR 会收到原因评论并被关闭', async (t) => {
  for (const kind of ['issues', 'pull_request_target']) {
    await t.test(kind, async () => {
      const submission = kind === 'issues'
        ? bug({ title: '', state: 'open' })
        : pr({ title: '', state: 'open' });
      const harness = enforcementHarness(kind, [submission]);
      await enforceSubmission(harness);
      const [comment] = operations(harness, 'create-comment');
      assert.ok(comment.args.body.includes(marker));
      assert.match(comment.args.body, /检查未通过/);
      assert.match(comment.args.body, /标题/);
      const closeOperation = kind === 'issues' ? 'close-issue' : 'close-pr';
      assert.equal(operations(harness, closeOperation).length, 1);
      assert.equal(operations(harness, closeOperation)[0].args.state, 'closed');
      assert.equal(operations(harness, 'failed').length, 1);
      assert.equal(operations(harness, 'read').length, 2);
    });
  }
});

test('以 API 当前内容校验，不根据过时事件载荷关闭已修正的提交', async () => {
  const harness = enforcementHarness('pull_request_target', [pr({ state: 'open' })]);
  harness.context.payload.pull_request = { number: 42, title: '', body: '', state: 'open' };
  await enforceSubmission(harness);
  assert.equal(operations(harness, 'read').length, 1);
  assert.equal(operations(harness, 'close-pr').length, 0);
  assert.equal(operations(harness, 'create-comment').length, 0);
  assert.equal(operations(harness, 'failed').length, 0);
});

test('关闭前发现内容已变为合规时，会撤销拒绝提示并保留提交', async () => {
  const harness = enforcementHarness('issues', [
    bug({ title: '', state: 'open' }),
    bug({ state: 'open' }),
  ]);
  await enforceSubmission(harness);
  assert.equal(operations(harness, 'close-issue').length, 0);
  assert.equal(operations(harness, 'failed').length, 0);
  assert.equal(operations(harness, 'create-comment').length, 1);
  const [update] = operations(harness, 'update-comment');
  assert.match(update.args.body, /检查已通过/);
});

test('合规的 closed 提交只更新已有机器人评论，不会自动重新打开', async () => {
  const harness = enforcementHarness('pull_request_target', [pr({ state: 'closed' })], [
    { id: 20, body: `${marker}\n旧的拒绝提示`, user: { login: 'github-actions[bot]', type: 'Bot' } },
  ]);
  await enforceSubmission(harness);
  assert.equal(operations(harness, 'close-pr').length, 0);
  assert.equal(operations(harness, 'close-issue').length, 0);
  assert.equal(operations(harness, 'create-comment').length, 0);
  const [update] = operations(harness, 'update-comment');
  assert.equal(update.args.comment_id, 20);
  assert.match(update.args.body, /不会自动重开/);
});

test('分页查找规范评论，只编辑带 marker 的真正 github-actions 机器人评论', async () => {
  const comments = [
    { id: 1, body: marker, user: { login: 'contributor', type: 'User' } },
    { id: 2, body: marker, user: { login: 'github-actions[bot]', type: 'User' } },
    { id: 3, body: '其他工作流的评论', user: { login: 'github-actions[bot]', type: 'Bot' } },
    ...Array.from({ length: 100 }, (_, index) => ({
      id: index + 100,
      body: '普通讨论',
      user: { login: 'contributor', type: 'User' },
    })),
    { id: 999, body: `${marker}\n旧提示`, user: { login: 'github-actions[bot]', type: 'Bot' } },
  ];
  const harness = enforcementHarness('issues', [bug({ state: 'open' })], comments);
  await enforceSubmission(harness);
  assert.equal(operations(harness, 'paginate-comments')[0].args.per_page, 100);
  assert.equal(operations(harness, 'create-comment').length, 0);
  const updates = operations(harness, 'update-comment');
  assert.equal(updates.length, 1);
  assert.equal(updates[0].args.comment_id, 999);
});

test('评论已是当前内容时重复事件不会再次修改或添加评论', async () => {
  const first = enforcementHarness('issues', [bug({ state: 'closed', title: '' })]);
  await enforceSubmission(first);
  const body = operations(first, 'create-comment')[0].args.body;
  const second = enforcementHarness('issues', [bug({ state: 'closed', title: '' })], [
    { id: 20, body, user: { login: 'github-actions[bot]', type: 'Bot' } },
  ]);
  await enforceSubmission(second);
  assert.equal(operations(second, 'create-comment').length, 0);
  assert.equal(operations(second, 'update-comment').length, 0);
  assert.equal(operations(second, 'close-issue').length, 0);
});

test('读取最新提交失败时终止，不会根据缺失或过时数据关闭提交', async (t) => {
  for (const kind of ['issues', 'pull_request_target']) {
    await t.test(kind, async () => {
      const harness = enforcementHarness(kind, [new Error('API unavailable')]);
      await assert.rejects(enforceSubmission(harness), /API unavailable/);
      assert.equal(operations(harness, 'create-comment').length, 0);
      assert.equal(operations(harness, 'update-comment').length, 0);
      assert.equal(operations(harness, 'close-issue').length, 0);
      assert.equal(operations(harness, 'close-pr').length, 0);
    });
  }
});

test('关闭前二次读取失败时不会关闭提交', async () => {
  const harness = enforcementHarness('pull_request_target', [
    pr({ title: '', state: 'open' }),
    new Error('Second read failed'),
  ]);
  await assert.rejects(enforceSubmission(harness), /Second read failed/);
  assert.equal(operations(harness, 'close-pr').length, 0);
});

test('已经合并的 PR 不再留言或改变状态', async () => {
  const harness = enforcementHarness('pull_request_target', [pr({ title: '', state: 'closed', merged: true })]);
  await enforceSubmission(harness);
  assert.equal(operations(harness, 'create-comment').length, 0);
  assert.equal(operations(harness, 'update-comment').length, 0);
  assert.equal(operations(harness, 'close-pr').length, 0);
});
