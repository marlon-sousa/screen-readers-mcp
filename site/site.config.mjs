// @ts-check
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';

export const site = 'https://marlon-sousa.com';
export const base = '/screen-readers-mcp';
export const repository = 'https://github.com/marlon-sousa/screen-readers-mcp';
export const root = resolve(process.env.SITE_ROOT ?? resolve(process.cwd(), '..'));
export const sourceRef = process.env.SITE_SOURCE_REF || 'main';

/** Who maintains the project, named in every page's footer, each linked to their own site. */
export const maintainers = [{ name: 'Marlon Sousa', url: 'https://marlon-sousa.com/' }];

/** The maintainer's manifesto, linked from every page's footer. */
export const manifesto = 'https://marlon-sousa.com/blog/manifesto/';

/** The commit this build is made from, and the day it was made, for the footer. */
function provenance() {
	const fromGit = () => {
		try {
			return execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
		} catch {
			return '';
		}
	};
	const commit = process.env.GITHUB_SHA || fromGit();
	return { commit, date: new Date().toISOString().slice(0, 10) };
}

export const built = provenance();

/**
 * The address of a page of the site, such as `/screen-readers-mcp/get-started/`.
 * @param {string} path The page's path inside the site, without slashes at either end; empty for Home.
 */
export function pageHref(path) {
	return path === '' ? `${base}/` : `${base}/${path}/`;
}

/**
 * The address of a page's Markdown copy, such as `/screen-readers-mcp/get-started/index.md`.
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
