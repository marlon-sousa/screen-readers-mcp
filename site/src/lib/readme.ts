import { join } from 'node:path';
import { root } from '../../site.config.mjs';
import { stripRepositorySections } from './readme-strip.mjs';
import { readText } from './text.ts';

export function readReadme(repositoryPath: string): string {
	return stripRepositorySections(readText(join(root, repositoryPath)));
}
