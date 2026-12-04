import type { APIRoute } from 'astro';
import { markdownCopy, markdownResponse } from '../../lib/markdown.ts';
import { readReadme } from '../../lib/readme.ts';

export const GET: APIRoute = async () =>
	markdownResponse(await markdownCopy(readReadme('bridges/nvda/README.md'), 'bridges/nvda/README.md'));
