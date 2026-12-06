const NOM_SUR = /^[a-z0-9-]{1,40}$/;
function nomSoiree(params) {
  const n = (params?.get?.('soiree') || '').trim().toLowerCase();
  return NOM_SUR.test(n) ? n : null;
}
async function lireSoiree(params, charger = (u) => fetch(u, { cache: 'no-cache' })) {
  const nom = nomSoiree(params);
  if (!nom) return null;
  try {
    const r = await charger(`soirees/${nom}.json`);
    if (!r.ok) return null;
    const s = await r.json();
    if (!s || typeof s.manifest !== 'string' || !s.tag_theme || !s.tag_tous) return null;
    return { ...s, nom };
  } catch {
    return null;
  }
}
const tagsSoiree = (s, allumee) => (s ? [allumee ? s.tag_theme : s.tag_tous] : []);
const ROUGE_NOIR_ATTENTE_MIN_MS = 60 * 1e3;
const ROUGE_NOIR_ATTENTE_MAX_MS = 3 * 60 * 1e3;
const ROUGE_NOIR_MESURES = 8;
function creerRougeNoir({
  attenteMin = ROUGE_NOIR_ATTENTE_MIN_MS,
  attenteMax = ROUGE_NOIR_ATTENTE_MAX_MS,
  mesures = ROUGE_NOIR_MESURES,
  hasard = Math.random,
} = {}) {
  const tirer = (depuis) => depuis + attenteMin + hasard() * Math.max(0, attenteMax - attenteMin);
  let prochain = null,
    en = null;
  return {
    get actif() {
      return en !== null;
    },
    temps({ maintenant, mode }) {
      if (prochain === null) prochain = tirer(maintenant);
      if (en !== null) {
        en++;
        if (mode !== 'drop' || en >= mesures * 4) {
          en = null;
          prochain = tirer(maintenant);
          return 'eteindre';
        }
        return null;
      }
      if (maintenant < prochain || mode !== 'drop') return null;
      en = 0;
      return 'allumer';
    },
    couper() {
      const etait = en !== null;
      en = null;
      prochain = null;
      return etait;
    },
  };
}
const CSS = `
#rouge-noir { position: fixed; inset: 0; z-index: 19; pointer-events: none; background: #c4001a;
  mix-blend-mode: multiply; opacity: 0; transition: opacity 180ms linear; }
body.rouge-noir #rouge-noir { opacity: 1; }
body.rouge-noir #miroir, body.rouge-noir #vignette, body.rouge-noir #trails, body.rouge-noir #vhs {
  filter: grayscale(1) contrast(1.9) brightness(1.05); }
body.silence #rouge-noir, body.trou #rouge-noir { visibility: hidden; }`;
function installerRougeNoir(doc = document) {
  if (doc.getElementById('rouge-noir')) return (oui) => doc.body.classList.toggle('rouge-noir', !!oui);
  const style = doc.createElement('style');
  style.textContent = CSS;
  doc.head.append(style);
  const voile = doc.createElement('div');
  voile.id = 'rouge-noir';
  voile.setAttribute('aria-hidden', 'true');
  doc.body.append(voile);
  return (oui) => doc.body.classList.toggle('rouge-noir', !!oui);
}
export {
  NOM_SUR,
  ROUGE_NOIR_ATTENTE_MAX_MS,
  ROUGE_NOIR_ATTENTE_MIN_MS,
  ROUGE_NOIR_MESURES,
  creerRougeNoir,
  installerRougeNoir,
  lireSoiree,
  nomSoiree,
  tagsSoiree,
};
