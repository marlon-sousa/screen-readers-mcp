import { CONTENT_DIRECTORY } from './content.ts';

const PUBLISHED: ReadonlyMap<string, string> = new Map([
	[`${CONTENT_DIRECTORY}/home.md`, ''],
	['README.md', ''],
	['server/README.md', 'server'],
	['bridges/nvda/README.md', 'nvda'],
	['SECURITY.md', 'security'],
	[`${CONTENT_DIRECTORY}/get-started.md`, 'get-started'],
]);

export function publishedFiles(): ReadonlyMap<string, string> {
	return PUBLISHED;
}
