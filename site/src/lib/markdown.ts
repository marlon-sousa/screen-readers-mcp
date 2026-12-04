import type { Root } from 'mdast';
import remarkGfm from 'remark-gfm';
import remarkParse from 'remark-parse';
import remarkStringify from 'remark-stringify';
import { unified } from 'unified';
import { visit } from 'unist-util-visit';
import { site } from '../../site.config.mjs';
import { rewriteLinks } from './links.ts';
import { publishedFiles } from './sources.ts';

function remarkAbsoluteLinks(options: { from: string }) {
	return (tree: Root) => {
		rewriteLinks(tree, options.from, publishedFiles());
		visit(tree, (node) => {
			if ((node.type === 'link' || node.type === 'definition') && node.url.startsWith('/')) {
				node.url = `${site}${node.url}`;
			}
		});
	};
}

export async function markdownCopy(source: string, repositoryPath: string): Promise<string> {
	const processor = unified()
		.use(remarkParse)
		.use(remarkGfm)
		.use(remarkAbsoluteLinks, { from: repositoryPath })
		.use(remarkStringify, { bullet: '-', fences: true, rule: '-' });
	return String(await processor.process(source));
}

export function markdownResponse(body: string): Response {
	return new Response(body, { headers: { 'Content-Type': 'text/markdown; charset=utf-8' } });
}
