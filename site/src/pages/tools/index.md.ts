import type { APIRoute } from 'astro';
import { markdownCopy, markdownResponse } from '../../lib/markdown.ts';
import { loadSurface, toolsMarkdown } from '../../lib/surface.ts';

export const GET: APIRoute = async () =>
	markdownResponse(await markdownCopy(toolsMarkdown(loadSurface()), 'site/src/data/surface.json'));
