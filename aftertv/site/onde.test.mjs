import { test } from 'node:test';
import assert from 'node:assert/strict';
import { niveauColonne, normaliser } from './onde.js';

test('niveauColonne : RMS du signal', () => {
  assert.equal(niveauColonne(new Float32Array([0, 0, 0])), 0);
  assert.ok(Math.abs(niveauColonne(new Float32Array([1, -1, 1, -1])) - 1) < 1e-9);
});

test('normaliser : rapporte au plafond, borne à 1, garde les marques', () => {
  const r = normaliser([{ v: 0.1, m: true }, { v: 0.4, m: false }], 0.2);
  assert.deepEqual(r.map((c) => c.h), [0.5, 1]);
  assert.equal(r[0].m, true);
});

test('normaliser : un silence ne gonfle pas jusqu’au plein', () => {
  const r = normaliser([{ v: 0.001 }], 0);
  assert.ok(r[0].h < 0.1);
});
