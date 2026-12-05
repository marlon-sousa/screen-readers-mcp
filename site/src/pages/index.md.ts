import type { APIRoute } from 'astro';
import { homePage } from '../lib/home.ts';
import { markdownCopy, markdownResponse } from '../lib/markdown.ts';

export const GET: APIRoute = async () => {
	const { page, markdown } = homePage();
	return markdownResponse(await markdownCopy(markdown, page.file));
};
