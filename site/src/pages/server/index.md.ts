import type { APIRoute } from 'astro';
import { markdownCopy, markdownResponse } from '../../lib/markdown.ts';
import { readReadme } from '../../lib/readme.ts';

export const GET: APIRoute = async () =>
	markdownResponse(await markdownCopy(readReadme('server/README.md'), 'server/README.md'));
