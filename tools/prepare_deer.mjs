// Prepares assets/deer.glb from Quaternius's Deer (Ultimate Animated Animals, CC0: public domain): keeps only the
// animations the easter egg uses (Gallop, Gallop_Jump, Idle) and drops what nothing uses any more.
// Run from the tools folder:  npm install  then  node prepare_deer.mjs path/to/Deer.gltf
import { NodeIO } from '@gltf-transform/core';
import { prune, dedup, resample } from '@gltf-transform/functions';

const src = process.argv[2];
if (!src) { console.error('usage: node prepare_deer.mjs path/to/Deer.gltf'); process.exit(1); }
const KEEP = new Set(['Gallop', 'Gallop_Jump', 'Idle']);
const io = new NodeIO(), doc = await io.read(src);
for (const a of doc.getRoot().listAnimations()) if (!KEEP.has(a.getName())) {
  for (const s of a.listSamplers()) s.dispose();
  for (const c of a.listChannels()) c.dispose();
  a.dispose();
}
await doc.transform(resample(), prune(), dedup());      // resample: drop keyframes the curve passes through anyway
for (const a of doc.getRoot().listAccessors()) if (!a.listParents().some(p => p.propertyType !== 'Root')) a.dispose();   // keyframes nothing uses any more
await io.write(new URL('../assets/deer.glb', import.meta.url).pathname, doc);
const r = doc.getRoot();
console.log('animations:', r.listAnimations().map(a => a.getName()).join(', '), '· materials:', r.listMaterials().map(m => m.getName()).join(', '));
