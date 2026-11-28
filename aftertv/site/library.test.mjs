import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  fiche,
  filtre,
  compte,
  trie,
  nomFichier,
  crc32,
  zip,
  taille,
  duree,
  lienOriginal,
} from './library.js';
const BASE = 'https://medias.example/';
const L = [
  {
    id: 'a',
    nom: 'fire tunnel',
    theme: 'films',
    colonne: 3,
    duree_s: 12,
    octets: 5e6,
    video: 'loops/a.mp4',
    vignette: 'vignettes/a.jpg',
    mood: 'techno',
    roles: ['drop', 'hyper'],
    vitesse: 'rapide',
    loop: true,
    styles: ['hard techno, industriel'],
    tags: ['forme:organique', 'sujet:feu', 'espace:profond'],
  },
  {
    id: 'b',
    nom: 'Beach',
    theme: 'nature',
    colonne: 1,
    duree_s: 30,
    octets: 9e6,
    video: 'loops/b.mp4',
    vignette: 'vignettes/b.jpg',
    mood: 'les deux',
    roles: ['break'],
    vitesse: 'lent',
    tags: ['forme:organique', 'sujet:eau'],
  },
  {
    id: 'nsfw-x',
    nom: 'secret',
    theme: 'du cul',
    nsfw: 1,
    original: 'DRIVEX',
    roles: ['drop'],
    tags: ['sujet:corps'],
  },
];
const F = L.map((l) => fiche(l, BASE, { a: 'DRIVEA' }));
test('une fiche : tags en anglais, adresses complètes, original du Drive', () => {
  const a = F[0];
  assert.equal(a.video, 'https://medias.example/loops/a.mp4');
  assert.equal(a.original, 'DRIVEA');
  assert.deepEqual(a.facettes.get('Theme'), ['films']);
  assert.deepEqual(a.facettes.get('Section'), ['drop', 'hyper']);
  assert.deepEqual(a.facettes.get('Speed'), ['fast']);
  assert.deepEqual(a.facettes.get('Music style'), ['hard techno, industrial']);
  assert.deepEqual(a.facettes.get('Subject'), ['fire']);
  assert.deepEqual(a.facettes.get('Type'), ['seamless loop']);
  assert.deepEqual(F[1].facettes.get('Mood'), ['house and techno']);
});
test('une loop NSFW : pas de MP4, son original seulement, thème neutre', () => {
  const x = F[2];
  assert.equal(x.video, null);
  assert.equal(x.vignette, null);
  assert.equal(x.original, 'DRIVEX');
  assert.deepEqual(x.facettes.get('Theme'), ['adult']);
  assert.ok(x.facettes.get('Type').includes('NSFW'));
});
test("le nom en anglais : affiché, et l'ancien reste cherchable", () => {
  const f = fiche({ id: 'm', nom: 'mer pluie', video: 'loops/m.mp4' }, BASE, {}, { m: 'sea rain' });
  assert.equal(f.nom, 'sea rain');
  assert.equal(f.nomOrigine, 'mer pluie');
  assert.deepEqual(filtre([f], { q: 'pluie' }).length, 1);
  assert.deepEqual(filtre([f], { q: 'sea rain' }).length, 1);
  const n = fiche({ id: 'nsfw-1', nom: 'viol', nom_en: 'rape', nsfw: 1, original: 'D' }, BASE);
  assert.equal(n.nom, 'rape');
  assert.equal(fiche({ id: 'z', nom: 'dead sea' }, BASE).nomOrigine, null);
});
test('NSFW caché par défaut', () => {
  assert.deepEqual(
    filtre(F, {}).map((f) => f.id),
    ['a', 'b'],
  );
  assert.deepEqual(
    filtre(F, { nsfw: true }).map((f) => f.id),
    ['a', 'b', 'nsfw-x'],
  );
});
test('filtres : OU dans une famille, ET entre familles ; recherche sur le nom et les tags', () => {
  const choix = new Map([['Subject', new Set(['fire', 'water'])]]);
  assert.deepEqual(
    filtre(F, { choix }).map((f) => f.id),
    ['a', 'b'],
  );
  choix.set('Speed', new Set(['slow']));
  assert.deepEqual(
    filtre(F, { choix }).map((f) => f.id),
    ['b'],
  );
  assert.deepEqual(
    filtre(F, { q: 'FIRE' }).map((f) => f.id),
    ['a'],
  );
  assert.deepEqual(
    filtre(F, { q: 'organic deep' }).map((f) => f.id),
    ['a'],
  );
});
test('compteurs : une famille ne se réduit pas elle-même', () => {
  const choix = new Map([['Speed', new Set(['slow'])]]);
  const c = compte(F, { choix });
  assert.equal(c.get('Speed').get('fast'), 1);
  assert.equal(c.get('Speed').get('slow'), 1);
  assert.equal(c.get('Subject').get('fire'), void 0);
  assert.equal(c.get('Subject').get('water'), 1);
  assert.equal(c.get('Subject').get('body'), void 0);
});
test('tri', () => {
  assert.deepEqual(
    trie(F.slice(0, 2), 'timeline').map((f) => f.id),
    ['b', 'a'],
  );
  assert.deepEqual(
    trie(F.slice(0, 2), 'nom').map((f) => f.id),
    ['b', 'a'],
  );
  assert.deepEqual(
    trie(F.slice(0, 2), 'duree').map((f) => f.id),
    ['b', 'a'],
  );
});
test('noms de fichiers : sûrs sous Windows, uniques', () => {
  const pris = new Set();
  assert.equal(nomFichier('viol', 'mp4', pris), 'viol.mp4');
  assert.equal(nomFichier('viol', 'mp4', pris), 'viol (2).mp4');
  assert.equal(nomFichier('a/b:c?', 'mp4'), 'a b c.mp4');
  assert.equal(nomFichier('destruction crash', 'mp4'), 'destruction crash.mp4');
  assert.equal(nomFichier('CON', 'mp4'), 'loop CON.mp4');
  assert.equal(nomFichier('', 'mp4'), 'loop.mp4');
});
test('crc32 connu', () => {
  assert.equal(crc32(new TextEncoder().encode('123456789')), 3421780262);
});
test('un ZIP lisible : signatures, tailles, répertoire central', () => {
  const data = new TextEncoder().encode('hello');
  const parts = zip([
    { nom: 'é.mp4', data },
    { nom: 'b.mp4', data },
  ]);
  const tout = new Uint8Array(parts.reduce((s, p) => s + p.length, 0));
  let o = 0;
  for (const p of parts) {
    tout.set(p, o);
    o += p.length;
  }
  const v = new DataView(tout.buffer);
  assert.equal(v.getUint32(0, true), 67324752);
  assert.equal(v.getUint32(14, true), crc32(data));
  const fin = tout.length - 22;
  assert.equal(v.getUint32(fin, true), 101010256);
  assert.equal(v.getUint16(fin + 10, true), 2);
  const debutCentral = v.getUint32(fin + 16, true);
  assert.equal(v.getUint32(debutCentral, true), 33639248);
  assert.equal(debutCentral + v.getUint32(fin + 12, true), fin);
});
test("tailles, durées, lien de l'original", () => {
  assert.equal(taille(54e5), '5.4 MB');
  assert.equal(taille(23e8), '2.3 GB');
  assert.equal(duree(12.4), '12 s');
  assert.equal(duree(75), '1 min 15');
  assert.equal(
    lienOriginal('AB_c-1'),
    'https://drive.usercontent.google.com/download?id=AB_c-1&export=download&confirm=t',
  );
});
