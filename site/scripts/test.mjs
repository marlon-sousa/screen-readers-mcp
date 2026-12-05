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
	['site/src/content/get-started.md', 'get-started'],
]);

test('resolveLink sends a published file to its page and keeps the fragment', () => {
	assert.equal(resolveLink('server/README.md#flags', 'README.md', pages), '/screen-readers-mcp/server/#flags');
	assert.equal(resolveLink('../README.md', 'server/README.md', pages), '/screen-readers-mcp/');
	assert.equal(resolveLink('get-started.md', 'site/src/content/home.md', pages), '/screen-readers-mcp/get-started/');
});

test('resolveLink sends any other repository path to GitHub, at main', () => {
	assert.equal(
		resolveLink('../CONTRIBUTING.md#building-from-source', 'server/README.md', pages),
		'https://github.com/marlon-sousa/screen-readers-mcp/blob/main/CONTRIBUTING.md#building-from-source',
	);
	assert.equal(resolveLink('LICENSE', 'README.md', pages), 'https://github.com/marlon-sousa/screen-readers-mcp/blob/main/LICENSE');
});

test('resolveLink puts a site path under the base, and leaves fragments and addresses alone', () => {
	assert.equal(resolveLink('/tools/', 'site/src/content/home.md', pages), '/screen-readers-mcp/tools/');
	assert.equal(resolveLink('/screen-readers-mcp/tools/', 'README.md', pages), '/screen-readers-mcp/tools/');
	assert.equal(resolveLink('#safety', 'README.md', pages), '#safety');
	assert.equal(resolveLink('https://example.com/', 'README.md', pages), 'https://example.com/');
});

test('resolveLink refuses a link that leaves the repository', () => {
	assert.throws(() => resolveLink('../../outside.md', 'server/README.md', pages), /leaves the repository/);
});

const { compareVersions } = await import('../src/lib/semver.mjs');

test('compareVersions orders by Semantic Versioning precedence', () => {
	const ordered = ['0.1.0-alpha.1', '0.1.0-alpha.2', '0.1.0-alpha.10', '0.1.0-beta.1', '0.1.0-rc.1', '0.1.0', '0.1.1', '1.0.0'];
	for (let i = 0; i < ordered.length - 1; i += 1) {
		assert.ok(compareVersions(ordered[i], ordered[i + 1]) < 0, `${ordered[i]} < ${ordered[i + 1]}`);
		assert.ok(compareVersions(ordered[i + 1], ordered[i]) > 0, `${ordered[i + 1]} > ${ordered[i]}`);
	}
	assert.equal(compareVersions('1.0.0+build.1', '1.0.0'), 0);
	assert.throws(() => compareVersions('v1.0', '1.0.0'), /not a semantic version/);
});

const { downloadsMarkdown, publicFeed } = await import('../src/lib/releases.ts');
const readers = [{ name: 'NVDA', connections: ['local', 'tls'], features: [] }];
const release = (version, assets) => ({
	version,
	tag: `x-v${version}`,
	date: '2026-12-05',
	protocol: 1,
	prerelease: true,
	notes: `https://example.com/${version}`,
	assets,
});
const asset = (platform, file) => ({ platform, file, url: `https://example.com/${file}`, size: 2_500_000, sha256: 'ab' });
const feed = {
	schema: 1,
	generated: '2026-12-05T00:00:00Z',
	components: {
		server: [release('0.2.0', [asset('windows-amd64', 's.zip'), asset('darwin-arm64', 's.tar.gz')]), release('0.1.0', [])],
		'nvda-bridge': [release('0.3.0', [asset('nvda', 'b.nvda-addon')])],
		'hidden-bridge': [release('9.9.9', [asset('hidden', 'h')])],
	},
};

test('publicFeed keeps the server and the bridges of published readers only', () => {
	assert.deepEqual(Object.keys(publicFeed(feed, readers).components), ['server', 'nvda-bridge']);
	assert.deepEqual(publicFeed({ ...feed, components: {} }, readers).components, { server: [], 'nvda-bridge': [] });
});

test('downloadsMarkdown links the newest release of each, named by platform and reader', () => {
	const page = downloadsMarkdown(feed, readers);
	assert.match(page, /screenreader-mcp 0\.2\.0, a pre-release of 2026-12-05/);
	assert.match(page, /- \[Windows, x64\]\(https:\/\/example\.com\/s\.zip\) \(2\.5 MB\)/);
	assert.match(page, /- \[macOS, Apple silicon\]\(https:\/\/example\.com\/s\.tar\.gz\)/);
	assert.match(page, /### NVDA\n\nNVDA MCP Bridge 0\.3\.0/);
	assert.match(page, /- \[NVDA add-on\]\(https:\/\/example\.com\/b\.nvda-addon\)/);
	assert.doesNotMatch(page, /0\.1\.0|hidden/);
});

test('downloadsMarkdown says when a component has no published version', () => {
	assert.match(downloadsMarkdown({ ...feed, components: {} }, readers), /## Server\n\nOne archive[^\n]*\n\nNo version has been published yet\./);
});
