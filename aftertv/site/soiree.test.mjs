import { test } from 'node:test';
import assert from 'node:assert/strict';
import { nomSoiree, lireSoiree, tagsSoiree, creerRougeNoir } from './soiree.js';
const P = (s) => new URLSearchParams(s);
test('nomSoiree : seulement un nom sûr', () => {
  assert.equal(nomSoiree(P('soiree=nonnes')), 'nonnes');
  assert.equal(nomSoiree(P('soiree=Nonnes')), 'nonnes');
  assert.equal(nomSoiree(P('soiree=../config')), null);
  assert.equal(nomSoiree(P('soiree=https://x.y/z')), null);
  assert.equal(nomSoiree(P('')), null);
});
test('lireSoiree : lit soirees/<nom>.json, null si absent ou incomplet', async () => {
  const vu = [];
  const ok = (corps) => async (u) => {
    vu.push(u);
    return { ok: true, json: async () => corps };
  };
  const s = await lireSoiree(
    P('soiree=nonnes'),
    ok({ manifest: 'soirees/nonnes-manifest.json', tag_theme: 'party:theme', tag_tous: 'party:all' }),
  );
  assert.equal(vu[0], 'soirees/nonnes.json');
  assert.equal(s.nom, 'nonnes');
  assert.equal(await lireSoiree(P('soiree=nonnes'), ok({ manifest: 'x.json' })), null);
  assert.equal(await lireSoiree(P('soiree=nonnes'), async () => ({ ok: false })), null);
  assert.equal(
    await lireSoiree(P('soiree=nonnes'), async () => {
      throw new Error('réseau');
    }),
    null,
  );
  assert.equal(await lireSoiree(P('x=1'), ok({})), null);
});
test('tagsSoiree : le thème allumé, tous sinon, rien hors soirée', () => {
  const s = { tag_theme: 'party:theme', tag_tous: 'party:all' };
  assert.deepEqual(tagsSoiree(s, true), ['party:theme']);
  assert.deepEqual(tagsSoiree(s, false), ['party:all']);
  assert.deepEqual(tagsSoiree(null, true), []);
});
test('rouge et noir : sur un drop, après l’attente tirée, tient 8 mesures', () => {
  const r = creerRougeNoir({ attenteMin: 1e3, attenteMax: 1e3, mesures: 8, hasard: () => 0 });
  assert.equal(r.temps({ maintenant: 0, mode: 'drop' }), null);
  assert.equal(r.temps({ maintenant: 999, mode: 'drop' }), null);
  assert.equal(r.temps({ maintenant: 1e3, mode: 'break' }), null);
  assert.equal(r.temps({ maintenant: 1001, mode: 'drop' }), 'allumer');
  assert.ok(r.actif);
  let geste = null,
    n = 0;
  while (geste === null && n < 100) {
    geste = r.temps({ maintenant: 2e3 + n, mode: 'drop' });
    n++;
  }
  assert.equal(geste, 'eteindre');
  assert.equal(n, 32);
  assert.equal(r.temps({ maintenant: 2100, mode: 'drop' }), null);
});
test('rouge et noir : s’éteint quand le drop finit', () => {
  const r = creerRougeNoir({ attenteMin: 0, attenteMax: 0, hasard: () => 0 });
  assert.equal(r.temps({ maintenant: 0, mode: 'drop' }), 'allumer');
  assert.equal(r.temps({ maintenant: 1, mode: 'break' }), 'eteindre');
  assert.equal(r.actif, false);
});
