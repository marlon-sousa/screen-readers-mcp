import type { APIRoute } from 'astro';
import { guidePage } from '../../lib/guide.ts';
import { markdownCopy, markdownResponse } from '../../lib/markdown.ts';

export const GET: APIRoute = async () => {
	const page = guidePage('get-started');
	return markdownResponse(await markdownCopy(page.body, page.file));
};
