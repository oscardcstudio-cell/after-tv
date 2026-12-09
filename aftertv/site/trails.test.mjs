import { test } from 'node:test';
import assert from 'node:assert/strict';
import { partNouvelle } from './trails.js';
test("V99 : sans niveau, l'image nouvelle prend toute la place ; à 0,8 il reste des traînées", () => {
  assert.equal(partNouvelle(0), 1);
  assert.ok(partNouvelle(0.8) < 0.35 && partNouvelle(0.8) > 0.2);
  assert.ok(partNouvelle(0.5) > partNouvelle(0.8));
  assert.equal(partNouvelle('x'), 1);
  assert.equal(partNouvelle(3), partNouvelle(1));
});
test("V99 : des traînées posées puis retirées avant l'image suivante ne restent pas allumées", async () => {
  const { creerTrails } = await import('./trails.js');
  const images = [];
  const classes = new Set();
  const canvas = () => ({
    hidden: false,
    width: 0,
    height: 0,
    setAttribute() {},
    getContext: () => ({}),
    classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c) },
  });
  const avant = {
    document: globalThis.document,
    raf: globalThis.requestAnimationFrame,
    caf: globalThis.cancelAnimationFrame,
    st: globalThis.setTimeout,
  };
  globalThis.document = { createElement: canvas, body: { append() {} } };
  globalThis.requestAnimationFrame = (f) => {
    images.push(f);
    return images.length;
  };
  globalThis.cancelAnimationFrame = () => {};
  globalThis.setTimeout = () => 0;
  try {
    const t = creerTrails({ couches: () => [], parent: { append() {} } });
    t.regler(0.8);
    t.regler(0);
    for (const f of images.splice(1)) f();
    assert.equal(classes.has('on'), false, "la classe « on » ne revient pas après l'extinction");
    t.regler(0.8);
    for (const f of images.splice(1)) f();
    assert.equal(classes.has('on'), true, 'rallumées : elles se montrent');
  } finally {
    globalThis.document = avant.document;
    globalThis.requestAnimationFrame = avant.raf;
    globalThis.cancelAnimationFrame = avant.caf;
    globalThis.setTimeout = avant.st;
  }
});
