import { join } from 'node:path';
import rehypeShiki, { type RehypeShikiOptions } from '@shikijs/rehype';
import type { Root } from 'mdast';
import rehypeSlug from 'rehype-slug';
import rehypeStringify from 'rehype-stringify';
import remarkGfm from 'remark-gfm';
import remarkParse from 'remark-parse';
import remarkRehype from 'remark-rehype';
import { unified } from 'unified';
import { VFile } from 'vfile';
import { root } from '../../site.config.mjs';
import { rewriteLinks } from './links.ts';
import { rehypeDiagrams, rehypeNamedPreBlocks, rehypeTables } from './rehype.ts';
import { publishedFiles } from './sources.ts';

function remarkSiteLinks() {
	return (tree: Root, file: VFile) => {
		rewriteLinks(tree, String(file.data.repositoryPath), publishedFiles());
	};
}

let processor: ReturnType<typeof create> | undefined;

function create() {
	return unified()
		.use(remarkParse)
		.use(remarkGfm)
		.use(remarkSiteLinks)
		.use(remarkRehype)
		.use(rehypeDiagrams)
		.use(rehypeShiki, {
			themes: { light: 'github-light-default', dark: 'github-dark-default' },
			defaultColor: 'light',
			langs: ['sh', 'json', 'python'] as RehypeShikiOptions['langs'],
			defaultLanguage: 'text',
			fallbackLanguage: 'text',
		})
		.use(rehypeNamedPreBlocks)
		.use(rehypeTables)
		.use(rehypeSlug)
		.use(rehypeStringify);
}

export async function renderMarkdown(source: string, repositoryPath: string): Promise<string> {
	processor ??= create();
	const file = new VFile({ value: source, path: join(root, repositoryPath), data: { repositoryPath } });
	return String(await processor.process(file));
}

export function titleOf(source: string, repositoryPath: string): string {
	const heading = /^# (.+)$/m.exec(source);
	if (!heading) throw new Error(`${repositoryPath}: the page has no level 1 heading.`);
	return heading[1].replace(/`/g, '').trim();
}
