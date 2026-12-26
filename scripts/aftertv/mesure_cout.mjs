// Ouvre la page dans un navigateur sans écran, lance la lecture, puis affiche le nombre de requêtes et les Mo transférés par type et par hôte, au chargement puis pendant la lecture.
// Lancer : node scripts/aftertv/mesure_cout.mjs [adresse] [secondes]
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
const adresse = process.argv[2] || 'https://odcstudio.fr/after-tv/';
const duree = Number(process.argv[3] || 180);
const nav = await chromium.launch({ args: ['--mute-audio', '--autoplay-policy=no-user-gesture-required'] });
const p = await nav.newPage({ viewport: { width: 1280, height: 720 } });
const lignes = [];
let depart = null;
p.on('requestfinished', async (r) => {
  const u = new URL(r.url());
  let octets = 0;
  try {
    octets = (await r.sizes()).responseBodySize || 0;
  } catch {}
  lignes.push({
    t: depart ? (Date.now() - depart) / 1e3 : -1,
    hote: u.host,
    chemin: u.pathname,
    methode: r.method(),
    plage: !!r.headers()['range'],
    octets,
  });
});
await p.goto(adresse);
await p.waitForTimeout(3e3);
await p.getByText('Enter', { exact: true }).click();
depart = Date.now();
await p.waitForTimeout(duree * 1e3);
await nav.close();
const groupe = (l) =>
  l.chemin.startsWith('/after-tv/titre') || l.chemin.startsWith('/after-tv/relais')
    ? 'worker ' + l.chemin.split('/').slice(0, 3).join('/')
    : /\.mp4$|\.webm$/.test(l.chemin)
      ? 'video ' + l.hote
      : /\.(jpg|webp|png)$/.test(l.chemin)
        ? 'image ' + l.hote
        : 'autre ' + l.hote;
const avant = lignes.filter((l) => l.t < 0),
  pendant = lignes.filter((l) => l.t >= 0);
for (const [nom, ls] of [
  ['chargement', avant],
  [`${duree} s de lecture`, pendant],
]) {
  const g = {};
  for (const l of ls) {
    const k = groupe(l);
    g[k] ??= { n: 0, mo: 0, plages: 0 };
    g[k].n++;
    g[k].mo += l.octets / 1e6;
    g[k].plages += l.plage;
  }
  console.log(`== ${nom}`);
  for (const [k, v] of Object.entries(g).sort((a, b) => b[1].mo - a[1].mo))
    console.log(
      `${k.padEnd(60)} ${String(v.n).padStart(5)} req  ${v.mo.toFixed(1).padStart(7)} Mo  ${v.plages} plages`,
    );
}
