import releases from '../data/releases.json';
import { repository } from '../../site.config.mjs';

export interface Release {
	section: 'server' | 'bridge';
	component: string;
	name: string;
	version: string;
	tag: string;
	date: string;
	protocol: number;
	summary: string;
	assets: { file: string; label: string }[];
}

export const RELEASES: readonly Release[] = releases as Release[];

export const releaseHref = (release: Release) => `${repository}/releases/tag/${release.tag}`;
export const assetHref = (release: Release, file: string) => `${repository}/releases/download/${release.tag}/${file}`;

function releaseLines(release: Release): string[] {
	const lines = [`${release.summary}`, ''];
	lines.push(`${release.name} ${release.version}, released ${release.date}. It speaks wire protocol version ${release.protocol}.`, '');
	for (const asset of release.assets) lines.push(`- [${asset.label}](${assetHref(release, asset.file)})`);
	lines.push(`- [Release notes on GitHub](${releaseHref(release)})`, '');
	return lines;
}

export function downloadsMarkdown(): string {
	const lines = [
		'# Downloads',
		'',
		'These are the first releases, alpha versions: they work, and they will change. You need two things: the server, for your MCP client, and the bridge for your screen reader.',
		'',
		'The server and each bridge have their own version numbers, which do not need to match. What has to match is the **wire protocol version**: a server and a bridge that speak the same one work together.',
		'',
		'## Server',
		'',
	];
	for (const release of RELEASES.filter((candidate) => candidate.section === 'server')) lines.push(...releaseLines(release));
	lines.push(
		'Linux and macOS have no published build yet. The server is built from source there, as the [contributing guide](../../../CONTRIBUTING.md#building-from-source) describes.',
		'',
		'## Bridges',
		'',
		'One bridge for each supported screen reader.',
		'',
	);
	for (const release of RELEASES.filter((candidate) => candidate.section === 'bridge')) {
		lines.push(`### ${release.component}`, '', ...releaseLines(release));
	}
	lines.push('To install them, follow [Get started](/get-started/).', '');
	return lines.join('\n');
}
