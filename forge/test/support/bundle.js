// Bundle a UI Kit entry file for tests with esbuild, swapping @forge/react and @forge/bridge for the test doubles.
import { build } from 'esbuild';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { mkdtempSync, writeFileSync } from 'node:fs';
import os from 'node:os';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..', '..');

export async function importBundled(entry, extraAlias = {}) {
  const result = await build({
    entryPoints: [path.resolve(root, entry)],
    bundle: true,
    write: false,
    format: 'esm',
    platform: 'node',
    jsx: 'transform',
    loader: { '.js': 'jsx' },
    external: ['react', 'react-test-renderer'],
    alias: {
      '@forge/react': path.join(here, 'forge-react-mock.js'),
      '@forge/bridge': path.join(here, 'forge-bridge-mock.js'),
      ...extraAlias,
    },
    logLevel: 'silent',
  });
  const dir = mkdtempSync(path.join(os.tmpdir(), 'actpath-ui-'));
  // Write inside the package so bare imports (react) resolve from forge/node_modules.
  const file = path.join(root, 'node_modules', '.actpath-test', `${path.basename(dir)}.mjs`);
  const { mkdirSync } = await import('node:fs');
  mkdirSync(path.dirname(file), { recursive: true });
  writeFileSync(file, result.outputFiles[0].text);
  return import(file);
}
