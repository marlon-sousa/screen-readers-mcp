import type { APIRoute, GetStaticPaths } from 'astro';
import { type GuidePage, guideChapters } from '../../../lib/guide.ts';
import { markdownCopy, markdownResponse } from '../../../lib/markdown.ts';

export const getStaticPaths: GetStaticPaths = () =>
	guideChapters().map((chapter) => ({ params: { page: chapter.slug }, props: { chapter } }));

export const GET: APIRoute = async ({ props }) => {
	const { chapter } = props as { chapter: GuidePage };
	return markdownResponse(await markdownCopy(chapter.body, chapter.file));
};
