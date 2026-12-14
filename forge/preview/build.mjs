import { build } from 'esbuild';
await build({
  entryPoints: [new URL('./render.jsx', import.meta.url).pathname],
  bundle: true, platform: 'node', format: 'esm', jsx: 'transform',
  outfile: new URL('../node_modules/.actpath-test/preview.mjs', import.meta.url).pathname,
  external: ['react', 'react-dom'],
  alias: { '@forge/react': new URL('./forge-react-html.jsx', import.meta.url).pathname, '@forge/bridge': new URL('../test/support/forge-bridge-mock.js', import.meta.url).pathname },
  logLevel: 'warning',
});
