import releases from '../data/releases.json';
import { repository } from '../../site.config.mjs';

export interface Release {
	component: string;
	name: string;
	version: string;
	tag: string;
	date: string;
	protocol: number;
	summary: string;
	assets: { file: string; label: string }[];
}

export const RELEASES: readonly Release[] = releases;

export const releaseHref = (release: Release) => `${repository}/releases/tag/${release.tag}`;
export const assetHref = (release: Release, file: string) => `${repository}/releases/download/${release.tag}/${file}`;

export function downloadsMarkdown(): string {
	const lines = [
		'# Downloads',
		'',
		'The first releases of both halves are alpha versions: they work, and they will change. You need both: the server for your MCP client, and the add-on for NVDA.',
		'',
		'Each half has its own version number. What has to match is the **wire protocol version**: a server and an add-on that speak the same one work together.',
		'',
	];
	for (const release of RELEASES) {
		lines.push(`## ${release.component}: ${release.name} ${release.version}`, '');
		lines.push(`Released ${release.date}. Speaks wire protocol version ${release.protocol}. ${release.summary}`, '');
		for (const asset of release.assets) {
			lines.push(`- [${asset.file}](${assetHref(release, asset.file)}) (${asset.label})`);
		}
		lines.push(`- [Release notes on GitHub](${releaseHref(release)})`, '');
	}
	lines.push(
		'To install them, follow [Get started](/get-started/). On macOS or Linux, the server is built from source, as the [contributing guide](../../../CONTRIBUTING.md#building-from-source) describes.',
		'',
	);
	return lines.join('\n');
}
