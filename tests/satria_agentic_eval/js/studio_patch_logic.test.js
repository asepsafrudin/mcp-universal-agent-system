// Uji logika murni patch/diff studio.html (tanpa DOM): node studio_patch_logic.test.js
const fs = require('fs'), path = require('path'), assert = require('assert');
const html = fs.readFileSync(path.join(__dirname, '../../../workspace/evaluasi-uu23-2014/design/studio.html'), 'utf8');
const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].pop()[1];
const grab = name => {
  const i = script.indexOf('function ' + name + '(');
  let depth = 0, j = script.indexOf('{', i);
  for (let k = j; k < script.length; k++) {
    if (script[k] === '{') depth++;
    if (script[k] === '}' && --depth === 0) return script.slice(i, k + 1);
  }
};
const { findUniqueSpan, wordDiff } = new Function(
  grab('escRe') + grab('balanceMarkers') + grab('findUniqueSpan') + grab('wordDiff') + 'return {findUniqueSpan, wordDiff};')();

const doc = '# Telaah\n\n**Pasal 10**\nPemerintah daerah berwenang mengatur urusan *konkuren* (UU 23).\n\nPasal 11\nPemerintah daerah wajib melapor.';
// exact unik
let r = findUniqueSpan('berwenang mengatur', doc); assert.strictEqual(r.status, 'ok');
assert.strictEqual(doc.slice(r.start, r.end), 'berwenang mengatur');
// toleran penanda markdown & spasi (sorotan dari teks ter-render)
r = findUniqueSpan('urusan konkuren (UU 23)', doc); assert.strictEqual(r.status, 'ok');
assert.strictEqual(doc.slice(r.start, r.end), 'urusan *konkuren* (UU 23)');
r = findUniqueSpan('Pasal   10 \n Pemerintah', doc); assert.strictEqual(r.status, 'ok');
// sorotan memotong teks miring → span diperluas, tidak ada '*' yatim
const doc2 = 'x *urusan* konkuren y';
r = findUniqueSpan('urusan konkuren', doc2); assert.strictEqual(doc2.slice(r.start, r.end), '*urusan* konkuren');
const doc3 = 'a *urusan konkuren* b';
r = findUniqueSpan('urusan konkuren', doc3); assert.strictEqual(doc3.slice(r.start, r.end), 'urusan konkuren'); // exact, seimbang
r = findUniqueSpan('Pasal 10', doc); assert.strictEqual(doc.slice(r.start, r.end), 'Pasal 10'); // di dalam **bold** tetap
// ambigu & tidak ada
assert.strictEqual(findUniqueSpan('Pemerintah daerah', doc).status, 'ambiguous');
assert.strictEqual(findUniqueSpan('tidak ada di naskah', doc).status, 'not_found');
assert.strictEqual(findUniqueSpan('', doc).status, 'not_found');
// karakter regex khusus tidak merusak pencarian
assert.strictEqual(findUniqueSpan('(UU 23).', doc.replace('(UU 23)', '(UU 23).')).status, 'ok');
// diff kata
const d = wordDiff('wajib melapor setiap bulan', 'wajib melaporkan setiap triwulan');
const text = t => d.filter(x => x[0] === t).map(x => x[1]).join('|');
assert.ok(text('del').includes('melapor') && text('del').includes('bulan'));
assert.ok(text('ins').includes('melaporkan') && text('ins').includes('triwulan'));
assert.ok(text('eq').includes('wajib') && text('eq').includes('setiap'));
// fallback input besar
const big = 'kata '.repeat(800);
assert.strictEqual(wordDiff(big, big + 'x')[0][0], 'del');
console.log('JS_LOGIC_OK');
