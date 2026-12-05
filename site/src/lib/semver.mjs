// @ts-check

/**
 * Semantic Versioning 2.0 precedence: negative when a is older than b, positive when newer, zero when equal.
 * Build metadata is ignored, as the standard says.
 * @param {string} a
 * @param {string} b
 */
export function compareVersions(a, b) {
	const parse = (/** @type {string} */ text) => {
		const match = /^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$/.exec(text);
		if (!match) throw new Error(`"${text}" is not a semantic version.`);
		return { core: [Number(match[1]), Number(match[2]), Number(match[3])], pre: match[4] ? match[4].split('.') : [] };
	};
	const left = parse(a);
	const right = parse(b);
	for (let i = 0; i < 3; i += 1) {
		if (left.core[i] !== right.core[i]) return left.core[i] - right.core[i];
	}
	if (left.pre.length === 0 || right.pre.length === 0) return right.pre.length - left.pre.length;
	for (let i = 0; i < Math.min(left.pre.length, right.pre.length); i += 1) {
		const x = left.pre[i];
		const y = right.pre[i];
		if (x === y) continue;
		const xNumeric = /^\d+$/.test(x);
		const yNumeric = /^\d+$/.test(y);
		if (xNumeric && yNumeric) return Number(x) - Number(y);
		if (xNumeric) return -1;
		if (yNumeric) return 1;
		return x < y ? -1 : 1;
	}
	return left.pre.length - right.pre.length;
}
