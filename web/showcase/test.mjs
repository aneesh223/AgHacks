import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('.', import.meta.url));
const html = readFileSync(root + 'index.html', 'utf8');
for (const [, path] of html.matchAll(/(?:src|href)="([^"#]+)"/g)) {
  if (!path.startsWith('/') && !path.includes(':')) assert(existsSync(root + path.split('#')[0]), `Missing local asset: ${path}`);
}
const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
assert.equal(new Set(ids).size, ids.length, 'Duplicate IDs break evidence navigation');
for (const [, id] of html.matchAll(/href="#([^"]+)"/g)) assert(ids.includes(id), `Missing section: ${id}`);
assert.equal((html.match(/<h1\b/g) || []).length, 1);
const source = readFileSync(root + '../../TRUTH.md', 'utf8');
const evidence = readFileSync(root + 'evidence.md', 'utf8');
for (const line of evidence.split('\n').filter(l => l.startsWith('- '))) assert(source.includes(line), 'Evidence excerpt drifted from TRUTH.md');
assert(evidence.includes('Frozen threshold is null') && evidence.includes('Practical targeting utility'));
assert(!/[\u2013\u2014]/.test(html + readFileSync(root + 'styles.css', 'utf8')), 'Authored dash rule');
console.log('Showcase links, anchors, structure, source excerpts, and authored punctuation pass.');
