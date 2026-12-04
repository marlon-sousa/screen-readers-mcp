import assert from 'node:assert/strict';
import test from 'node:test';
import { stripRepositorySections } from '../src/lib/readme-strip.mjs';

test('stripRepositorySections drops Contributing and More reading, up to the next heading of their level', () => {
	const input = [
		'# Title',
		'## Use',
		'text',
		'## Contributing and translating',
		'gone',
		'### Sub',
		'also gone',
		'## License',
		'kept',
		'## More reading',
		'- a link',
	].join('\n');
	assert.equal(stripRepositorySections(input), ['# Title', '## Use', 'text', '## License', 'kept'].join('\n'));
});

test('stripRepositorySections ignores headings inside fenced code', () => {
	const input = ['## Use', '```sh', '## Contributing', '```', 'after'].join('\n');
	assert.equal(stripRepositorySections(input), input);
});

test('stripRepositorySections keeps a section whose heading only mentions contributing later', () => {
	const input = ['## How contributing works', 'kept'].join('\n');
	assert.equal(stripRepositorySections(input), input);
});

const { resolveLink } = await import('../src/lib/links.ts');
const pages = new Map([
	['README.md', ''],
	['server/README.md', 'server'],
	['site/src/content/guide/remote.md', 'guide/remote'],
]);

test('resolveLink sends a published file to its page and keeps the fragment', () => {
	assert.equal(resolveLink('server/README.md#flags', 'README.md', pages), '/screen-readers-mcp/server/#flags');
	assert.equal(resolveLink('../README.md', 'server/README.md', pages), '/screen-readers-mcp/');
	assert.equal(resolveLink('remote.md', 'site/src/content/guide/keys.md', pages), '/screen-readers-mcp/guide/remote/');
});

test('resolveLink sends any other repository path to GitHub, at main', () => {
	assert.equal(
		resolveLink('../CONTRIBUTING.md#building-from-source', 'server/README.md', pages),
		'https://github.com/marlon-sousa/screen-readers-mcp/blob/main/CONTRIBUTING.md#building-from-source',
	);
	assert.equal(resolveLink('LICENSE', 'README.md', pages), 'https://github.com/marlon-sousa/screen-readers-mcp/blob/main/LICENSE');
});

test('resolveLink puts a site path under the base, and leaves fragments and addresses alone', () => {
	assert.equal(resolveLink('/tools/', 'site/src/content/guide/keys.md', pages), '/screen-readers-mcp/tools/');
	assert.equal(resolveLink('/screen-readers-mcp/tools/', 'README.md', pages), '/screen-readers-mcp/tools/');
	assert.equal(resolveLink('#safety', 'README.md', pages), '#safety');
	assert.equal(resolveLink('https://example.com/', 'README.md', pages), 'https://example.com/');
});

test('resolveLink refuses a link that leaves the repository', () => {
	assert.throws(() => resolveLink('../../outside.md', 'server/README.md', pages), /leaves the repository/);
});
