// @ts-check

const LEAVE_OUT = [/^contributing\b/i, /^more reading$/i];

/**
 * Removes the sections a README holds only for readers of the repository: any section whose heading
 * starts with "Contributing", and "More reading", which the site's navigation replaces. A section runs to
 * the next heading of the same or a higher level; headings inside fenced code are not headings.
 *
 * @param {string} source
 * @returns {string}
 */
export function stripRepositorySections(source) {
	const lines = source.split('\n');
	/** @type {string[]} */
	const out = [];
	let fence = '';
	let skipping = 0;
	for (const line of lines) {
		const opener = /^\s*(`{3,}|~{3,})/.exec(line)?.[1];
		if (opener) {
			if (fence === '') fence = opener;
			else if (line.trim().startsWith(fence)) fence = '';
		}
		const heading = fence === '' && !opener ? /^(#{1,6})\s+(.+?)\s*#*\s*$/.exec(line) : null;
		if (heading) {
			const level = heading[1].length;
			if (skipping !== 0 && level <= skipping) skipping = 0;
			if (skipping === 0 && LEAVE_OUT.some((pattern) => pattern.test(heading[2]))) skipping = level;
		}
		if (skipping === 0) out.push(line);
	}
	return out.join('\n').replace(/\n{3,}/g, '\n\n');
}
