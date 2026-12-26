# Résume les dix dernières secondes de son (volume, tendance, brillance), les compare aux lectures passées et nomme le moment : relance, plein, allégé ou montée. Importé par l'écoute de la page.
import collections
import numpy as np
FENETRE_S = 10.0
PAS_S = 5.0
TRAME = 2048
HISTORIQUE = 12
LECTURES_MIN = 6
GABARIT_FENETRE_S = 20.0
GABARIT_PAS_S = 5.0
GABARIT_COUPS_MIN = 8
GABARIT_CLASSES = ('caisse', 'charleston')

def moment_de(section: str | None, zl: float, zt: float, zb: float) -> str | None:
    if section == 'drop':
        return 'relance' if zt >= 1.0 else 'plein' if zl >= 0.5 else 'allégé' if zl <= -0.5 else 'drop'
    if section == 'break':
        return 'montée' if zt >= 0.5 and zb >= 0.5 else 'break'
    return None

class BufferSon:

    def __init__(self, sr: int=44100):
        self.sr = int(sr)
        self._reste = np.zeros(0, dtype=np.float32)
        self._t_reste = 0.0
        self._trames: collections.deque = collections.deque(maxlen=int(FENETRE_S * self.sr / TRAME) + 2)
        self._freqs = np.fft.rfftfreq(TRAME, 1.0 / self.sr)
        self._fenetre = np.hanning(TRAME).astype(np.float32)
        self._hist: collections.deque = collections.deque(maxlen=HISTORIQUE)
        self._derniere_lecture: float | None = None
        self.metriques: dict | None = None
        self.moment: str | None = None
        self.moment_z: dict | None = None
        self.gabarits: dict | None = None
        self._gabarits_neufs = False
        self._coups = {c: collections.deque() for c in GABARIT_CLASSES}
        self._t_fin: float | None = None
        self._t_gabarits: float | None = None

    def push(self, x, t0: float) -> None:
        x = np.asarray(x, dtype=np.float32).reshape(-1)
        if not len(self._reste):
            self._t_reste = float(t0)
        y = np.concatenate([self._reste, x])
        n = len(y) // TRAME
        for i in range(n):
            tr = y[i * TRAME:(i + 1) * TRAME]
            rms = float(np.sqrt(np.mean(tr * tr)))
            spectre = np.abs(np.fft.rfft(tr * self._fenetre))
            somme = float(spectre.sum())
            centroide = float((self._freqs * spectre).sum() / somme) if somme > 1e-09 else 0.0
            self._trames.append((self._t_reste + (i + 1) * TRAME / self.sr, rms, centroide))
        self._reste = y[n * TRAME:]
        self._t_reste += n * TRAME / self.sr
        self._t_fin = float(t0) + len(x) / self.sr
        if self._t_gabarits is None or self._t_fin < self._t_gabarits:
            self._t_gabarits = self._t_fin
            for c, q in self._coups.items():
                self._coups[c] = collections.deque((e for e in q if e[0] <= self._t_fin + 1.0))
        elif self._t_fin - self._t_gabarits >= GABARIT_PAS_S:
            self._t_gabarits = self._t_fin
            self._calcule_gabarits(self._t_fin)

    def coups(self, empreintes: dict) -> None:
        for c, liste in (empreintes or {}).items():
            if c in self._coups:
                self._coups[c].extend(((float(t), np.asarray(u, dtype=float)) for t, u in liste))

    def _calcule_gabarits(self, maintenant: float) -> None:
        out = {}
        for c, q in self._coups.items():
            while q and q[0][0] < maintenant - GABARIT_FENETRE_S:
                q.popleft()
            vus = [u for t, u in q if t <= maintenant]
            if len(vus) >= GABARIT_COUPS_MIN:
                m = np.mean(vus, axis=0)
                n = float(np.linalg.norm(m))
                if n > 1e-09:
                    out[c] = m / n
        if out:
            self.gabarits = out
            self._gabarits_neufs = True

    def gabarits_neufs(self) -> dict | None:
        if not self._gabarits_neufs:
            return None
        self._gabarits_neufs = False
        return self.gabarits

    def lire(self, maintenant: float, section: str | None) -> str | None:
        if self._derniere_lecture is not None and maintenant - self._derniere_lecture < PAS_S:
            return self.moment
        trames = [tr for tr in self._trames if maintenant - tr[0] <= FENETRE_S]
        if len(trames) < 8:
            return self.moment
        self._derniere_lecture = maintenant
        rms = np.array([tr[1] for tr in trames])
        if float(rms.max()) < 0.0001:
            return self.moment
        t = np.linspace(0, 1, len(rms))
        lu = {'loudness_db': float(20 * np.log10(rms.mean() + 1e-09)), 'tendance': float(np.polyfit(t, rms / (rms.mean() + 1e-09), 1)[0]), 'brillance_hz': float(np.mean([tr[2] for tr in trames]))}
        self.metriques = {k: round(v, 3) for k, v in lu.items()}
        hist = list(self._hist)
        self._hist.append(lu)
        if len(hist) < LECTURES_MIN:
            return self.moment

        def z(k):
            v = np.array([h[k] for h in hist])
            return float((lu[k] - v.mean()) / (v.std() + 1e-09))
        zl, zt, zb = (z('loudness_db'), z('tendance'), z('brillance_hz'))
        self.moment = moment_de(section, zl, zt, zb)
        self.moment_z = {'force': round(zl, 1), 'tendance': round(zt, 1), 'brillance': round(zb, 1)}
        return self.moment

def gabarits_de(x, sr: int, coups: dict, t0: float=0.0, tol: float=0.03) -> dict:
    import kick_libre as kl
    x = np.asarray(x, dtype=np.float64).reshape(-1)
    ecoute = kl._Ecoute(sr)
    dets = {}
    for c, cls in (('caisse', kl.CaisseLibre), ('charleston', kl.CharlestonLibre)):
        if coups.get(c) is not None and len(coups[c]):
            d = cls(sr, ecoute=ecoute, seuil=-np.inf, anti_kick=False)
            d.releve_empreintes = []
            dets[c] = d
    if not dets:
        return {}
    bloc = 512
    for i in range(0, len(x) - bloc + 1, bloc):
        db = ecoute.pousse(x[i:i + bloc], t0 + i / sr)
        for d in dets.values():
            d.juge(db)
    out = {}
    for c, d in dets.items():
        cand = d.releve_empreintes
        if not cand:
            continue
        tc = np.array([t for t, _u in cand])
        pris = []
        for t in coups[c]:
            j = int(np.argmin(np.abs(tc - t)))
            if abs(tc[j] - t) <= tol:
                pris.append(cand[j][1])
        if len(pris) >= GABARIT_COUPS_MIN:
            m = np.mean(pris, axis=0)
            n = float(np.linalg.norm(m))
            if n > 1e-09:
                out[c] = m / n
    return out
