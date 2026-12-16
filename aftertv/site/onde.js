const COLONNE_MS = 50;
const PAS_PX = 3;
const BARRE_PX = 2;
const HAUT = 0.68;
const REFLET_ALPHA = 0.35;
const GAIN_DECROIT = 0.995;
const GAIN_PLANCHER = 0.02;

function niveauColonne(echantillons) {
  let s = 0;
  for (let i = 0; i < echantillons.length; i++) s += echantillons[i] * echantillons[i];
  return Math.sqrt(s / (echantillons.length || 1));
}

function normaliser(colonnes, plafond) {
  const p = Math.max(plafond, GAIN_PLANCHER);
  return colonnes.map((c) => ({ ...c, h: Math.min(1, c.v / p) }));
}

function creerOnde(canvas, { analyseur, moinsDAnimation = false, couleur = '#f2f2f2', trait = 'rgba(242,242,242,0.42)' }) {
  const ctx = canvas.getContext('2d');
  let colonnes = [];
  let somme = 0;
  let n = 0;
  let plafond = GAIN_PLANCHER;
  let derniere = performance.now();
  let marque = false;
  let tampon = null;
  let image = 0;
  let actif = false;

  function capacite() {
    return Math.max(1, Math.floor(canvas.clientWidth / PAS_PX));
  }

  function echantillonner() {
    const a = analyseur();
    if (!a) return;
    if (!tampon || tampon.length !== a.fftSize) tampon = new Float32Array(a.fftSize);
    a.getFloatTimeDomainData(tampon);
    somme += niveauColonne(tampon);
    n++;
  }

  function pousser() {
    const v = n ? somme / n : 0;
    somme = 0;
    n = 0;
    plafond = Math.max(v, plafond * GAIN_DECROIT, GAIN_PLANCHER);
    colonnes.push({ v, m: marque });
    marque = false;
    const max = capacite();
    if (colonnes.length > max) colonnes.splice(0, colonnes.length - max);
  }

  function dessiner() {
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const base = Math.round(h * HAUT);
    const cols = normaliser(colonnes, plafond);
    const debut = w - cols.length * PAS_PX;
    cols.forEach((c, i) => {
      const x = debut + i * PAS_PX;
      const age = cols.length > 1 ? i / (cols.length - 1) : 1;
      if (c.m) {
        ctx.fillStyle = trait;
        ctx.fillRect(x, 0, 1, h);
      }
      const haut = Math.max(1, Math.round(c.h * base));
      const bas = Math.max(1, Math.round(c.h * (h - base - 1)));
      ctx.globalAlpha = 0.3 + 0.7 * age;
      ctx.fillStyle = couleur;
      ctx.fillRect(x, base - haut, BARRE_PX, haut);
      ctx.globalAlpha = (0.3 + 0.7 * age) * REFLET_ALPHA;
      ctx.fillRect(x, base + 1, BARRE_PX, bas);
    });
    ctx.globalAlpha = 1;
  }

  function boucle(t) {
    if (!actif) return;
    image = requestAnimationFrame(boucle);
    if (!canvas.isConnected || canvas.offsetParent === null) return;
    echantillonner();
    const pas = moinsDAnimation ? COLONNE_MS * 5 : COLONNE_MS;
    if (t - derniere < pas) return;
    derniere = t;
    pousser();
    dessiner();
  }

  return {
    demarrer() {
      if (actif) return;
      actif = true;
      image = requestAnimationFrame(boucle);
    },
    arreter() {
      actif = false;
      cancelAnimationFrame(image);
      colonnes = [];
      plafond = GAIN_PLANCHER;
      dessiner();
    },
    mesure() {
      marque = true;
    },
  };
}

export { COLONNE_MS, creerOnde, niveauColonne, normaliser };
