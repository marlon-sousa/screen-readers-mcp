import type { APIRoute } from 'astro';
import { markdownCopy, markdownResponse } from '../../lib/markdown.ts';
import { downloadsMarkdown } from '../../lib/releases.ts';

export const GET: APIRoute = async () =>
	markdownResponse(await markdownCopy(downloadsMarkdown(), 'site/src/data/releases.json'));
