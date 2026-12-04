import { readdirSync } from 'node:fs';
import { join } from 'node:path';
import { root } from '../../site.config.mjs';
import { GUIDE_DIRECTORY, pageOf } from './sources.ts';
import { readText } from './text.ts';

export interface GuidePage {
	slug: string;
	path: string;
	file: string;
	order: number;
	title: string;
	description: string;
	body: string;
}

const FRONT_MATTER = /^---\n([\s\S]*?)\n---\n/;

export function parseGuide(file: string, source: string): Omit<GuidePage, 'slug' | 'path' | 'file'> {
	const front = FRONT_MATTER.exec(source);
	if (!front) throw new Error(`${file}: a guide page starts with front matter giving its order and description.`);
	const fields = Object.fromEntries(
		front[1].split('\n').map((line) => {
			const colon = line.indexOf(':');
			if (colon === -1) throw new Error(`${file}: "${line}" in the front matter is not "name: value".`);
			return [line.slice(0, colon).trim(), line.slice(colon + 1).trim()];
		}),
	);
	const order = Number(fields.order);
	if (!Number.isInteger(order)) throw new Error(`${file}: the front matter needs a whole-number order.`);
	if (!fields.description) throw new Error(`${file}: the front matter needs a description.`);
	const body = source.slice(front[0].length);
	const heading = /^# (.+)$/m.exec(body);
	if (!heading) throw new Error(`${file}: the page has no level 1 heading.`);
	return { order, description: fields.description, title: heading[1].replace(/`/g, '').trim(), body };
}

let pages: readonly GuidePage[] | undefined;

export function guidePages(): readonly GuidePage[] {
	if (pages) return pages;
	pages = readdirSync(join(root, GUIDE_DIRECTORY))
		.filter((name) => name.endsWith('.md'))
		.map((name) => {
			const file = `${GUIDE_DIRECTORY}/${name}`;
			const path = pageOf(file);
			if (path === undefined) throw new Error(`${file} is not a published page.`);
			return { slug: name.slice(0, -3), path, file, ...parseGuide(file, readText(join(root, file))) };
		})
		.sort((a, b) => a.order - b.order || a.slug.localeCompare(b.slug));
	return pages;
}

export function guideChapters(): readonly GuidePage[] {
	return guidePages().filter((page) => page.slug !== 'get-started');
}

export function guidePage(slug: string): GuidePage {
	const page = guidePages().find((candidate) => candidate.slug === slug);
	if (!page) throw new Error(`There is no guide page "${slug}".`);
	return page;
}
