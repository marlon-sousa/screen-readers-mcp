import type { APIRoute } from 'astro';
import { markdownHref, site } from '../../../site.config.mjs';
import { guideChapters } from '../../lib/guide.ts';
import { markdownResponse } from '../../lib/markdown.ts';

export const GET: APIRoute = () =>
	markdownResponse(
		[
			'# Guide',
			'',
			...guideChapters().map(
				(chapter, index) => `${index + 1}. [${chapter.title}](${site}${markdownHref(chapter.path)}): ${chapter.description}`,
			),
			'',
		].join('\n'),
	);
