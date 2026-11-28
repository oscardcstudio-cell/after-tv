import { libelleTag, styleEn, VITESSES, themeEn } from './tags-en.js';
const SECTIONS = { drop: 'drop', break: 'break', suspension: 'suspension', hyper: 'hyper' };
const MOODS = { house: 'house', techno: 'techno', 'les deux': 'house and techno' };
const ORDRE = [
  'Theme',
  'Music style',
  'Section',
  'Mood',
  'Speed',
  'Type',
  'Subject',
  'Technique',
  'Medium',
  'Framing',
  'Movement',
  'Shape',
  'Space',
  'Lines',
  'Composition',
  'Distribution',
  'Symmetry',
  'Color',
  'Warmth',
  'Tone',
  'Place',
  'Light',
];
const OUVERTS = new Set(['Theme', 'Music style', 'Section']);
const LIMITE_ZIP = 15e8;
const lienOriginal = (id) =>
  `https://drive.usercontent.google.com/download?id=${encodeURIComponent(id)}&export=download&confirm=t`;
function fiche(l, base, originaux = {}, nomsEn = {}) {
  const facettes = new Map();
  const pose = (f, v) => {
    if (v == null || v === '') return;
    if (!facettes.has(f)) facettes.set(f, []);
    const a = facettes.get(f);
    if (!a.includes(v)) a.push(v);
  };
  pose('Theme', themeEn(l.theme));
  for (const s of l.styles || []) pose('Music style', styleEn(s));
  for (const r of l.roles || []) pose('Section', SECTIONS[r] ?? r);
  pose('Mood', MOODS[l.mood || 'les deux'] ?? l.mood);
  pose('Speed', VITESSES[l.vitesse]);
  if (l.loop) pose('Type', 'seamless loop');
  if (l.one_shot) pose('Type', 'one shot');
  if (l.old) pose('Type', 'old');
  if (l.mask) pose('Type', 'mask');
  if (l.hd) pose('Type', 'HD');
  if (l.nsfw) pose('Type', 'NSFW');
  for (const t of l.tags || []) {
    const { famille, valeur } = libelleTag(t);
    if (famille && famille !== 'Theme') pose(famille, valeur);
  }
  const url = (p) => (p ? new URL(p, base).href : null);
  const nom = l.nom_en ?? nomsEn[l.id] ?? l.nom ?? 'untitled';
  return {
    id: String(l.id ?? `${l.colonne}-${l.nom}`),
    nom,
    nomOrigine: nom !== l.nom ? (l.nom ?? null) : null,
    colonne: l.colonne ?? null,
    nsfw: !!l.nsfw,
    duree: Number.isFinite(l.duree_s) ? l.duree_s : null,
    octets: Number.isFinite(l.octets) ? l.octets : null,
    video: l.nsfw ? null : url(l.video),
    vignette: l.nsfw ? null : url(l.vignette),
    original: l.original ?? originaux[l.id] ?? null,
    facettes,
    texte: [nom, l.nom, ...[...facettes.values()].flat()].join(' ').toLowerCase(),
  };
}
function garde(f, { q = '', choix = new Map(), nsfw = false } = {}, sauf = null) {
  if (f.nsfw && !nsfw) return false;
  if (
    q &&
    !q
      .trim()
      .toLowerCase()
      .split(/\s+/)
      .every((m) => f.texte.includes(m))
  )
    return false;
  for (const [fam, vals] of choix) {
    if (fam === sauf || !vals.size) continue;
    if (!(f.facettes.get(fam) || []).some((v) => vals.has(v))) return false;
  }
  return true;
}
const filtre = (fiches, etat) => fiches.filter((f) => garde(f, etat));
function compte(fiches, etat) {
  const out = new Map();
  for (const fam of ORDRE) out.set(fam, new Map());
  for (const f of fiches) {
    for (const [fam, vals] of f.facettes) {
      if (!out.has(fam)) out.set(fam, new Map());
      if (!garde(f, etat, fam)) continue;
      const m = out.get(fam);
      for (const v of vals) m.set(v, (m.get(v) || 0) + 1);
    }
  }
  for (const [fam, vals] of etat.choix || [])
    for (const v of vals) if (!out.get(fam)?.has(v)) out.get(fam)?.set(v, 0);
  return out;
}
function trie(fiches, cle) {
  const a = [...fiches];
  const parNom = (x, y) => x.nom.localeCompare(y.nom, 'en', { sensitivity: 'base' });
  if (cle === 'nom') return a.sort(parNom);
  if (cle === 'duree') return a.sort((x, y) => (y.duree ?? -1) - (x.duree ?? -1) || parNom(x, y));
  if (cle === 'poids') return a.sort((x, y) => (y.octets ?? -1) - (x.octets ?? -1) || parNom(x, y));
  return a.sort((x, y) => (x.colonne ?? 1e9) - (y.colonne ?? 1e9) || parNom(x, y));
}
function taille(o) {
  if (!Number.isFinite(o) || o <= 0) return '';
  if (o >= 1e9) return `${(o / 1e9).toFixed(1)} GB`;
  if (o >= 1e6) return `${(o / 1e6).toFixed(o >= 1e8 ? 0 : 1)} MB`;
  return `${Math.max(1, Math.round(o / 1e3))} KB`;
}
function duree(s) {
  if (!Number.isFinite(s)) return '';
  if (s < 60) return `${Math.round(s)} s`;
  return `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, '0')}`;
}
function nomFichier(nom, ext, pris = new Set()) {
  let base = String(nom ?? '')
    .normalize('NFC')
    .replace(/[\u0000-\u001f\u007f<>:"/\\|?*-]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/[. ]+$/, '');
  if (!base || /^(con|prn|aux|nul|com\d|lpt\d)$/i.test(base)) base = `loop ${base}`.trim();
  base = base.slice(0, 120);
  let n = `${base}.${ext}`;
  for (let i = 2; pris.has(n.toLowerCase()); i++) n = `${base} (${i}).${ext}`;
  pris.add(n.toLowerCase());
  return n;
}
const TABLE_CRC = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 3988292384 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();
function crc32(octets, crc = 0) {
  let c = ~crc >>> 0;
  for (let i = 0; i < octets.length; i++) c = TABLE_CRC[(c ^ octets[i]) & 255] ^ (c >>> 8);
  return ~c >>> 0;
}
function zip(fichiers, date = new Date()) {
  const enc = new TextEncoder();
  const heure = ((date.getHours() << 11) | (date.getMinutes() << 5) | (date.getSeconds() >> 1)) & 65535;
  const jour = (((date.getFullYear() - 1980) << 9) | ((date.getMonth() + 1) << 5) | date.getDate()) & 65535;
  const parts = [],
    central = [];
  let pos = 0;
  for (const { nom, data } of fichiers) {
    const n = enc.encode(nom),
      crc = crc32(data),
      taille2 = data.length;
    const loc = new DataView(new ArrayBuffer(30));
    loc.setUint32(0, 67324752, true);
    loc.setUint16(4, 20, true);
    loc.setUint16(6, 2048, true);
    loc.setUint16(8, 0, true);
    loc.setUint16(10, heure, true);
    loc.setUint16(12, jour, true);
    loc.setUint32(14, crc, true);
    loc.setUint32(18, taille2, true);
    loc.setUint32(22, taille2, true);
    loc.setUint16(26, n.length, true);
    loc.setUint16(28, 0, true);
    const cen = new DataView(new ArrayBuffer(46));
    cen.setUint32(0, 33639248, true);
    cen.setUint16(4, 20, true);
    cen.setUint16(6, 20, true);
    cen.setUint16(8, 2048, true);
    cen.setUint16(10, 0, true);
    cen.setUint16(12, heure, true);
    cen.setUint16(14, jour, true);
    cen.setUint32(16, crc, true);
    cen.setUint32(20, taille2, true);
    cen.setUint32(24, taille2, true);
    cen.setUint16(28, n.length, true);
    cen.setUint32(42, pos, true);
    parts.push(new Uint8Array(loc.buffer), n, data);
    central.push(new Uint8Array(cen.buffer), n);
    pos += 30 + n.length + taille2;
  }
  const tailleCentral = central.reduce((s, p) => s + p.length, 0);
  const fin = new DataView(new ArrayBuffer(22));
  fin.setUint32(0, 101010256, true);
  fin.setUint16(8, fichiers.length, true);
  fin.setUint16(10, fichiers.length, true);
  fin.setUint32(12, tailleCentral, true);
  fin.setUint32(16, pos, true);
  return [...parts, ...central, new Uint8Array(fin.buffer)];
}
if (typeof document !== 'undefined') demarre();
async function demarre() {
  const $ = (s) => document.querySelector(s);
  const h = (tag, attrs, ...enfants) => {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === 'text') el.textContent = v;
      else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? '' : v);
    }
    for (const e of enfants.flat()) if (e != null) el.append(e);
    return el;
  };
  const PARAMS = new URLSearchParams(location.search);
  const LOCAL = ['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname);
  const { lireConfig, lireManifeste } = await import('./moteur.js');
  const { parametreSur } = await import('./adresses.js');
  const config = await lireConfig();
  const deploiement = LOCAL
    ? await fetch('/aftertv/deploiement.json')
        .then((r) => r.json())
        .catch(() => ({}))
    : {};
  const medias =
    parametreSur(PARAMS, 'medias', [config.medias, deploiement.medias]) ??
    config.medias ??
    deploiement.medias;
  const base = medias ? new URL(medias, location.href).href : new URL('./', location.href).href;
  let loops = [];
  try {
    loops = JSON.parse((await lireManifeste(medias, LOCAL, config.manifest)).texte).loops || [];
  } catch (e) {
    console.error('manifeste', e);
  }
  const biblio = await fetch('library.json', { cache: 'no-cache' })
    .then((r) => (r.ok ? r.json() : {}))
    .catch(() => ({}));
  const fiches = [
    ...loops.map((l) => fiche(l, base, biblio.originaux || {}, biblio.noms_en || {})),
    ...(biblio.nsfw || []).map((l) => fiche(l, base)),
  ];
  const parId = new Map(fiches.map((f) => [f.id, f]));
  const etat = { q: '', choix: new Map(), nsfw: false, tri: 'timeline' };
  const choisis = new Set();
  let visibles = [],
    rendus = 0,
    ancre = null;
  const PAQUET = 96;
  const resume = $('#resume');
  if (!fiches.length) {
    resume.textContent = 'The library is not online right now.';
    return;
  }
  const filtres = $('#filtres');
  const ouverts = new Set(OUVERTS);
  function dessineFiltres() {
    const c = compte(fiches, etat);
    const blocs = [];
    for (const [fam, vals] of c) {
      if (!vals.size) continue;
      const choix = etat.choix.get(fam) || new Set();
      const liste = [...vals].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0])));
      const d = h(
        'details',
        {
          class: 'famille',
          open: ouverts.has(fam) || choix.size > 0,
          ontoggle: (e) => (e.currentTarget.open ? ouverts.add(fam) : ouverts.delete(fam)),
        },
        h(
          'summary',
          null,
          h('span', { text: fam }),
          choix.size ? h('span', { class: 'n-choix', text: String(choix.size) }) : null,
        ),
        h(
          'div',
          { class: 'valeurs' },
          liste.map(([v, n]) =>
            h(
              'button',
              {
                type: 'button',
                class: 'valeur',
                'data-cle': `${fam}\0${v}`,
                'aria-pressed': String(choix.has(v)),
                disabled: !n && !choix.has(v),
                onclick: () => bascule(fam, v),
              },
              h('span', { text: v }),
              h('span', { class: 'n', text: String(n) }),
            ),
          ),
        ),
      );
      blocs.push(d);
    }
    const focus = document.activeElement?.dataset?.cle;
    filtres.replaceChildren(...blocs);
    if (focus) [...filtres.querySelectorAll('.valeur')].find((b) => b.dataset.cle === focus)?.focus();
  }
  function bascule(fam, v, force = null) {
    const s = etat.choix.get(fam) || new Set();
    const met = force ?? !s.has(v);
    if (met) s.add(v);
    else s.delete(v);
    if (s.size) etat.choix.set(fam, s);
    else etat.choix.delete(fam);
    rafraichit();
  }
  function dessineActifs() {
    const el = $('#actifs');
    const puces = [];
    for (const [fam, vals] of etat.choix)
      for (const v of vals) {
        puces.push(
          h(
            'button',
            {
              type: 'button',
              class: 'puce-active',
              'aria-label': `Remove filter ${fam}: ${v}`,
              onclick: () => bascule(fam, v, false),
            },
            h('span', { class: 'fam', text: fam }),
            h('span', { text: v }),
            h('span', { 'aria-hidden': 'true', text: '×' }),
          ),
        );
      }
    el.hidden = !puces.length;
    if (puces.length)
      puces.push(
        h('button', {
          type: 'button',
          class: 'btn-texte',
          text: 'Clear all',
          onclick: () => {
            etat.choix.clear();
            rafraichit();
          },
        }),
      );
    el.replaceChildren(...puces);
  }
  const grille = $('#grille');
  function carte(f) {
    const coche = h('input', { type: 'checkbox', class: 'coche', 'aria-label': `Select ${f.nom}` });
    coche.checked = choisis.has(f.id);
    coche.addEventListener('click', (e) => {
      e.stopPropagation();
      choisit(f, e.shiftKey, coche.checked);
    });
    const media = f.vignette
      ? h(
          'div',
          { class: 'media' },
          h('img', { src: f.vignette, alt: '', loading: 'lazy', decoding: 'async' }),
        )
      : h(
          'div',
          { class: 'media sans-image' },
          h('span', { text: f.nsfw ? 'NSFW · original only' : 'No preview' }),
        );
    if (f.video) apercu(media, f.video);
    media.addEventListener('click', (e) => {
      if (!e.target.closest('video')) {
        coche.checked = !coche.checked;
        choisit(f, e.shiftKey, coche.checked);
      }
    });
    const meta = [duree(f.duree), taille(f.octets), f.colonne != null ? `column ${f.colonne}` : '']
      .filter(Boolean)
      .join(' · ');
    const tags = [];
    for (const fam of ORDRE)
      for (const v of f.facettes.get(fam) || []) {
        const actif = etat.choix.get(fam)?.has(v);
        tags.push(
          h(
            'button',
            {
              type: 'button',
              class: 'tag',
              'aria-pressed': String(!!actif),
              title: `Filter: ${fam} ${v}`,
              onclick: () => bascule(fam, v, true),
            },
            h('span', { class: 'fam', text: fam }),
            ` ${v}`,
          ),
        );
      }
    const actions = [];
    if (f.video)
      actions.push(
        h(
          'button',
          { type: 'button', class: 'btn-ligne petit', onclick: (e) => telechargeUn(f, e.currentTarget) },
          'MP4',
          f.octets ? h('span', { class: 'n', text: taille(f.octets) }) : null,
        ),
      );
    if (f.original)
      actions.push(
        h(
          'a',
          {
            class: 'btn-ligne petit',
            href: lienOriginal(f.original),
            rel: 'noopener',
            title: 'The original file (DXV codec, for Resolume)',
          },
          'Original',
        ),
      );
    return h(
      'li',
      { class: `carte${choisis.has(f.id) ? ' choisie' : ''}${f.nsfw ? ' nsfw' : ''}`, 'data-id': f.id },
      h('div', { class: 'cadre' }, media, coche),
      h(
        'div',
        { class: 'texte' },
        h('h2', {
          class: 'nom',
          text: f.nom,
          title: f.nomOrigine ? `${f.nom} (original name: ${f.nomOrigine})` : f.nom,
        }),
        meta ? h('p', { class: 'meta', text: meta }) : null,
        h('div', { class: 'tags' }, tags),
        actions.length ? h('div', { class: 'actions' }, actions) : null,
      ),
    );
  }
  function apercu(media, src) {
    let v = null;
    const montre = () => {
      if (v) return;
      v = h('video', {
        src,
        muted: true,
        loop: true,
        playsinline: true,
        preload: 'auto',
        'aria-hidden': 'true',
      });
      v.muted = true;
      media.append(v);
      v.play().catch(() => {});
    };
    const cache = () => {
      if (v) {
        v.pause();
        v.removeAttribute('src');
        v.load();
        v.remove();
        v = null;
      }
    };
    if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
      media.addEventListener('mouseenter', montre);
      media.addEventListener('mouseleave', cache);
    } else {
      const b = h(
        'button',
        { type: 'button', class: 'lecture', 'aria-label': 'Preview', 'aria-pressed': 'false' },
        '▶',
      );
      b.addEventListener('click', (e) => {
        e.stopPropagation();
        if (v) {
          cache();
          b.setAttribute('aria-pressed', 'false');
        } else {
          montre();
          b.setAttribute('aria-pressed', 'true');
        }
      });
      media.append(b);
    }
  }
  function dessineGrille() {
    rendus = 0;
    grille.replaceChildren();
    $('#vide').hidden = visibles.length > 0;
    suite();
  }
  function suite() {
    if (rendus >= visibles.length) return;
    const frag = document.createDocumentFragment();
    for (const f of visibles.slice(rendus, rendus + PAQUET)) frag.append(carte(f));
    rendus += PAQUET;
    grille.append(frag);
  }
  new IntersectionObserver(
    (e) => {
      if (e.some((x) => x.isIntersecting)) suite();
    },
    { rootMargin: '1200px' },
  ).observe($('#suite'));
  function rafraichit() {
    visibles = trie(filtre(fiches, etat), etat.tri);
    const n = visibles.length;
    const total = fiches.filter((f) => !f.nsfw || etat.nsfw).length;
    const nsfwVus = visibles.filter((f) => f.nsfw).length;
    resume.textContent =
      (n === total ? `${n} loops` : `${n} of ${total} loops shown`) +
      (visibles.some((f) => f.video)
        ? ` · ${taille(visibles.reduce((s, f) => s + (f.octets || 0), 0))} in web format (MP4, 720p)`
        : '') +
      (nsfwVus ? ` · ${nsfwVus} NSFW, original only` : '');
    dessineFiltres();
    dessineActifs();
    dessineGrille();
    dessineSelection();
  }
  function choisit(f, plage, oui) {
    if (plage) getSelection()?.removeAllRanges();
    if (plage && ancre != null) {
      const a = visibles.findIndex((x) => x.id === ancre),
        b = visibles.findIndex((x) => x.id === f.id);
      if (a >= 0 && b >= 0)
        for (const x of visibles.slice(Math.min(a, b), Math.max(a, b) + 1))
          oui ? choisis.add(x.id) : choisis.delete(x.id);
    }
    oui ? choisis.add(f.id) : choisis.delete(f.id);
    ancre = f.id;
    majCartes();
    dessineSelection();
  }
  function majCartes() {
    for (const li of grille.children) {
      const oui = choisis.has(li.dataset.id);
      li.classList.toggle('choisie', oui);
      const c = li.querySelector('.coche');
      if (c) c.checked = oui;
    }
  }
  const selection = () => [...choisis].map((id) => parId.get(id)).filter(Boolean);
  function dessineSelection() {
    const s = selection();
    $('#selection').hidden = !s.length;
    document.body.classList.toggle('avec-selection', s.length > 0);
    if (!s.length) return;
    const mp4 = s.filter((f) => f.video),
      orig = s.filter((f) => f.original);
    $('#sel-compte').textContent =
      `${s.length} selected · ${taille(mp4.reduce((t, f) => t + (f.octets || 0), 0)) || '0 MB'} MP4` +
      (mp4.length < s.length ? ` · ${s.length - mp4.length} original only` : '');
    for (const id of ['#dl-dossier', '#dl-zip', '#dl-un', '#liens-mp4'])
      $(id).disabled = !mp4.length || occupe;
    $('#dl-dossier').hidden = !('showDirectoryPicker' in window);
    $('#dl-zip').title =
      mp4.reduce((t, f) => t + (f.octets || 0), 0) > LIMITE_ZIP
        ? `Over ${taille(LIMITE_ZIP)}: use a folder or one by one`
        : 'One .zip file';
    $('#liste-originaux').disabled = !orig.length;
  }
  $('#tout').addEventListener('click', () => {
    for (const f of visibles) choisis.add(f.id);
    majCartes();
    dessineSelection();
  });
  $('#rien').addEventListener('click', () => {
    choisis.clear();
    majCartes();
    dessineSelection();
  });
  let occupe = false,
    arret = null;
  const enregistre = (blob, nom) => {
    const a = h('a', { href: URL.createObjectURL(blob), download: nom });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 6e4);
  };
  async function telechargeUn(f, bouton) {
    bouton.disabled = true;
    try {
      const r = await fetch(f.video);
      if (!r.ok) throw new Error(r.status);
      enregistre(await r.blob(), nomFichier(f.nom, 'mp4'));
    } catch {
      window.open(f.video, '_blank', 'noopener');
    } finally {
      bouton.disabled = false;
    }
  }
  const progres = (fait, total, octets, extra = '') => {
    $('#progres').hidden = false;
    $('#jauge').style.width = `${total ? Math.round((fait / total) * 100) : 0}%`;
    $('#progres-texte').textContent = `${fait} / ${total} · ${taille(octets) || '0 MB'}${extra}`;
  };
  async function lot(liste, fait) {
    occupe = true;
    dessineSelection();
    arret = new AbortController();
    let n = 0,
      octets = 0,
      rates = 0,
      i = 0;
    progres(0, liste.length, 0);
    $('#annule').hidden = false;
    const ouvrier = async () => {
      while (i < liste.length && !arret.signal.aborted) {
        const f = liste[i++];
        try {
          const r = await fait(f, arret.signal);
          octets += r || 0;
        } catch (e) {
          if (arret.signal.aborted) break;
          rates++;
          console.error(f.nom, e);
        }
        n++;
        progres(n, liste.length, octets, rates ? ` · ${rates} failed` : '');
      }
    };
    await Promise.all([ouvrier(), ouvrier(), ouvrier()]);
    const coupe = arret.signal.aborted;
    occupe = false;
    arret = null;
    dessineSelection();
    $('#annule').hidden = true;
    $('#progres-texte').textContent = coupe
      ? 'Cancelled.'
      : `Done: ${n - rates} files · ${taille(octets) || '0 MB'}${rates ? ` · ${rates} failed` : ''}`;
    setTimeout(() => {
      if (!occupe) $('#progres').hidden = true;
    }, 6e3);
    return !coupe;
  }
  $('#annule').addEventListener('click', () => arret?.abort());
  $('#dl-dossier').addEventListener('click', async () => {
    let dossier;
    try {
      dossier = await window.showDirectoryPicker({ id: 'after-tv-loops', mode: 'readwrite' });
    } catch {
      return;
    }
    const pris = new Set(),
      liste = selection().filter((f) => f.video);
    const noms = new Map(liste.map((f) => [f.id, nomFichier(f.nom, 'mp4', pris)]));
    let deja = 0;
    await lot(liste, async (f, signal) => {
      const nom = noms.get(f.id);
      try {
        await dossier.getFileHandle(nom);
        deja++;
        return 0;
      } catch {}
      const r = await fetch(f.video, { signal });
      if (!r.ok) throw new Error(r.status);
      const fh = await dossier.getFileHandle(nom, { create: true });
      const w = await fh.createWritable();
      await r.body.pipeTo(w, { signal });
      return f.octets || 0;
    });
    if (deja) $('#progres-texte').textContent += ` · ${deja} already in the folder`;
  });
  $('#dl-zip').addEventListener('click', async () => {
    const liste = selection().filter((f) => f.video);
    const poids = liste.reduce((t, f) => t + (f.octets || 0), 0);
    if (poids > LIMITE_ZIP) {
      $('#progres').hidden = false;
      $('#jauge').style.width = '0';
      $('#progres-texte').textContent =
        `${taille(poids)} is too big for one ZIP in the browser (max ${taille(LIMITE_ZIP)}). Use “Download to a folder” or “One by one”.`;
      return;
    }
    const pris = new Set(),
      fichiers = [];
    const ok = await lot(liste, async (f, signal) => {
      const r = await fetch(f.video, { signal });
      if (!r.ok) throw new Error(r.status);
      const data = new Uint8Array(await r.arrayBuffer());
      fichiers.push({ nom: nomFichier(f.nom, 'mp4', pris), data });
      return data.length;
    });
    if (ok && fichiers.length)
      enregistre(
        new Blob(zip(fichiers), { type: 'application/zip' }),
        `after-tv-loops-${fichiers.length}.zip`,
      );
  });
  $('#dl-un').addEventListener('click', async () => {
    const pris = new Set();
    await lot(
      selection().filter((f) => f.video),
      async (f, signal) => {
        const r = await fetch(f.video, { signal });
        if (!r.ok) throw new Error(r.status);
        const b = await r.blob();
        enregistre(b, nomFichier(f.nom, 'mp4', pris));
        await new Promise((ok) => setTimeout(ok, 400));
        return b.size;
      },
    );
  });
  const copie = async (texte, bouton, ok) => {
    const avant = bouton.textContent;
    try {
      await navigator.clipboard.writeText(texte);
      bouton.textContent = ok;
    } catch {
      enregistre(new Blob([texte], { type: 'text/plain' }), 'after-tv-links.txt');
      bouton.textContent = 'Saved as .txt';
    }
    setTimeout(() => {
      bouton.textContent = avant;
    }, 2e3);
  };
  $('#liens-mp4').addEventListener('click', (e) =>
    copie(
      selection()
        .filter((f) => f.video)
        .map((f) => f.video)
        .join('\n') + '\n',
      e.currentTarget,
      'Copied',
    ),
  );
  $('#liste-originaux').addEventListener('click', () => {
    const s = selection().filter((f) => f.original);
    enregistre(
      new Blob([s.map((f) => lienOriginal(f.original)).join('\n') + '\n'], { type: 'text/plain' }),
      `after-tv-originals-${s.length}.txt`,
    );
  });
  let attente = null;
  $('#q').addEventListener('input', (e) => {
    clearTimeout(attente);
    attente = setTimeout(() => {
      etat.q = e.target.value;
      rafraichit();
    }, 120);
  });
  $('#tri').addEventListener('change', (e) => {
    etat.tri = e.target.value;
    rafraichit();
  });
  const nsfw = $('#nsfw');
  nsfw.addEventListener('click', async () => {
    const oui = nsfw.getAttribute('aria-pressed') !== 'true';
    if (oui) {
      const d = $('#age');
      if (typeof d.showModal === 'function') {
        d.returnValue = '';
        d.showModal();
        await new Promise((ok) => d.addEventListener('close', ok, { once: true }));
        if (d.returnValue !== 'oui') return;
      } else if (!confirm('Adult content: nudity, sex and violence. Are you 18 or older?')) return;
    } else {
      for (const f of fiches) if (f.nsfw) choisis.delete(f.id);
    }
    etat.nsfw = oui;
    nsfw.setAttribute('aria-pressed', String(oui));
    rafraichit();
  });
  if (!(biblio.nsfw || []).length) nsfw.hidden = true;
  const ouvre = $('#ouvre-filtres');
  ouvre.addEventListener('click', () => {
    const oui = !document.body.classList.contains('filtres-ouverts');
    document.body.classList.toggle('filtres-ouverts', oui);
    ouvre.setAttribute('aria-expanded', String(oui));
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !/input|select|textarea/i.test(document.activeElement?.tagName)) {
      e.preventDefault();
      $('#q').focus();
    }
  });
  rafraichit();
}
export {
  LIMITE_ZIP,
  MOODS,
  ORDRE,
  OUVERTS,
  SECTIONS,
  compte,
  crc32,
  duree,
  fiche,
  filtre,
  garde,
  lienOriginal,
  nomFichier,
  taille,
  trie,
  zip,
};
