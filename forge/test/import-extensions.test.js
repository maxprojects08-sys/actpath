// Forge bundles src/ as ES modules, which need fully specified relative imports ('./model.js', not './model').
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const src = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const walk = (dir) => readdirSync(dir).flatMap((name) => {
  const full = path.join(dir, name);
  return statSync(full).isDirectory() ? walk(full) : /\.(m?js|jsx)$/.test(name) ? [full] : [];
});

test('every relative import in src/ names its file extension', () => {
  const bad = [];
  for (const file of walk(src)) {
    const code = readFileSync(file, 'utf8');
    for (const match of code.matchAll(/(?:from|import)\s*\(?\s*['"](\.{1,2}\/[^'"]+)['"]/g)) {
      if (!/\.(m?js|jsx|json)$/.test(match[1])) bad.push(`${path.relative(src, file)}: ${match[1]}`);
    }
  }
  assert.deepEqual(bad, []);
});
