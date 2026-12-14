// Read Confluence pages for classification.
import api, { route } from '@forge/api';
import { storageToText, describe } from './text.js';
import { ActPathError } from './actpath.js';

export async function readPage(pageId) {
  const id = String(pageId ?? '').trim();
  if (!/^\d+$/.test(id)) throw new ActPathError(`"${pageId ?? ''}" is not a Confluence page ID.`, 400);
  const response = await api.asUser().requestConfluence(route`/wiki/api/v2/pages/${id}?body-format=storage`, {
    headers: { Accept: 'application/json' },
  });
  if (response.status === 404) throw new ActPathError(`Page ${id} was not found, or you do not have permission to see it.`, 404);
  if (!response.ok) throw new ActPathError(`Confluence returned HTTP ${response.status} for page ${id}.`, response.status);
  const page = await response.json();
  const title = page.title ?? '';
  const body = storageToText(page.body?.storage?.value ?? '');
  return { id, title, body, spaceId: page.spaceId ?? null, text: describe(title, body) };
}
