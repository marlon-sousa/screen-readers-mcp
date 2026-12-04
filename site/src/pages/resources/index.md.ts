import type { APIRoute } from 'astro';
import { markdownCopy, markdownResponse } from '../../lib/markdown.ts';
import { loadSurface, resourcesMarkdown } from '../../lib/surface.ts';

export const GET: APIRoute = async () =>
	markdownResponse(await markdownCopy(resourcesMarkdown(loadSurface()), 'site/src/data/surface.json'));
