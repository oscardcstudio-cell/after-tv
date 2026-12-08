import collections
import itertools
import numpy as np
PAS = 128
LISSE = 4
GRAVE = (35.0, 110.0)
AU_DESSUS = (130.0, 260.0)
ATTAQUE = ((120.0, 250.0), (250.0, 600.0), (1000.0, 5000.0))
REGARD_S = 0.1
DOMINE_MIN_S = 0.05
CONFIRME_S = 0.009
FOND_S = 0.12
FORT_S = 2.0
SOUS_PIC_DB = 3.0
REGARD_MAX_S = 0.02
REPOS_S = 0.12
SOUS_KICKS_DB = 4.0
MEMOIRE_S = 3.0
PLANCHER_DB = -80.0
FUITE_DB = 50.0
BORNES = ((-20, 10), (0, 25), (-20, 10), (0, 1), (-5, 30), (-5, 30), (-5, 30))
MU = np.array([-3.0, 6.0, -9.0, 0.6, 7.0, 5.0, 4.0])
SD = np.array([5.0, 5.0, 6.0, 0.35, 7.0, 7.0, 7.0])
PAIRES = list(itertools.combinations_with_replacement(range(7), 2))
POIDS = np.array([0.2283, 0.5746, -0.2508, 0.5269, 0.2187, 0.1667, 0.2309, -0.0449, 0.0576, -0.047, 0.2724, -0.0151, 0.1033, 0.0806, -0.0682, -0.1339, 0.5353, -0.0724, -0.0239, -0.0028, -0.0412, -0.2614, -0.1436, -0.2023, -0.0236, 0.5654, 0.2527, 0.1951, 0.2873, 0.057, -0.0936, -0.0192, 0.0029, -0.1057, 0.0408])
BIAIS = -3.4135
SEUIL = -1.75
SEUIL = -1.7
SUR_DE_SOI = 1.0

def _butter_bande(lo: float, hi: float, fs: float, n: int=2):
    w = 4.0 * np.tan(np.pi * np.array([lo, hi]) / fs)
    bw, wo = (w[1] - w[0], np.sqrt(w[0] * w[1]))
    pl = -np.exp(1j * np.pi * np.arange(-n + 1, n, 2) / (2 * n)) * bw / 2
    racine = np.sqrt(pl ** 2 - wo ** 2 + 0j)
    p = np.concatenate([pl + racine, pl - racine])
    pz = (4.0 + p) / (4.0 - p)
    zz = np.concatenate([np.ones(n), -np.ones(n)])
    k = bw ** n * np.real(4.0 ** n / np.prod(4.0 - p))
    return (zz, pz, k)

def reponse_impulsionnelle(lo: float, hi: float, fs: float, n_fft: int=1 << 17) -> np.ndarray:
    z, p, k = _butter_bande(lo, hi, fs)
    e = np.exp(1j * np.pi * np.arange(n_fft // 2 + 1) / (n_fft // 2))
    h = np.fft.irfft(k * np.prod(e[:, None] - z, axis=1) / np.prod(e[:, None] - p, axis=1), n_fft)
    reste = np.cumsum(h[::-1] ** 2)[::-1]
    return h[:max(1, int(np.argmax(reste < 1e-12 * reste[0])))]

class _Filtres:

    def __init__(self, bandes, fs: float):
        self.h = [reponse_impulsionnelle(lo, hi, fs) for lo, hi in bandes]
        self.L = max((len(h) for h in self.h))
        self._H = {}
        self.remet()

    def remet(self) -> None:
        self._queue = np.zeros((len(self.h), self.L - 1))

    def filtre(self, x: np.ndarray) -> np.ndarray:
        n = len(x)
        nf = 1 << int(np.ceil(np.log2(n + self.L - 1)))
        if nf not in self._H:
            self._H[nf] = np.array([np.fft.rfft(h, nf) for h in self.h])
        y = np.fft.irfft(np.fft.rfft(x, nf)[None, :] * self._H[nf], nf, axis=1)[:, :n + self.L - 1]
        y[:, :self.L - 1] += self._queue
        self._queue = y[:, n:n + self.L - 1].copy()
        return y[:, :n]

def traits(pic_p95, montee, au_dessus, domine, m1, m2, m3) -> np.ndarray:
    f = np.array([pic_p95, montee, au_dessus, domine, m1, m2, m3], dtype=float)
    f = np.array([min(max(v, a), b) for v, (a, b) in zip(f, BORNES)])
    z = (f - MU) / SD
    return np.concatenate([z, [z[i] * z[j] for i, j in PAIRES]])

class KickLibre:

    def __init__(self, sr: int=44100, seuil: float=SEUIL, repos_s: float=REPOS_S, sous_kicks_db: float=SOUS_KICKS_DB, poids=None, biais=None):
        self.sr = sr
        self.seuil, self.repos_s, self.sous_kicks_db = (seuil, repos_s, sous_kicks_db)
        self.poids = POIDS if poids is None else np.asarray(poids, dtype=float)
        self.biais = BIAIS if biais is None else float(biais)
        self.releve = None
        bandes = (GRAVE, AU_DESSUS) + ATTAQUE
        self._filtres = _Filtres(bandes, sr)
        self._nb = len(bandes)
        ips = sr / PAS
        self._dt = PAS / sr
        self._M = int(round(REGARD_S * ips))
        self._M_min = int(round(DOMINE_MIN_S * ips))
        self._C = max(1, int(round(CONFIRME_S * ips)))
        self._fond = int(round(FOND_S * ips))
        self._fort = int(round(FORT_S * ips))
        self._regard_max = int(REGARD_MAX_S * ips)
        court = self._M + self._C + 30
        self._g = collections.deque(maxlen=self._fort + self._C + 2)
        self._b = [collections.deque(maxlen=court) for _ in range(len(bandes) - 1)]
        self.niveau_db = PLANCHER_DB
        self._remet(0.0)

    def _remet(self, t0: float) -> None:
        self._filtres.remet()
        self._queue = [np.zeros(LISSE - 1) for _ in range(self._nb)]
        self._buf = np.zeros(0, dtype=np.float64)
        self._t = t0
        self._n = 0
        self._g.clear()
        for d in self._b:
            d.clear()
        self._p95 = None
        self._dernier = -1000000000.0
        self._kicks = collections.deque(maxlen=8)

    def pousse(self, bloc, t0: float) -> list[float]:
        bloc = np.asarray(bloc, dtype=np.float64)
        if bloc.ndim > 1:
            bloc = bloc.mean(axis=1)
        attendu = self._t + len(self._buf) / self.sr
        if self._n == 0 and (not len(self._buf)):
            self._t = t0
        elif abs(t0 - attendu) > 0.05:
            self._remet(t0)
        self._buf = np.concatenate([self._buf, bloc.reshape(-1)])
        n = len(self._buf) // PAS
        if n == 0:
            return []
        seg = self._buf[:n * PAS]
        db = []
        for k, y in enumerate(self._filtres.filtre(seg)):
            e = np.concatenate([self._queue[k], (y.reshape(n, PAS) ** 2).mean(axis=1)])
            self._queue[k] = e[-(LISSE - 1):]
            lisse = np.convolve(e, np.ones(LISSE) / LISSE, mode='valid')
            db.append(10.0 * np.log10(lisse + 1e-12))
        t_debut = self._t
        self._buf = self._buf[n * PAS:]
        self._t += n * PAS / self.sr
        kicks = []
        for i in range(n):
            self._g.append(float(db[0][i]))
            for k, d in enumerate(self._b):
                d.append(float(db[k + 1][i]))
            self._n += 1
            if self._n % 16 == 0 and len(self._g) > 100:
                g = np.fromiter(self._g, float)[-self._fort:]
                self._p95 = float(np.percentile(g[::4], 95))
            k = self._juge(t_debut + (i + 1) * self._dt)
            if k is not None:
                kicks.append(k)
        self.niveau_db = max(PLANCHER_DB, self._g[-1])
        return kicks

    def _juge(self, t_fin: float) -> float | None:
        M, C = (self._M, self._C)
        g = self._g
        if self._p95 is None or len(g) < M + C + 1 or len(self._b[0]) < M + C + 1:
            return None
        L = len(g)
        j = L - 1 - C
        pic = g[j]
        for q in range(j + 1, L):
            if g[q] > pic:
                return None
        domine = 0
        for q in range(j - 1, j - M - 1, -1):
            if g[q] > pic:
                break
            domine += 1
        if domine < self._M_min or pic < PLANCHER_DB + 20:
            return None
        fond = float(np.median([g[q] for q in range(max(0, j - self._fond), j - 1)]))
        lb = len(self._b[0])
        jb = lb - 1 - C
        au_dessus = self._b[0][jb] - pic
        k = j
        while k > j - M and g[k - 1] >= pic - SOUS_PIC_DB:
            k -= 1
        a = k + 1 - L + lb
        mont = []
        for d, lag in zip(self._b[1:], (0, 5, 5)):
            c = a - lag
            haut = max((d[q] for q in range(c - 4, min(c + 3, lb))))
            bas = max(min((d[q] for q in range(c - 25, c - 5))), pic - FUITE_DB)
            mont.append(haut - bas)
        t = t_fin - min(L - 1 - k, self._regard_max) * self._dt
        brut = (pic - self._p95, pic - fond, au_dessus, min(domine * self._dt, REGARD_S) / REGARD_S, *mont)
        if self.releve is not None:
            self.releve.append((t, pic, *brut))
        score = float(traits(*brut) @ self.poids) + self.biais
        if score < self.seuil:
            return None
        if t - self._dernier < self.repos_s:
            return None
        while self._kicks and t - self._kicks[0][0] > MEMOIRE_S:
            self._kicks.popleft()
        if self._kicks:
            tailles = [p for _, p in self._kicks]
            taille = float(np.median(tailles)) if len(tailles) >= 4 else max(tailles)
            if pic < taille - self.sous_kicks_db and score < self.seuil + SUR_DE_SOI:
                return None
        self._kicks.append((t, pic))
        self._dernier = t
        return t
