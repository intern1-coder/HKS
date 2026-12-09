// Fails when src/api/schema.d.ts is out of date with docs/openapi.json.
// Regenerate with: npm run generate:api -w shared
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const spec = resolve(here, '../../../docs/openapi.json');
const committed = resolve(here, '../src/api/schema.d.ts');
const require = createRequire(import.meta.url);
const cli = join(dirname(require.resolve('openapi-typescript/package.json')), 'bin', 'cli.js');

const dir = mkdtempSync(join(tmpdir(), 'api-check-'));
try {
  const fresh = join(dir, 'schema.d.ts');
  execFileSync(process.execPath, [cli, spec, '--default-non-nullable', 'false', '-o', fresh], { stdio: 'pipe' });
  const norm = (p) => readFileSync(p, 'utf8').replace(/\r\n/g, '\n');
  if (norm(fresh) !== norm(committed)) {
    console.error('frontend/shared/src/api/schema.d.ts is out of date: run `npm run generate:api -w shared`');
    process.exit(1);
  }
  console.log('frontend/shared/src/api/schema.d.ts is up to date');
} finally {
  rmSync(dir, { recursive: true, force: true });
}
