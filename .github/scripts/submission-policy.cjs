'use strict';

const COMMENT_MARKER = '<!-- portalyze-submission-policy -->';

function withoutComments(value) {
  return String(value ?? '').replace(/<!--[\s\S]*?(?:-->|$)/g, '');
}

function hasContent(value) {
  const text = withoutComments(value)
    .replace(/^\s*[-*+]\s+\[ \].*$/gm, '')
    .replace(/^ {0,3}(?:`{3,}|~{3,})[^\n]*$/gm, '')
    .replace(/^ {0,3}#{1,6}[ \t]+.*$/gm, '')
    .replace(/[\p{P}\p{S}\s]+/gu, ' ')
    .trim();
  if (!/[\p{L}\p{N}]/u.test(text)) return false;
  return !/^(?:no response|n a|todo|tbd|待补充|待填写|未填写|请填写.*|请在此.*|简短说明)$/iu.test(text);
}

// GitHub forms use ### headings; the PR template uses ## headings.
// Headings inside fenced code or HTML comments never count as form fields.
function sections(value, level) {
  const result = new Map();
  let current = null;
  let fence = null;
  for (const line of withoutComments(value).split(/\r?\n/)) {
    const marker = line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
    if (fence) {
      if (current) current.push(line);
      if (marker && marker[1][0] === fence.character &&
          marker[1].length >= fence.length && !marker[2].trim()) {
        fence = null;
      }
      continue;
    }
    if (marker) {
      fence = { character: marker[1][0], length: marker[1].length };
      if (current) current.push(line);
      continue;
    }
    const heading = line.match(/^ {0,3}(#{1,6})[ \t]+(.+?)\s*#*\s*$/);
    if (heading && heading[1].length <= level) {
      current = null;
      if (heading[1].length === level) {
        const name = heading[2].trim();
        if (!result.has(name)) result.set(name, []);
        current = [];
        result.get(name).push(current);
      }
      continue;
    }
    if (current) current.push(line);
  }
  return result;
}

function requireSections(body, level, names, errors) {
  const parsed = sections(body, level);
  for (const name of names) {
    const entries = parsed.get(name) ?? [];
    if (!entries.some(lines => hasContent(lines.join('\n')))) {
      errors.push(`请在 ${'#'.repeat(level)} ${name} 下填写实际内容，注释、空白和未填写的占位内容不算说明。`);
    }
  }
}

function validateIssue(issue) {
  const errors = [];
  const match = String(issue.title ?? '').trim().match(/^\[(Bug|Feature)\]\s*(.*)$/iu);
  if (!match || !hasContent(match[2])) {
    errors.push('Issue 标题须使用 [Bug] 简短说明 或 [Feature] 简短说明。');
  }
  if (match?.[1].toLowerCase() === 'bug') {
    requireSections(issue.body, 3, ['Portalyze 版本或提交', '运行环境', '问题描述'], errors);
  } else if (match?.[1].toLowerCase() === 'feature') {
    requireSections(issue.body, 3, ['使用场景与问题'], errors);
  }
  return errors;
}

function validatePullRequest(pr, defaultBranch) {
  const errors = [];
  if (!defaultBranch || pr.base?.ref !== defaultBranch) {
    errors.push(`PR 的目标分支必须是仓库默认分支 ${defaultBranch || '（无法确定）'}。`);
  }
  if (!/^(?:feature|fix|docs|chore|test|refactor)\/[^\s/][^\s]*$/u.test(pr.head?.ref ?? '')) {
    errors.push('PR 来源分支须使用 feature/、fix/、docs/、chore/、test/ 或 refactor/ 前缀，并填写具体名称；请使用合规任务分支新建 PR。');
  }
  const title = String(pr.title ?? '').trim();
  const match = title.match(/^(?:feat|fix|docs|test|refactor|chore)(?:\(([^()\r\n]+)\))?!?:[ \t]+(.+)$/u);
  if (!match || (match[1] !== undefined && !match[1].trim()) || !hasContent(match[2])) {
    errors.push('PR 标题须使用 <type>(<scope>): <简短说明>，type 为 feat、fix、docs、test、refactor 或 chore；scope 可省略，也可在冒号前使用 !。');
  }
  requireSections(pr.body, 2, ['背景', '变更', '验证'], errors);
  return errors;
}

function fingerprint(submission) {
  return JSON.stringify([
    submission.title, submission.body, submission.base?.ref, submission.head?.ref,
  ]);
}

async function enforceSubmission({ github, context, core }) {
  const isPullRequest = context.eventName === 'pull_request_target';
  if (!isPullRequest && context.eventName !== 'issues') {
    throw new Error('Unsupported submission policy event');
  }
  const number = isPullRequest ? context.payload.pull_request.number : context.payload.issue.number;
  const repository = { owner: context.repo.owner, repo: context.repo.repo };
  const defaultBranch = context.payload.repository.default_branch;
  if (!defaultBranch) throw new Error('Cannot determine repository default branch');
  const validate = submission => isPullRequest
    ? validatePullRequest(submission, defaultBranch)
    : validateIssue(submission);
  const read = async () => (isPullRequest
    ? await github.rest.pulls.get({ ...repository, pull_number: number })
    : await github.rest.issues.get({ ...repository, issue_number: number })).data;

  const comments = await github.paginate(github.rest.issues.listComments, {
    ...repository, issue_number: number, per_page: 100,
  });
  let comment = comments.find(item => item.user?.login === 'github-actions[bot]' &&
    item.user?.type === 'Bot' && item.body?.includes(COMMENT_MARKER));
  const guidance = `${context.serverUrl || 'https://github.com'}/${repository.owner}/${repository.repo}/blob/${encodeURIComponent(defaultBranch)}/docs/pull_request_guidelines.md`;

  async function updateComment(errors, submission) {
    // Valid new submissions do not need a bot comment.
    if (!errors.length && !comment) return;
    const body = errors.length
      ? [COMMENT_MARKER, '### 提交规范检查未通过', '',
        ...errors.map(error => `- ${error}`), '',
        submission.state === 'open'
          ? '本次提交将被自动关闭。请按上述提示修改标题和正文，再自行重新打开以触发复查；来源分支不合规时，请使用合规分支新建 PR。'
          : '请按上述提示修改标题和正文，再自行重新打开以触发复查；来源分支不合规时，请使用合规分支新建 PR。',
        '', `[查看提交规范](${guidance})`].join('\n')
      : [COMMENT_MARKER, '### 提交规范检查已通过', '',
        submission.state === 'closed'
          ? '格式问题已修正。如需继续处理，请自行重新打开；机器人不会自动重开已关闭的提交。'
          : '格式问题已修正，可以继续评审。',
        '此检查仅核对格式与必填内容，代码质量和分析口径仍需人工评审。',
        '', `[查看提交规范](${guidance})`].join('\n');
    if (comment) {
      if (comment.body !== body) {
        await github.rest.issues.updateComment({ ...repository, comment_id: comment.id, body });
        comment.body = body;
      }
    } else {
      comment = (await github.rest.issues.createComment({ ...repository, issue_number: number, body })).data;
    }
  }

  // Read live data instead of trusting an older queued event. Recheck before closing.
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const submission = await read();
    if (submission.merged || submission.merged_at || (!isPullRequest && submission.pull_request)) return;
    const errors = validate(submission);
    await updateComment(errors, submission);
    if (!errors.length) {
      core.info('提交规范检查通过。');
      return;
    }
    if (submission.state === 'open') {
      const latest = await read();
      if (latest.merged || latest.merged_at) return;
      if (fingerprint(latest) !== fingerprint(submission)) continue;
      if (latest.state === 'open') {
        if (isPullRequest) {
          await github.rest.pulls.update({ ...repository, pull_number: number, state: 'closed' });
        } else {
          await github.rest.issues.update({
            ...repository, issue_number: number, state: 'closed', state_reason: 'not_planned',
          });
        }
      }
    }
    core.setFailed(errors.join('\n'));
    return;
  }
  core.warning('提交内容正在变化，本次未自动关闭；后续编辑事件会重新检查。');
}

module.exports = { validateIssue, validatePullRequest, enforceSubmission };
