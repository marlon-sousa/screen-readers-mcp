// @ts-check
import { resolve } from 'node:path';
import { defineConfig } from 'astro/config';
import { base, root, site } from './site.config.mjs';

const watched = [
	resolve(root, 'site', 'src', 'content'),
	resolve(root, 'site', 'src', 'data'),
	resolve(root, 'README.md'),
	resolve(root, 'server', 'README.md'),
	resolve(root, 'bridges', 'nvda', 'README.md'),
	resolve(root, 'SECURITY.md'),
];

/** @returns {import('vite').Plugin} */
function reloadOnSourceChange() {
	return {
		name: 'reload-on-source-change',
		configureServer(server) {
			server.watcher.add(watched);
			const reload = (/** @type {string} */ file) => {
				if (watched.some((path) => resolve(file).startsWith(path))) server.ws.send({ type: 'full-reload' });
			};
			server.watcher.on('change', reload);
			server.watcher.on('add', reload);
			server.watcher.on('unlink', reload);
		},
	};
}

export default defineConfig({
	site,
	base,
	trailingSlash: 'always',
	build: { format: 'directory' },
	vite: { build: { chunkSizeWarningLimit: 1000 }, plugins: [reloadOnSourceChange()] },
});
