// Test double for @forge/api: route is a plain template tag; real calls are injected by each test.
export const route = (strings, ...values) => strings.reduce((out, s, i) => out + s + (i < values.length ? encodeURIComponent(values[i]) : ''), '');
export const fetch = async () => { throw new Error('network disabled in tests'); };
const api = { asUser: () => ({ requestConfluence: fetch, requestJira: fetch }), asApp: () => ({ requestConfluence: fetch, requestJira: fetch }) };
export default api;
