// news28/v7 — entry image copier (Node 22, standard library only).
//
// Copies the entry.png beside this file to <output>/entry.png, where <output> is
// MAKEFUN_OUTPUT_DIR when set and /output otherwise (the grader's mount).
// Exits non-zero when entry.png is missing, unreadable, empty, or the copy fails;
// exits 0 only after the bytes have landed.

import { copyFileSync, existsSync, mkdirSync, statSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const source = join(dirname(fileURLToPath(import.meta.url)), 'entry.png');
const outputDir = resolve(process.env.MAKEFUN_OUTPUT_DIR || '/output');
const destination = join(outputDir, 'entry.png');

function copy(): void {
  if (!existsSync(source)) throw new Error(`entry.png not found at ${source}`);

  const stat = statSync(source);
  if (!stat.isFile()) throw new Error(`${source} is not a regular file`);
  if (stat.size === 0) throw new Error(`${source} is empty`);

  mkdirSync(outputDir, { recursive: true });
  copyFileSync(source, destination);

  console.log(`main.ts: copied ${source} -> ${destination} (${stat.size} bytes)`);
}

try {
  copy();
} catch (error) {
  console.error(`main.ts: ${(error as Error).message}`);
  process.exitCode = 1;
}
