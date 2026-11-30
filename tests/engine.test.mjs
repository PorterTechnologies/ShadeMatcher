// ShadeMatcher engine tests · Copyright (C) 2026 Porter Tech LLC · SPDX-License-Identifier: AGPL-3.0-or-later
// node --test tests/   (Node 18+, no dependencies)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const root = new URL('../', import.meta.url);
const read = p => readFileSync(new URL(p, root), 'utf8');
const DB = JSON.parse(read('data/shades.json'));
const ctx = { DB };
vm.createContext(ctx);
vm.runInContext(read('src/js/01_color.js') + read('src/js/03_match.js') +
  ';this.api={deltaE2000,closeness,describeDiff,hueAngle,findLine,findShade,matchesIn,bestAcross};', ctx);
const E = ctx.api;

// Reference pairs from Sharma, Wu & Dalal (2005), "The CIEDE2000 Color-Difference Formula".
const SHARMA = [
  [[50, 2.6772, -79.7751], [50, 0, -82.7485], 2.0425],
  [[50, 3.1571, -77.2803], [50, 0, -82.7485], 2.8615],
  [[50, 2.8361, -74.0200], [50, 0, -82.7485], 3.4412],
  [[50, 0, 0], [50, -1, 2], 2.3669],
  [[50, 2.5, 0], [73, 25, -18], 27.1492],
  [[50, 2.5, 0], [61, -5, 29], 22.8977],
  [[50, 2.5, 0], [56, -27, -3], 31.9030],
  [[50, 2.5, 0], [58, 24, 15], 19.4535],
  [[60.2574, -34.0099, 36.2677], [60.4626, -34.1751, 39.4387], 1.2644],
];

test('deltaE2000 matches the Sharma reference pairs', () => {
  for (const [a, b, want] of SHARMA) {
    assert.ok(Math.abs(E.deltaE2000(a, b) - want) < 1e-4, `${a} vs ${b}: ${E.deltaE2000(a, b)} != ${want}`);
    assert.ok(Math.abs(E.deltaE2000(b, a) - want) < 1e-4, 'symmetric');
  }
  assert.equal(E.deltaE2000([60, 10, 20], [60, 10, 20]), 0);
});

test('closeness and describeDiff use plain words', () => {
  assert.equal(E.closeness(1.2).key, 'very-close');
  assert.equal(E.closeness(3).key, 'close');
  assert.equal(E.closeness(5).key, 'near');
  assert.equal(E.closeness(12).key, 'rough');
  assert.deepEqual([...E.describeDiff([70, 15, 25], [64, 15, 25])], ['noticeably darker']);
  assert.ok(E.describeDiff([70, 15, 25], [70, 12, 28]).includes('more golden'));
  assert.ok(E.describeDiff([70, 12, 28], [70, 15, 25]).includes('more rosy'));
});

test('database is well formed', () => {
  assert.ok(DB.lines.length >= 15);
  assert.ok(DB.sources.length >= 1 && DB.sources.every(s => s.license && s.url));
  const ids = new Set();
  for (const l of DB.lines) {
    assert.ok(!ids.has(l.id), `duplicate line ${l.id}`); ids.add(l.id);
    assert.ok(DB.sources.some(s => s.id === l.source), `${l.id} has no source`);
    const usable = l.shades.filter(s => s.lab);
    assert.ok(usable.length >= 20, `${l.id} has only ${usable.length} usable shades`);
    const sids = new Set(l.shades.map(s => s.id));
    assert.equal(sids.size, l.shades.length, `${l.id} has duplicate shade ids`);
    for (const s of l.shades) {
      assert.match(s.id, /^[a-z0-9-]+$/);
      assert.ok(s.label);
      if (s.lab) {
        assert.match(s.hex, /^#[0-9A-F]{6}$/);
        const [L, a, b] = s.lab;
        assert.ok(L > 10 && L < 97 && a > -5 && a < 45 && b > 0 && b < 60, `${l.id}/${s.id} lab ${s.lab} is not a skin tone`);
      } else {
        assert.ok(s.problem, `${l.id}/${s.id} has no colour and no reason`);
      }
    }
  }
});

test('a shade matches its twin in a sister line', () => {
  const soft = E.findLine(DB, 'fenty-soft-matte-longwear');
  const hyd = E.findLine(DB, 'fenty-hydrating-longwear');
  // Fenty uses the same shade numbers in both lines; deep and light ends should land near each other.
  for (const code of ['110', '240', '450']) {
    const m = E.matchesIn(hyd, E.findShade(soft, code), 3);
    assert.equal(m.length, 3);
    const best = Number(m[0].shade.label);
    assert.ok(Math.abs(best - Number(code)) <= 60, `Fenty ${code} -> ${best}`);
  }
});

test('matches are ranked, light finds light, deep finds deep', () => {
  const may = E.findLine(DB, 'maybelline-fit-me-matte');
  const juvia = E.findLine(DB, 'juvias-place-i-am-magic');
  const light = E.findShade(may, '110-porcelain'), deep = E.findShade(may, '380-espresso');
  const ml = E.matchesIn(juvia, light, 3), md = E.matchesIn(juvia, deep, 3);
  assert.ok(ml[0].dE <= ml[1].dE && ml[1].dE <= ml[2].dE);
  assert.ok(ml[0].shade.lab[0] > md[0].shade.lab[0] + 25, 'light and deep inputs land far apart');
  const all = E.bestAcross(DB, may.id, light);
  assert.equal(all.length, DB.lines.length - 1);
  assert.ok(all.every((r, i) => i === 0 || all[i - 1].matches[0].score <= r.matches[0].score));
  assert.ok(all.every(r => r.line.id !== may.id));
});

test('undertone preference only reorders, never drops', () => {
  const nyx = E.findLine(DB, 'nyx-cant-stop-wont-stop');
  const mac = E.findLine(DB, 'mac-studio-fix-fluid');
  const from = nyx.shades.find(s => s.lab && s.undertone === 'cool');
  const plain = E.matchesIn(mac, from, 50), pref = E.matchesIn(mac, from, 50, true);
  assert.equal(plain.length, pref.length);
  assert.ok(pref.slice(0, 3).filter(m => m.sameUndertone).length >= plain.slice(0, 3).filter(m => m.sameUndertone).length);
});
