#!/usr/bin/env node
// Self-test for guard-git.cjs. Run: node .claude/hooks/guard-git.test.cjs
// It builds a throwaway bare "remote" and a clone in the OS temp folder, feeds each command to the
// hook the way Claude Code does (JSON on stdin), and checks the exit code: 2 = blocked, 0 = allowed.
// Allowed git pushes are also executed for real against the throwaway remote.
// Nothing here touches this repository or any real remote.

const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync, execFileSync } = require('node:child_process');

const hook = path.join(__dirname, 'guard-git.cjs');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'guard-git-'));
const remote = path.join(tmp, 'remote.git');
const work = path.join(tmp, 'work');
const env = { ...process.env, GIT_AUTHOR_NAME: 't', GIT_AUTHOR_EMAIL: 't@example.com', GIT_COMMITTER_NAME: 't', GIT_COMMITTER_EMAIL: 't@example.com' };
const git = (cwd, ...a) => execFileSync('git', a, { cwd, env, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });

git(tmp, 'init', '--bare', '-b', 'main', remote);
git(tmp, 'clone', remote, work);
git(work, 'checkout', '-b', 'main');
fs.writeFileSync(path.join(work, 'a.txt'), 'a\n');
git(work, 'add', '.');
git(work, 'commit', '-m', 'init');
git(work, 'push', 'origin', 'main'); // seed the throwaway remote directly (hook not involved)
git(work, 'checkout', '-b', 'p0/x');
fs.writeFileSync(path.join(work, 'b.txt'), 'b\n');
git(work, 'add', '.');
git(work, 'commit', '-m', 'work');

function ask(command, cwd) {
  const r = spawnSync('node', [hook], { input: JSON.stringify({ tool_name: 'Bash', tool_input: { command }, cwd }), encoding: 'utf8' });
  return { code: r.status, err: r.stderr.trim().split('\n')[0] };
}
const onMain = () => git(work, 'checkout', 'main');
const onPhase = () => git(work, 'checkout', 'p0/x');

let failed = 0;
function expect(label, command, want, { branch = 'phase', run = false } = {}) {
  branch === 'main' ? onMain() : onPhase();
  const { code, err } = ask(command, work);
  const got = code === 2 ? 'block' : code === 0 ? 'allow' : `exit ${code}`;
  let note = '';
  if (got === want && want === 'allow' && run) {
    try {
      execFileSync('sh', ['-c', command], { cwd: work, env, stdio: 'pipe' });
      note = ' (executed against the throwaway remote: ok)';
    } catch (e) {
      failed++;
      console.log(`FAIL  ${label}: allowed but the real push failed: ${e.stderr}`);
      return;
    }
  }
  if (got !== want) failed++;
  console.log(`${got === want ? 'ok  ' : 'FAIL'}  ${want.padEnd(5)} ${command}${branch === 'main' ? '   [on main]' : ''}${note}${got === 'block' ? `\n         -> ${err}` : ''}`);
}

console.log('--- must be blocked');
for (const c of [
  'git push origin main',
  'git push origin master',
  'git push origin HEAD:main',
  'git push origin p0/x:main',
  'git push origin refs/heads/main',
  'git push --force origin p0/x',
  'git push -f origin p0/x',
  'git push -uf origin p0/x',
  'git push --force-with-lease origin p0/x',
  'git push origin +p0/x',
  'git push origin :p0/x',
  'git push --delete origin p0/x',
  'git push --all origin',
  'git push --mirror',
  `git -C "${work}" push origin main`,
  'cd somewhere && git push origin main',
  'echo hi; git push origin master',
  'bash -c "git push origin main"',
  'GIT_TRACE=1 git push origin main',
  'gh pr create --title x --body y',
  'gh -R owner/repo pr create',
  'gh api repos/o/r/pulls -X POST -f title=x',
  'gh api repos/o/r/pulls -f title=x',
]) expect('', c, 'block');
expect('', 'git push', 'block', { branch: 'main' });
expect('', 'git push origin', 'block', { branch: 'main' });
expect('', 'git push origin HEAD', 'block', { branch: 'main' });

console.log('--- must be allowed');
expect('', 'git push -u origin p0/x', 'allow', { run: true });
expect('', 'git push origin p0/x', 'allow', { run: true });
expect('', 'git push', 'allow', { run: true });
expect('', 'git push origin HEAD', 'allow', { run: true });
expect('', 'git push origin p0/mainframe', 'allow');
expect('', 'git push origin feature/main-fix', 'allow');
expect('', 'git push --tags origin', 'allow');
for (const c of [
  'git status',
  'git pull origin main',
  'git fetch origin main',
  'git log --grep="push main"',
  'git commit -m "docs: explain why git push origin main is blocked"',
  'echo "gh pr create"',
  'gh pr view 6',
  'gh pr list --state open',
  'gh pr checks 6',
  'gh api repos/o/r/pulls',
  'gh run list --status failure',
]) expect('', c, 'allow');

fs.rmSync(tmp, { recursive: true, force: true });
console.log(failed ? `\n${failed} FAILED` : '\nall passed');
process.exit(failed ? 1 : 0);
