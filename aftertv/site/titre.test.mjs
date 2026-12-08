import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  creerTitre,
  lireReponse,
  prochainDelai,
  versWav,
  SECURITE_MS,
  SIGNAL_MS,
  SIGNAL_MIN_MS,
  RETENTES_MAX,
  RATE_MS,
  PAUSE_MS,
  RATES_MAX,
  AUDD_REPOS_MS,
  PREMIER_MS,
  CONFIRME_MS,
  memeMorceau,
} from './titre.js';
test('lireReponse garde artiste et titre, refuse le non trouvé', () => {
  assert.equal(lireReponse({ trouve: false }), null);
  assert.deepEqual(lireReponse({ trouve: true, artiste: ' WERA ', titre: 'Automotion', annee: '2026' }), {
    artiste: 'WERA',
    titre: 'Automotion',
    album: null,
    label: null,
    annee: '2026',
    genre: null,
    source: null,
    genres: [],
    styles: [],
  });
});
test('budget : trouvé espace les essais, les échecs répétés font une pause', () => {
  assert.equal(prochainDelai(true, 0), SECURITE_MS);
  assert.equal(prochainDelai(false, 1), RATE_MS);
  assert.equal(prochainDelai(false, RATES_MAX), PAUSE_MS);
  assert.ok((36e5 / SIGNAL_MIN_MS) * (2 + RETENTES_MAX) + 36e5 / SECURITE_MS <= 120);
  assert.ok((36e5 * RATES_MAX) / (RATES_MAX * RATE_MS + PAUSE_MS) <= 150);
});
test('les styles Discogs et les genres du relais passent avec le titre', () => {
  const m = lireReponse({
    trouve: true,
    artiste: 'Kerri Chandler',
    titre: 'Rain',
    genres: ['Electronic', ' '],
    styles: ['House', 'Deep House'],
  });
  assert.deepEqual([m.genres, m.styles], [['Electronic'], ['House', 'Deep House']]);
});
test('un essai envoie l’empreinte au relais et annonce le titre', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const envois = [],
    vus = [];
  const tv = creerTitre({
    extrait: () => ({ pcm: new Float32Array(10), sr: 48e3 }),
    signer: async () => ({ uri: 'data:audio/vnd.shazam.sig;base64,AAAA', samplems: 1e4 }),
    fetcher: async (url, o) => {
      if (o.method === 'GET') return { ok: false };
      envois.push([url, JSON.parse(o.body)]);
      return { ok: true, status: 200, json: async () => ({ trouve: true, artiste: 'A', titre: 'B' }) };
    },
    quand: (m) => vus.push(m),
  });
  tv.demarrer();
  t.mock.timers.tick(PREMIER_MS);
  for (let i = 0; i < 5; i++) await Promise.resolve();
  await new Promise((r) => setImmediate(r));
  assert.equal(envois.length, 1);
  assert.equal(envois[0][0], '/after-tv/titre');
  assert.equal(envois[0][1].samplems, 1e4);
  assert.deepEqual(vus, []);
  t.mock.timers.tick(CONFIRME_MS);
  for (let i = 0; i < 5; i++) await Promise.resolve();
  await new Promise((r) => setImmediate(r));
  assert.equal(envois.length, 2);
  assert.deepEqual(
    vus.map((m) => m && m.titre),
    ['B'],
  );
  tv.arreter();
  assert.deepEqual(vus.at(-1), null);
});
test('silence : aucun envoi', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  let n = 0;
  const tv = creerTitre({
    extrait: () => ({ pcm: new Float32Array(1), sr: 1 }),
    silencieux: () => true,
    signer: async () => ({}),
    fetcher: async (u, o) => {
      if (o.method === 'GET') return { ok: false };
      n++;
      return { ok: false, status: 500 };
    },
  });
  tv.demarrer();
  t.mock.timers.tick(PREMIER_MS);
  await new Promise((r) => setImmediate(r));
  assert.equal(n, 0);
  tv.arreter();
});
test('versWav : en-tête RIFF, 16 kHz mono 16 bits', () => {
  const w = versWav(new Float32Array(48e3), 48e3);
  const d = new DataView(w.buffer);
  assert.equal(String.fromCharCode(...w.slice(0, 4)), 'RIFF');
  assert.equal(d.getUint32(24, true), 16e3);
  assert.equal(d.getUint16(22, true), 1);
  assert.equal(w.length, 44 + 16e3 * 2);
});
test('AudD : seulement après 2 ratés de Shazam, une fois par morceau', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  let horloge = 0;
  const appels = [];
  const tv = creerTitre({
    extrait: () => ({ pcm: new Float32Array(16e3), sr: 16e3 }),
    signer: async () => ({ uri: 'x', samplems: 1e4 }),
    maintenant: () => horloge,
    fetcher: async (url, o) => {
      if (o.method === 'GET') return { ok: true, json: async () => ({ aujourdhui: 3, par_jour: 50 }) };
      appels.push(url);
      return { ok: true, status: 200, json: async () => ({ trouve: false }) };
    },
  });
  const pas = async (ms) => {
    horloge += ms;
    t.mock.timers.tick(ms);
    for (let i = 0; i < 3; i++) await new Promise((r) => setImmediate(r));
  };
  tv.demarrer();
  await pas(11e3);
  await pas(RATE_MS);
  await pas(RATE_MS);
  await pas(PAUSE_MS);
  const audd = appels.filter((u) => u.endsWith('titre-audd')).length;
  assert.equal(audd, 1, appels.join(' '));
  await pas(AUDD_REPOS_MS);
  assert.equal(appels.filter((u) => u.endsWith('titre-audd')).length, 2, appels.join(' '));
  const e = tv.etat();
  assert.equal(e.shazam.statut, 'rate');
  assert.equal(e.audd.statut, 'rate');
  assert.equal(e.audd.essais, 2);
  assert.equal(e.audd.par_jour, 50);
  tv.arreter();
});
test('un faux positif isolé ne remplace pas le titre affiché ; un nouveau titre confirmé, si', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const reponses = ['Bon', 'Bon', 'Faux', 'Bon', 'Suivant', 'Suivant'];
  const vus = [];
  const tv = creerTitre({
    extrait: () => ({ pcm: new Float32Array(10), sr: 48e3 }),
    signer: async () => ({ uri: 'x', samplems: 1e4 }),
    fetcher: async (url, o) =>
      o.method === 'GET'
        ? { ok: false }
        : {
            ok: true,
            status: 200,
            json: async () => ({ trouve: true, artiste: 'A', titre: reponses.shift() }),
          },
    quand: (m) => vus.push(m && m.titre),
  });
  const pas = async (ms) => {
    t.mock.timers.tick(ms);
    for (let i = 0; i < 5; i++) await Promise.resolve();
    await new Promise((r) => setImmediate(r));
  };
  tv.demarrer();
  await pas(PREMIER_MS);
  await pas(CONFIRME_MS);
  await pas(SECURITE_MS);
  await pas(CONFIRME_MS);
  await pas(SECURITE_MS);
  await pas(CONFIRME_MS);
  assert.deepEqual(vus, ['Bon', 'Suivant']);
  assert.ok(memeMorceau({ artiste: 'A', titre: 'B (Radio Edit)' }, { artiste: 'a', titre: 'b' }));
  tv.arreter();
});
function titreConfirme(t, reponses) {
  const vus = [],
    envois = [];
  let horloge = 0;
  const tv = creerTitre({
    extrait: () => ({ pcm: new Float32Array(10), sr: 48e3 }),
    signer: async () => ({ uri: 'x', samplems: 1e4 }),
    maintenant: () => horloge,
    fetcher: async (url, o) => {
      if (o.method === 'GET') return { ok: false };
      envois.push(url);
      return {
        ok: true,
        status: 200,
        json: async () => ({ trouve: true, artiste: 'A', titre: reponses.shift() ?? 'Z' }),
      };
    },
    quand: (m) => vus.push(m && m.titre),
  });
  const pas = async (ms) => {
    horloge += ms;
    t.mock.timers.tick(ms);
    for (let i = 0; i < 5; i++) await Promise.resolve();
    await new Promise((r) => setImmediate(r));
  };
  return { tv, vus, envois, pas };
}
test('V110 : un titre confirmé n’est plus cherché toutes les 30 s, la sécurité repart à 2 min', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const { tv, vus, envois, pas } = titreConfirme(t, ['Bon', 'Bon', 'Bon', 'Bon']);
  tv.demarrer();
  await pas(PREMIER_MS);
  await pas(CONFIRME_MS);
  assert.deepEqual(vus, ['Bon']);
  assert.equal(envois.length, 2);
  await pas(3e4);
  await pas(6e4);
  assert.equal(envois.length, 2);
  assert.equal(tv.etat().cause.code, 'securite');
  await pas(SECURITE_MS - 9e4 + 1);
  assert.equal(envois.length, 3);
  tv.arreter();
});
test('V110 : un signal de l’oreille lance un essai, le nouveau titre passe après confirmation', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const { tv, vus, envois, pas } = titreConfirme(t, ['Bon', 'Bon', 'Nouveau', 'Nouveau']);
  tv.demarrer();
  await pas(PREMIER_MS);
  await pas(CONFIRME_MS);
  assert.equal(tv.signalerChangement('mix ended'), true);
  assert.deepEqual(tv.etat().cause, { code: 'changement', detail: 'mix ended' });
  await pas(SIGNAL_MS);
  assert.equal(envois.length, 3);
  await pas(CONFIRME_MS);
  assert.deepEqual(vus, ['Bon', 'Nouveau']);
  tv.arreter();
});
test('V110 : l’ancien titre encore dans l’extrait : un réessai, puis la sécurité', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const { tv, envois, pas } = titreConfirme(t, ['Bon', 'Bon', 'Bon', 'Bon', 'Bon', 'Bon']);
  tv.demarrer();
  await pas(PREMIER_MS);
  await pas(CONFIRME_MS);
  tv.signalerChangement('silence');
  await pas(SIGNAL_MS);
  assert.equal(tv.etat().cause.code, 'reessai');
  await pas(RATE_MS);
  assert.equal(envois.length, 4);
  assert.equal(tv.etat().cause.code, 'securite');
  tv.arreter();
});
test('V110 : deux signaux rapprochés ne font qu’un essai ; sans écoute, rien', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const { tv, envois, pas } = titreConfirme(t, ['Bon', 'Bon', 'Bon', 'Bon', 'Bon', 'Bon']);
  assert.equal(tv.signalerChangement('x'), false);
  tv.demarrer();
  await pas(PREMIER_MS);
  await pas(CONFIRME_MS);
  assert.equal(tv.signalerChangement('a'), true);
  await pas(SIGNAL_MS);
  await pas(RATE_MS);
  assert.equal(tv.signalerChangement('b'), false);
  assert.equal(envois.length, 4);
  tv.arreter();
});
