import type { APIRoute } from 'astro';
import { contentPage } from '../../lib/content.ts';
import { markdownCopy, markdownResponse } from '../../lib/markdown.ts';

export const GET: APIRoute = async () => {
	const page = contentPage('get-started');
	return markdownResponse(await markdownCopy(page.body, page.file));
};
