#!/usr/bin/env node
/**
 * Ekstrak array `const regulations = [...]` dari dashboard HTML menjadi JSON records.
 * Evaluasi dilakukan di sandbox `vm` tanpa akses ke require/process.
 *
 * Pakai: node extract_seed_from_dashboard.js <dashboard.html> <output.json>
 */
const fs = require('fs');
const vm = require('vm');

const [, , src, out] = process.argv;
if (!src || !out) {
  console.error('Usage: node extract_seed_from_dashboard.js <dashboard.html> <output.json>');
  process.exit(1);
}
const html = fs.readFileSync(src, 'utf8');
const start = html.indexOf('const regulations = [');
const end = html.indexOf('];', start);
if (start < 0 || end < 0) {
  console.error('Array `regulations` tidak ditemukan.');
  process.exit(1);
}
const literal = html.slice(start + 'const regulations = '.length, end + 1);
const records = vm.runInNewContext(`(${literal})`, Object.create(null), { timeout: 1000 });
fs.writeFileSync(out, JSON.stringify(records, null, 2));
console.log(`OK: ${records.length} records -> ${out}`);
