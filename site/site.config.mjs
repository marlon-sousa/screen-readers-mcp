// @ts-check
import { resolve } from 'node:path';

export const site = 'https://marlon-sousa.com';
export const base = '/screen-readers-mcp';
export const repository = 'https://github.com/marlon-sousa/screen-readers-mcp';
export const root = resolve(process.env.SITE_ROOT ?? resolve(process.cwd(), '..'));
export const sourceRef = process.env.SITE_SOURCE_REF || 'main';

/**
 * The address of a page of the site, such as `/screen-readers-mcp/guide/personas/`.
 * @param {string} path The page's path inside the site, without slashes at either end; empty for Home.
 */
export function pageHref(path) {
	return path === '' ? `${base}/` : `${base}/${path}/`;
}

/**
 * The address of a page's Markdown copy, such as `/screen-readers-mcp/guide/personas/index.md`.
 * @param {string} path
 */
export function markdownHref(path) {
	return path === '' ? `${base}/index.md` : `${base}/${path}/index.md`;
}

/**
 * The address of a file of the repository on GitHub.
 * @param {string} path A path relative to the repository root.
 */
export function sourceHref(path) {
	const kind = path === '' || path.endsWith('/') ? 'tree' : 'blob';
	return `${repository}/${kind}/${sourceRef}/${path}`;
}
