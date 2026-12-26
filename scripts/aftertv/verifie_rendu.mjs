// Ouvre la page explicative en ligne, vérifie au besoin la version publiée, contrôle que toutes les cartes de règles s'affichent sans erreur et sort en échec sinon.
// Lancer : node scripts/aftertv/verifie_rendu.mjs [adresse] [version] [capture.png]
import { createRequire } from 'node:module';
const require2 = createRequire(import.meta.url);
const { chromium } = require2('playwright');
const [base = 'https://odcstudio.fr/after-tv/', sha, capture] = process.argv.slice(2);
const racine = base.endsWith('/') ? base : base + '/';
const ennuis = [];
if (sha) {
  const enLigne = (await (await fetch(`${racine}version.txt?v=${Date.now()}`)).text()).trim();
  if (enLigne !== sha) ennuis.push(`version en ligne ${enLigne}, attendue ${sha}`);
}
const nav = await chromium.launch({ args: ['--mute-audio'] });
try {
  const page = await nav.newPage({ viewport: { width: 1440, height: 900 } });
  page.on('pageerror', (e) => ennuis.push(`erreur de la page : ${e.message}`));
  await page.goto(`${racine}how-it-works.html?v=${Date.now()}`, { waitUntil: 'load' });
  await page.waitForTimeout(5e3);
  await page.getByText('Rules', { exact: true }).first().click();
  await page.waitForTimeout(1500);
  const vues = await page.$$eval('.r-toutes li[data-n]', (li) => li.map((x) => x.dataset.n));
  const attendues = await page.evaluate(async () =>
    (await import('./how-it-works.js')).REGLES.map((r) => r.n),
  );
  const manquantes = attendues.filter((n) => !vues.includes(n));
  if (manquantes.length) ennuis.push(`cartes absentes de l'étape 11 : ${manquantes.join(', ')}`);
  if (capture) await page.screenshot({ path: capture, fullPage: false });
  console.log(`${vues.length} cartes affichées sur ${attendues.length}`);
} finally {
  await nav.close();
}
if (ennuis.length) {
  console.error(ennuis.join('\n'));
  process.exit(1);
}
console.log('page rendue conforme');
