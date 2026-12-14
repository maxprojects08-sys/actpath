// Test double for @forge/bridge: tests set globalThis.__invoke to answer resolver calls.
export const invoke = (key, payload) => globalThis.__invoke(key, payload);
