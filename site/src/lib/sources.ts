import { readdirSync } from 'node:fs';
import { join } from 'node:path';
import { root } from '../../site.config.mjs';

export const GUIDE_DIRECTORY = 'site/src/content/guide';

const FIXED: Readonly<Record<string, string>> = {
	'README.md': '',
	'server/README.md': 'server',
	'bridges/nvda/README.md': 'nvda',
	'SECURITY.md': 'security',
	[`${GUIDE_DIRECTORY}/get-started.md`]: 'get-started',
};

let published: ReadonlyMap<string, string> | undefined;

export function publishedFiles(): ReadonlyMap<string, string> {
	if (published) return published;
	const map = new Map(Object.entries(FIXED));
	for (const name of readdirSync(join(root, GUIDE_DIRECTORY))) {
		const file = `${GUIDE_DIRECTORY}/${name}`;
		if (name.endsWith('.md') && !map.has(file)) map.set(file, `guide/${name.slice(0, -3)}`);
	}
	published = map;
	return map;
}

export function pageOf(repositoryPath: string): string | undefined {
	return publishedFiles().get(repositoryPath);
}
