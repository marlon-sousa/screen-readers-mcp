import { join } from 'node:path';
import { root } from '../../site.config.mjs';
import { readText } from './text.ts';

export const CONTENT_DIRECTORY = 'site/src/content';

export interface ContentPage {
	file: string;
	title: string;
	description: string;
	body: string;
}

const FRONT_MATTER = /^---\n([\s\S]*?)\n---\n/;

export function parsePage(file: string, source: string): Omit<ContentPage, 'file'> {
	const front = FRONT_MATTER.exec(source);
	if (!front) throw new Error(`${file}: a page starts with front matter giving its description.`);
	const fields = Object.fromEntries(
		front[1].split('\n').map((line) => {
			const colon = line.indexOf(':');
			if (colon === -1) throw new Error(`${file}: "${line}" in the front matter is not "name: value".`);
			return [line.slice(0, colon).trim(), line.slice(colon + 1).trim()];
		}),
	);
	if (!fields.description) throw new Error(`${file}: the front matter needs a description.`);
	const body = source.slice(front[0].length);
	const heading = /^# (.+)$/m.exec(body);
	if (!heading) throw new Error(`${file}: the page has no level 1 heading.`);
	return { description: fields.description, title: heading[1].replace(/`/g, '').trim(), body };
}

export function contentPage(slug: string): ContentPage {
	const file = `${CONTENT_DIRECTORY}/${slug}.md`;
	return { file, ...parsePage(file, readText(join(root, file))) };
}
