import { posix } from 'node:path';
import type { Root } from 'mdast';
import { visit } from 'unist-util-visit';
import { base, pageHref, sourceHref } from '../../site.config.mjs';

const SCHEME = /^[a-z][a-z0-9+.-]*:/i;

export function resolveLink(url: string, from: string, pages: ReadonlyMap<string, string>): string {
	if (url === '' || url.startsWith('#') || url.startsWith('//') || SCHEME.test(url)) return url;
	if (url.startsWith('/')) return url === base || url.startsWith(`${base}/`) ? url : `${base}${url}`;

	const hash = url.indexOf('#');
	const path = hash === -1 ? url : url.slice(0, hash);
	const fragment = hash === -1 ? '' : url.slice(hash);
	const target = posix.normalize(posix.join(posix.dirname(from), path));
	if (target.startsWith('..')) {
		throw new Error(`${from}: the link "${url}" leaves the repository.`);
	}
	const page = pages.get(target);
	if (page !== undefined) return pageHref(page) + fragment;
	return sourceHref(target === '.' || target === './' ? '' : target) + fragment;
}

export function rewriteLinks(tree: Root, from: string, pages: ReadonlyMap<string, string>): void {
	visit(tree, (node) => {
		if (node.type === 'link' || node.type === 'definition') {
			node.url = resolveLink(node.url, from, pages);
		}
	});
}
