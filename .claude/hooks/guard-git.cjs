#!/usr/bin/env node
// Guard hook for Claude Code (PreToolUse on Bash and PowerShell). No dependencies, Node only.
//
// Blocks, by exiting with code 2 and a message on stderr:
//   1. git push to main or master (named, HEAD:main, refs/heads/main, or a bare push from main,
//      or a bare push whose upstream is main)
//   2. force pushes (--force, -f, --force-with-lease, --force-if-includes, +refspec), pushing with
//      --all or --mirror, and deleting a remote branch (--delete, -d, :branch)
//   3. gh pr create, and a pull request created through `gh api .../pulls`
// Everything else is allowed (exit 0). Rules: .claude/rules/git-workflow.md.
//
// A pull request is made only when the owner asks. The owner then runs it themselves with the `!`
// prefix in the prompt (for example `! gh pr create --base p0/setup --head p0/claude-setup`);
// commands typed that way are not tool calls, so this hook does not see them.
//
// Known limits (a guard against slips, not a security boundary): git aliases, a `cd` into another
// repository before a bare `git push`, and commands built from variables are not resolved.
// Self-test: node .claude/hooks/guard-git.test.cjs

const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const PROTECTED = new Set(['main', 'master']);

// ---- parsing -------------------------------------------------------------------------------

// Split a command line into commands made of tokens, respecting quotes. Unquoted ; & | newline
// ( ) and backtick end a command.
function parse(line) {
  const commands = [];
  let tokens = [];
  let cur = '';
  let has = false;
  let quoted = false;
  let q = null;
  const endToken = () => {
    if (has) tokens.push({ text: cur, quoted });
    cur = '';
    has = false;
    quoted = false;
  };
  const endCommand = () => {
    endToken();
    if (tokens.length) commands.push(tokens);
    tokens = [];
  };
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (q) {
      if (c === q) q = null;
      else if (c === '\\' && q === '"' && i + 1 < line.length) cur += line[++i];
      else cur += c;
    } else if (c === '"' || c === "'") {
      q = c;
      has = true;
      quoted = true;
    } else if (/\s/.test(c) && c !== '\n') endToken();
    else if (';&|\n()`'.includes(c)) endCommand();
    else {
      cur += c;
      has = true;
    }
  }
  endCommand();
  return commands;
}

const base = (t) => path.basename(t).toLowerCase().replace(/\.(exe|cmd|bat)$/, '');

function currentBranch(cwd) {
  try {
    return execFileSync('git', ['rev-parse', '--abbrev-ref', 'HEAD'], { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    return null;
  }
}

function upstreamBranch(cwd) {
  try {
    const up = execFileSync('git', ['rev-parse', '--abbrev-ref', '@{u}'], { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
    return up.includes('/') ? up.slice(up.indexOf('/') + 1) : up;
  } catch {
    return null;
  }
}

const branchOf = (ref) => ref.replace(/^refs\/heads\//, '');

// ---- checks (each returns a reason string when the command must be blocked) ------------------

function checkPush(args, cwd) {
  const refspecs = [];
  let remote = null;
  let sawRepo = false;
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === '--force' || a === '--force-if-includes' || a.startsWith('--force-with-lease')) return 'force push';
    if (/^-[a-zA-Z]+$/.test(a) && a.includes('f')) return 'force push';
    if (a === '--all' || a === '--mirror') return `push with ${a} (it would include main)`;
    if (a === '--delete' || a === '-d' || (/^-[a-zA-Z]+$/.test(a) && a.includes('d'))) return 'deleting a remote branch';
    if (a === '--repo') { sawRepo = true; i++; continue; }
    if (a === '-o' || a === '--push-option' || a === '--receive-pack' || a === '--exec') { i++; continue; }
    if (a.startsWith('-')) continue;
    if (remote === null && !sawRepo) remote = a;
    else refspecs.push(a);
  }
  for (const spec of refspecs) {
    if (spec.startsWith('+')) return 'force push (+refspec)';
    if (spec.startsWith(':')) return 'deleting a remote branch (:branch)';
    const dest = branchOf(spec.includes(':') ? spec.slice(spec.lastIndexOf(':') + 1) : spec);
    if (PROTECTED.has(dest)) return `push to ${dest}`;
    if (dest === 'HEAD' || spec === 'HEAD') {
      const cur = currentBranch(cwd);
      if (cur && PROTECTED.has(cur)) return `push of HEAD while on ${cur}`;
    }
  }
  if (refspecs.length === 0) {
    const cur = currentBranch(cwd);
    if (cur && PROTECTED.has(cur)) return `push from ${cur} with no branch given`;
    const up = upstreamBranch(cwd);
    if (up && PROTECTED.has(up)) return `push whose upstream is ${up}`;
  }
  return null;
}

function checkGit(args, cwd) {
  let i = 0;
  while (i < args.length && args[i].startsWith('-')) {
    // global options; -C and -c take a value
    if (args[i] === '-C' && args[i + 1]) { cwd = path.resolve(cwd, args[i + 1]); i += 2; }
    else if (args[i] === '-c' || args[i] === '--git-dir' || args[i] === '--work-tree') i += 2;
    else i += 1;
  }
  if (args[i] === 'push') return checkPush(args.slice(i + 1), cwd);
  return null;
}

function checkGh(args) {
  let i = 0;
  while (i < args.length && args[i].startsWith('-')) {
    i += /^(-R|--repo|--hostname)$/.test(args[i]) ? 2 : 1;
  }
  if (args[i] === 'pr' && args[i + 1] === 'create') return 'gh pr create';
  if (args[i] === 'api') {
    const rest = args.slice(i + 1);
    const pulls = rest.some((a) => /\/pulls\/?(\?.*)?$/.test(a));
    const writes = rest.some((a, k) => /^(-f|-F|--field|--raw-field|--input)$/.test(a) || (/^(-X|--method)$/i.test(a) && /^post$/i.test(rest[k + 1] || '')));
    if (pulls && writes) return 'creating a pull request through gh api';
  }
  return null;
}

const SHELLS = new Set(['bash', 'sh', 'zsh', 'dash', 'pwsh', 'powershell', 'cmd', 'eval']);
const WRAPPERS = new Set(['env', 'command', 'sudo', 'time', 'nohup', 'exec', 'call', '&']);

function check(line, cwd, depth = 0) {
  if (depth > 3) return null;
  for (const tokens of parse(line)) {
    let i = 0;
    while (i < tokens.length && (/^[A-Za-z_][A-Za-z0-9_]*=/.test(tokens[i].text) || WRAPPERS.has(base(tokens[i].text)))) i++;
    if (i >= tokens.length) continue;
    const prog = base(tokens[i].text);
    const args = tokens.slice(i + 1).map((t) => t.text);
    let reason = null;
    if (prog === 'git') reason = checkGit(args, cwd);
    else if (prog === 'gh') reason = checkGh(args);
    else if (SHELLS.has(prog)) {
      // bash -c "git push origin main", pwsh -Command "..."
      for (let k = 0; k < args.length && !reason; k++) {
        if (/^(-[a-z]*c|-command|\/c)$/i.test(args[k]) && args[k + 1] !== undefined) reason = check(args.slice(k + 1).join(' '), cwd, depth + 1);
        else if (prog === 'eval') reason = check(args.join(' '), cwd, depth + 1);
      }
    }
    if (reason) return reason;
  }
  return null;
}

// ---- main ----------------------------------------------------------------------------------

function main() {
  let payload = {};
  try {
    payload = JSON.parse(fs.readFileSync(0, 'utf8') || '{}');
  } catch {
    process.exit(0); // not our input; never block on a parse problem
  }
  const command = payload.tool_input && payload.tool_input.command;
  if (typeof command !== 'string') process.exit(0);
  const reason = check(command, payload.cwd || process.cwd());
  if (!reason) process.exit(0);
  process.stderr.write(
    `BLOCKED by .claude/hooks/guard-git.cjs: ${reason}.\n` +
      'Rules: push only to the phase branch (chain in PROGRESS.md), never to main, never force-push, ' +
      'and open a pull request only when the owner asks for one.\n' +
      'If the owner asked for a pull request, give them the command to run themselves with the ! prefix.\n',
  );
  process.exit(2);
}

if (require.main === module) main();
module.exports = { check };
