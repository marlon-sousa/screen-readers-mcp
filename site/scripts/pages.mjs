import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { base } from '../site.config.mjs';
import { DIST, fileFor, findPages } from './serve.mjs';

const FORBIDDEN = /voice\s*over/i;
const problems = [];

const guide = readdirSync(new URL('../src/content/guide/', import.meta.url))
	.filter((name) => name.endsWith('.md') && name !== 'get-started.md')
	.map((name) => `guide/${name.slice(0, -3)}`);
const sections = ['', 'get-started', 'guide', 'tools', 'resources', 'server', 'nvda', 'security', 'downloads', ...guide];
const expected = sections.map((path) => (path === '' ? `${base}/` : `${base}/${path}/`));

const built = await findPages();
for (const page of expected) {
	if (!built.includes(page)) problems.push(`${page} was not built.`);
}
for (const path of sections) {
	const copy = join(DIST, path, 'index.md');
	if (!existsSync(copy)) problems.push(`${path === '' ? '' : `${path}/`}index.md was not built.`);
}
for (const file of ['404.html', 'llms.txt']) {
	if (!existsSync(join(DIST, file))) problems.push(`${file} was not built.`);
}

function everyFile(dir) {
	return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
		const full = join(dir, entry.name);
		if (entry.isDirectory()) return entry.name === '_astro' ? [] : everyFile(full);
		return /\.(html|md|txt)$/.test(entry.name) ? [full] : [];
	});
}
for (const file of everyFile(DIST)) {
	const match = FORBIDDEN.exec(readFileSync(file, 'utf8'));
	if (match) problems.push(`${file.slice(DIST.length + 1)} says "${match[0]}"; the site does not mention that reader yet.`);
}

const ids = new Map();
const idsOf = (file) => {
	if (!ids.has(file)) {
		const html = readFileSync(file, 'utf8');
		ids.set(file, new Set([...html.matchAll(/\sid="([^"]+)"/g)].map(([, id]) => id)));
	}
	return ids.get(file);
};

const pages = [
	...built.map((page) => ({ page, file: fileFor(page) })),
	{ page: `${base}/404.html`, file: join(DIST, '404.html') },
];
let links = 0;

for (const { page, file } of pages) {
	const html = readFileSync(file, 'utf8');

	const headings = html.match(/<h1[\s>]/g)?.length ?? 0;
	if (headings !== 1) problems.push(`${page} has ${headings} level 1 headings; it must have one.`);

	const main = /<main[^>]*>([\s\S]*)<\/main>/.exec(html)?.[1] ?? '';
	if (main.replace(/<[^>]+>/g, '').trim().length < 40) {
		problems.push(`${page} has nothing in its main landmark.`);
	}

	for (const [, attribute, url] of html.matchAll(/\s(href|src|srcset)="([^"]*)"/g)) {
		if (url.startsWith('data:') || /^[a-z][a-z0-9+.-]*:/i.test(url) || url.startsWith('//')) continue;
		links += 1;
		const [path, fragment] = url.split('#');
		if (path === '' && fragment !== undefined) {
			if (!idsOf(file).has(fragment)) {
				problems.push(`${page} links to #${fragment}, which is not on the page.`);
			}
			continue;
		}
		if (!path.startsWith('/')) {
			problems.push(`${page} has the relative ${attribute} "${url}"; links in the site are absolute.`);
			continue;
		}
		const target = fileFor(path);
		if (!target || !existsSync(target)) {
			problems.push(`${page} links to ${url}, which was not built.`);
		} else if (fragment && target.endsWith('.html') && !idsOf(target).has(fragment)) {
			problems.push(`${page} links to ${url}, and there is no "${fragment}" on that page.`);
		}
	}
}

if (problems.length > 0) {
	console.error(`\n${problems.length} problem(s) with the built pages:\n`);
	for (const problem of problems) console.error(`  ${problem}`);
	process.exit(1);
}
console.log(
	`\nAll ${expected.length} expected pages were built with their Markdown copies, each has one h1 and a body, all ${links} internal links resolve, and no page mentions a reader the site does not document.`,
);
