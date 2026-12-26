# Repère la grosse caisse dans des blocs audio sans grille de tempo, par un score pondéré sur l'attaque et les bandes de fréquence, et rend les instants. Importé par l'écoute de la page.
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
ATTAQUE_DB = 8.0
AVANCE_S = 0.014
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

    def __init__(self, sr: int=44100, seuil: float=SEUIL, repos_s: float=REPOS_S, sous_kicks_db: float=SOUS_KICKS_DB, poids=None, biais=None, attaque: bool=True):
        self.sr = sr
        self.attaque = attaque
        self.seuil, self.repos_s, self.sous_kicks_db = (seuil, repos_s, sous_kicks_db)
        self.poids = POIDS if poids is None else np.asarray(poids, dtype=float)
        self.biais = BIAIS if biais is None else float(biais)
        self.releve = None
        bandes = (GRAVE, AU_DESSUS) + ATTAQUE
        self._filtres = _Filtres(bandes, sr)
        self._horloge = Horloge()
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
        else:
            d = self._horloge.ecart(t0, attendu, len(bloc), self.sr)
            if d is None:
                self._remet(t0)
            else:
                self._t += d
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
        if not self.attaque:
            return t
        ka = j
        while ka > j - M and g[ka - 1] >= pic - ATTAQUE_DB:
            ka -= 1
        return t_fin - (L - 1 - ka) * self._dt - AVANCE_S
GRAVE_F = (35.0, 110.0)
CORPS = (150.0, 300.0)
MEDIUM = (1000.0, 4000.0)
AIGU = (5500.0, 8000.0)
BANDES_FRAPPE = (GRAVE_F, CORPS, MEDIUM, AIGU)
IG, IC, IM, IA = range(4)
AVANT_IMG = 9
APRES_IMG = 3
COLLE_KICK_S = 0.04
MONTEE_GRAVE_DB = 9.0
MARGE_KICK_DB = 6.0
FUITE_DEFAUT_DB = 0.0
FENETRE_FFT = 512
REPOS_FRAPPE_S = 0.05
MONTEE_MIN_DB = 3.0
SOUS_REF_DB = 50.0
PLAGE_DB = 60.0
NB_TRAITS = 11
CACHES = 16
BORNES_F = ((0, 40), (-40, 10), (-30, 5), (-30, 0), (0, 60), (-60, 40), (-10, 40), (-30, 30), (-10, 60), (-30, 0), (-30, 40))
MU_F = np.array([8.0, -3.0, -2.0, -20.0, 15.0, -15.0, 4.0, 0.0, 15.0, -6.0, 5.0])
SD_F = np.array([6.0, 6.0, 3.0, 7.0, 12.0, 15.0, 6.0, 10.0, 15.0, 5.0, 10.0])
RESEAUX = {'caisse': [[[0.494, 0.4181, -0.1768, -0.4651, 0.1418, 0.0013, 0.4437, 0.2323, -0.0282, 0.1114, 0.3502, -0.1215, -0.3726, -0.0102, -0.1881, -0.146], [-0.3405, -0.0404, 0.3206, 0.3583, -0.331, 0.1407, -0.3998, 0.0642, -0.0629, 0.1803, 0.7844, -0.1601, -0.5022, 0.8087, -0.9818, 0.4388], [-0.8725, 0.1013, 0.9363, 0.1665, 0.1484, -0.0876, 0.2061, 0.3102, 0.0044, -0.0458, 0.8919, 0.0107, 0.257, 0.114, 0.1223, 0.701], [-0.0918, 0.6636, 0.5015, 0.0568, 0.0635, 0.0069, 0.4492, -0.1964, 0.1058, -0.3501, -0.8482, 0.0333, -0.0726, -0.1209, 0.5521, -0.474], [-0.1263, -0.0752, 0.2813, -0.9322, -0.0459, -0.3658, 0.3639, 0.0719, 0.9379, -0.0974, 0.4446, -0.4243, -0.4468, 0.0411, -0.2402, 0.2175], [-0.2307, -0.183, -0.2, -0.9817, 0.2869, 0.9747, 0.2374, 0.0702, -0.4149, 0.1672, 0.0233, 0.5315, 0.9746, 0.0388, 0.4358, -0.0142], [0.0538, -0.2571, -0.0234, 0.1918, -0.3029, 0.0993, -0.1773, -0.1297, -0.0019, -1.1829, 0.2537, 0.1593, -0.2161, -0.6261, -0.1991, 0.316], [-1.1882, 0.0676, 0.2478, -0.4348, 2.5049, 0.715, -0.1892, 1.2172, 0.2888, 0.5722, 0.7069, -0.7253, 1.4009, -0.4794, -0.5857, 0.6388], [-0.0205, -1.2479, 0.2812, -0.4159, 0.1478, -0.0209, -1.419, 0.2014, 0.9237, 0.3692, -0.4798, -0.8363, -0.3764, 0.4909, 0.2897, -0.0081], [0.9244, 0.0575, 0.2142, -0.0368, -0.6017, 0.3228, 0.1994, -0.3423, -0.1998, 0.4574, 0.5515, 0.4265, 0.2211, -0.1614, 0.3234, -0.1294], [0.0009, 0.0241, -0.3261, -0.2368, -0.1156, 0.0583, 0.2683, 0.0086, 0.0272, -0.0421, 0.0493, 0.0181, -0.1467, -0.0232, -0.1061, 0.3479]], [-0.521, -1.2338, -0.1061, 1.0879, -0.843, -0.3697, -0.0948, 0.5461, 0.4998, 0.4643, 0.1088, 0.3201, -1.2945, 1.1109, 1.7749, -0.842], [[0.28, -0.187, -0.3385, 0.1341, 0.0202, -0.2944, -0.4151, 0.1748, -0.4914, -0.0166, 0.5962, 0.0347, -0.0637, -0.0368, -0.6027, -0.6485], [-0.0653, 0.2987, -0.1387, -0.0491, -0.2052, 0.1804, 0.1912, -0.22, 0.4911, -0.2097, 0.408, 0.5129, 0.3699, -0.0704, -0.1425, -0.237], [-0.9622, 0.4235, -0.4024, -0.1207, -0.3397, 0.7375, -0.3035, -0.1008, 0.0066, 0.2404, -0.072, 0.576, 0.199, 0.0518, -0.0782, 0.3642], [-0.3827, 0.253, -0.0752, -0.4733, 0.1319, -0.0046, -0.86, -0.4487, 0.4312, 0.0311, -0.1719, -0.0489, 0.0787, 0.0099, -0.4835, -0.756], [-0.4536, -0.2838, -0.6404, 0.1958, 1.2902, -0.5324, 0.2299, 0.1345, -0.5539, -0.2933, -0.9099, -0.9938, -0.0881, -0.0234, -0.8916, -0.1777], [-0.0278, -0.0682, -0.0277, 0.2778, -0.341, 0.1803, -1.4847, 0.0561, 0.1531, 0.1159, 0.3171, 0.1827, -0.0452, -0.0521, 0.3211, -0.9858], [-0.6923, -0.8688, -0.301, -0.1966, -0.2469, 0.0016, 0.3415, 0.9889, -0.6637, -0.1324, 0.7147, -0.3873, -0.954, -0.0244, -0.6436, -0.1879], [0.208, -0.0419, -0.9611, 0.3992, 0.0056, 0.2204, -0.1866, 0.0101, 0.2768, 0.2201, 1.038, 0.0335, -0.0985, 0.0303, -0.9599, -0.667], [0.5452, 0.3105, 0.0087, 0.4801, -0.185, 0.2284, 0.1285, -0.3473, 1.2805, 0.0902, 0.2496, 0.2652, 0.1884, 0.1227, 0.0952, -1.1566], [-0.0501, -0.5083, -0.1872, 0.1265, 0.3223, 0.1493, 1.3351, 0.2936, -0.8772, 0.2275, 0.2415, -0.3225, -0.136, 0.0936, 0.6504, -0.467], [0.505, -0.18, -0.5189, -0.2514, -0.3816, 0.1819, 0.3459, 0.1461, -0.291, -0.1146, -0.6377, -0.0151, -0.2566, 0.0236, 0.0925, 0.5258], [0.0772, -0.4298, 0.5596, 0.2044, -0.236, 0.5042, -0.6977, 0.533, -0.4119, 0.2241, 0.1741, 0.013, -0.314, 0.0376, -0.7293, -1.1472], [-0.239, -0.2708, -0.6013, -0.3911, 0.4183, 0.1604, -0.955, 0.1987, 0.0151, 0.1799, 0.0384, -0.2672, -0.3554, -0.0337, -0.2793, -0.4246], [-1.0302, -0.1565, 0.4544, -0.0058, -0.6554, 0.3452, -0.66, 0.036, -0.0986, 0.3482, 0.919, 0.4383, -0.0409, 0.133, 0.4312, -0.6229], [0.5575, 0.1877, -0.6159, 0.3206, -0.4501, 0.4689, -0.0424, -0.1393, 0.1637, 0.3446, 0.3605, 0.397, 0.4649, 0.0623, -0.1774, 0.3648], [0.3476, -0.1025, 0.0431, -0.4571, 0.0855, 0.3634, -0.4886, 0.0096, 0.747, -0.0038, 0.5619, 0.0551, -0.1646, 0.0581, 0.0481, 0.2248]], [-0.7221, -0.6154, 0.5716, -0.6979, 0.4664, -0.3373, 0.7473, 0.4723, -0.4962, -0.0997, -0.5114, -0.5818, -0.517, -0.1222, 0.2111, 1.1094], [2.7095, 1.4375, -2.1281, 1.3387, -1.9434, 1.8855, -4.1672, -1.4872, 3.9523, 1.1843, 4.9306, 2.1749, 1.6922, 0.2692, -3.3758, -5.6972], -0.103], 'charleston': [[[0.3204, -0.1185, 0.6844, -1.0378, -0.0404, 0.3903, -0.1804, 0.0508, 0.0472, -0.5093, -1.3169, 0.0364, -0.4371, 0.2736, -0.3245, -0.1374], [-0.0581, -0.6702, 0.4117, 0.7052, 0.1621, 0.2659, -0.4954, 0.327, 0.5946, -0.1055, -0.6156, 0.2643, 0.1242, 0.2965, 0.1323, 0.0496], [-0.029, -0.0247, 0.6044, -0.0714, 0.0175, -0.1202, -0.0344, 0.2282, 0.1223, -0.0695, -0.0763, 0.2933, -0.0246, -0.0772, -0.0643, 0.0547], [0.8145, 0.2719, 0.359, 0.0616, 0.1298, -0.7606, -0.0549, -0.1513, -0.0763, 0.177, -0.2167, -0.1215, 0.2382, -0.0044, -0.0466, -0.0187], [0.1011, -0.9781, -0.1432, 0.1303, 2.2271, -0.1305, -0.3847, 0.4288, -0.5766, 1.0867, -0.0165, -0.3701, -0.482, 0.188, 0.2473, 0.0894], [0.0762, 0.4302, -0.3986, -0.8551, -0.1806, 0.1994, -0.0119, -0.0185, 0.2287, 0.6259, 0.006, 0.7487, 0.0261, -0.1338, -1.3386, 1.4931], [-0.0687, 0.2422, -0.7133, 0.0258, 0.0687, -0.0203, 0.1168, -0.039, 0.0932, 0.1852, 0.0987, -0.0139, -0.8126, 1.8562, 0.0673, 0.0401], [-0.0095, 0.3782, 0.5764, -0.5044, 0.0807, -0.2083, 0.5351, 0.7417, 0.8543, 0.6422, 0.1976, -2.1452, 0.2057, -1.4643, 0.363, -0.2774], [0.1405, -1.9923, -0.0351, 0.8459, -0.1154, -0.0741, 0.0407, -0.0697, 0.3702, -0.2013, -0.6873, 0.5026, 0.006, 1.186, -0.5923, -0.0766], [0.2924, -0.0438, -0.0484, -0.1085, -0.1597, -0.1083, -0.1115, 0.5344, 0.3227, -0.153, 0.0705, -0.001, -0.1208, 0.1275, 0.0988, -0.1694], [-0.038, -0.3032, 0.2091, -0.0115, 0.21, 0.1867, -0.0406, -0.0436, 0.2059, -0.1229, -0.0739, -0.1338, 0.0881, 0.3865, 0.9618, -0.0645]], [-0.678, -1.3487, -2.2774, 0.5109, -0.2872, 1.0063, 0.1875, 0.7978, -0.6576, 0.7673, -1.767, -0.9577, -0.504, -0.1547, 0.4908, -0.5467], [[0.1191, -0.0591, -0.8842, 0.4434, -0.3936, -0.0051, 0.004, -0.5617, -0.4267, 0.4021, -0.1098, 1.0178, 0.0333, 0.5728, 0.6357, 0.2898], [0.5218, 1.3344, -0.6633, 0.1109, -0.1535, -0.7674, 0.4986, -0.1188, -0.32, 0.5283, -0.6141, 0.4461, 0.5978, -0.1211, -0.4919, 0.2309], [0.4979, 0.0637, -0.2479, 0.3747, -0.4119, -0.8411, -0.0549, -0.0373, 0.405, 0.7799, 0.1294, 0.471, -0.3495, -0.3322, -0.5178, -0.3234], [0.715, 0.5957, 1.051, 0.6921, 0.7969, -0.8233, 0.8855, -1.3213, 0.6296, 1.0081, -0.0868, 0.9524, -1.0597, -0.2704, -0.9122, 0.3298], [-1.6194, 0.277, -0.8613, 0.7789, 0.7826, -0.5507, -0.5234, 0.6871, -0.1588, -0.1353, 0.331, -0.2839, 0.4619, -0.2976, -0.1145, -0.3431], [-0.076, 0.8385, -0.5058, 0.177, 0.3085, -0.8947, 0.0155, -0.6149, -0.292, 0.6193, 0.2558, 0.4244, -0.1214, 0.3686, 0.5234, 0.0611], [-1.2198, -0.6593, -0.4875, 0.577, 0.5533, 0.3453, -0.5916, -0.6756, 0.1222, -1.0126, 2.2701, 0.2162, 0.8315, 0.5387, -0.4957, 0.3645], [-0.6236, -0.1549, 0.155, 0.4289, 0.1386, 1.1767, -0.2222, 0.6974, 0.3516, 0.1602, 0.0816, -0.5246, 0.0492, -0.1018, -1.2892, -1.7482], [0.9241, -1.3392, -0.0456, 0.939, 0.3093, 0.8869, -0.2054, -0.9483, 0.7099, -0.1453, -0.512, 0.1576, 0.6976, -0.6537, -0.2978, 1.0702], [0.8726, -0.708, -0.5416, -0.5147, 1.7391, 0.5747, -1.0835, -1.4918, 1.4744, 0.8729, 1.0062, -0.4665, 0.3563, -0.5013, -0.4681, 1.1328], [-0.1468, -1.4443, 0.5508, -1.3602, -0.1136, -0.0135, 0.6822, -0.9032, 0.5215, -0.4718, -0.4288, -0.3752, 0.2032, -0.4347, 0.1076, 0.8551], [0.8252, 1.3102, 0.7853, 0.277, 0.1723, 0.2601, 0.5995, -0.9145, -1.0109, -0.0695, 0.362, -0.4094, 0.4808, -0.7478, -0.345, -0.9158], [-1.4521, 0.1592, 0.4205, -0.421, 0.3475, 0.5013, 1.0737, 0.7696, 0.3414, -0.9647, 0.8497, 0.4073, -0.2393, -0.4245, 0.8989, -0.0633], [-0.586, -0.8383, 0.3139, -1.3009, 0.6059, 0.3789, -0.0838, -0.6795, -0.2045, -1.2074, 0.1056, -0.488, 1.5634, -0.2226, 1.141, 0.1804], [1.0666, 0.713, 0.2518, -0.5494, -0.1868, 0.1621, 0.1994, -0.4524, -0.1391, -0.6895, -0.3092, -0.4105, 0.1985, -0.818, 0.9528, -0.1786], [-0.3196, -0.0228, 0.4043, -1.9865, 0.3753, 0.5582, 1.2971, -0.2647, 0.5318, 0.0247, -0.2417, 0.0277, 1.4896, 0.5247, -0.3388, 0.3283]], [-1.5999, -1.3658, 0.4894, 0.2874, -0.4995, 0.1798, 0.191, -0.1706, -0.3768, 0.6437, -0.6301, -0.8545, 0.3362, -0.2665, -0.0572, 0.5123], [6.2035, 4.3398, -2.8392, 2.3861, -2.7334, 2.8832, -3.2446, -3.1077, 3.1707, 3.5848, 4.4054, 2.9621, 2.968, 2.5819, 2.2908, -3.6588], -0.4221]}
REGLAGES = {'caisse': {'bande': IM, 'autre': IA, 'seuil': 0.0, 'marge_kick': 0.0, 'reseau': RESEAUX['caisse']}, 'charleston': {'bande': IA, 'autre': IM, 'seuil': 0.0, 'marge_kick': -6.0, 'reseau': RESEAUX['charleston']}}

def colle_au_kick(mont_g: float, ecart: float, fuite: float, marge: float=MARGE_KICK_DB) -> bool:
    return mont_g >= MONTEE_GRAVE_DB and ecart < fuite + marge

def traits_frappe(brut) -> np.ndarray:
    f = np.clip(np.asarray(brut, dtype=float), [a for a, _ in BORNES_F], [b for _, b in BORNES_F])
    return (f - MU_F) / SD_F

def score_frappe(z: np.ndarray, reseau) -> np.ndarray:
    W1, b1, W2, b2, w3, b3 = reseau
    return np.tanh(np.tanh(z @ W1 + b1) @ W2 + b2) @ w3 + b3

class Horloge:
    SUIT = 0.05
    OUBLI = 0.995
    GIGUE_MAX = 0.02
    TROU = 0.9

    def __init__(self):
        self.gigue = 0.0
        self.trous = 0

    def ecart(self, t0: float, attendu: float, n: int, sr: int):
        r = t0 - attendu
        tol = max(self.TROU * n / sr + 2.0 * self.gigue, 0.002)
        if r > tol or r < -max(tol, 0.05):
            self.trous += 1
            return None
        self.gigue = min(max(abs(r), self.gigue * self.OUBLI), self.GIGUE_MAX)
        return self.SUIT * r
_Horloge = Horloge

class _Ecoute:
    GARDE = 4096

    def __init__(self, sr: int):
        self.sr = sr
        self.pas = int(round(PAS * sr / 44100))
        self._filtres = _Filtres(BANDES_FRAPPE, sr)
        self._horloge = Horloge()
        self.remet(0.0)

    def remet(self, t0: float) -> None:
        self._filtres.remet()
        self._reste = np.zeros(0)
        self.t0 = t0
        self.n = 0
        self.brut = np.zeros(self.GARDE)
        self.fin_brut = 0
        self.sautes = 0

    def pousse(self, bloc, t0: float) -> np.ndarray:
        bloc = np.asarray(bloc, dtype=np.float64)
        if bloc.ndim > 1:
            bloc = bloc.mean(axis=1)
        bloc = bloc.reshape(-1)
        attendu = self.t0 + self.fin_brut / self.sr
        if self.fin_brut == 0:
            self.t0 = t0
        else:
            d = self._horloge.ecart(t0, attendu, len(bloc), self.sr)
            if d is None:
                sautes = self.sautes
                self.remet(t0)
                self.sautes = sautes + 1
            else:
                self.t0 += d
        self.brut = np.concatenate([self.brut, bloc])[-self.GARDE:]
        self.fin_brut += len(bloc)
        x = np.concatenate([self._reste, bloc])
        n = len(x) // self.pas
        if n == 0:
            self._reste = x
            return np.zeros((len(BANDES_FRAPPE), 0))
        y = self._filtres.filtre(x[:n * self.pas])
        self._reste = x[n * self.pas:]
        self.n += n
        e = (y.reshape(len(BANDES_FRAPPE), n, self.pas) ** 2).mean(axis=2)
        return 10.0 * np.log10(e + 1e-12)

    def extrait(self, debut: int, fin: int) -> np.ndarray:
        a = debut - (self.fin_brut - len(self.brut))
        b = fin - (self.fin_brut - len(self.brut))
        out = np.zeros(fin - debut)
        lo, hi = (max(a, 0), min(b, len(self.brut)))
        if hi > lo:
            out[lo - a:hi - a] = self.brut[lo:hi]
        return out
EMPREINTE_BANDES = 16
EMPREINTE_BAS_HZ = 150.0
FONDU_S = 2.0
GABARIT = {'caisse': {'poids': 6.0, 'ref': 0.7, 'spectre': 1.0}, 'charleston': {'poids': 2.0, 'ref': 0.3, 'spectre': 0.5}}

def bandes_empreinte(freqs: np.ndarray, sr: int) -> np.ndarray:
    bords = np.geomspace(EMPREINTE_BAS_HZ, 0.45 * sr, EMPREINTE_BANDES + 1)
    b = np.digitize(freqs, bords) - 1
    b[(b < 0) | (b >= EMPREINTE_BANDES)] = -1
    return b

def bandes_du_nouveau(P1: np.ndarray, P2: np.ndarray, bandes: np.ndarray) -> np.ndarray:
    d = np.maximum(P2 - P1, 0.0)
    ok = bandes >= 0
    return np.bincount(bandes[ok], weights=d[ok], minlength=EMPREINTE_BANDES)

def _unitaire(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else v * 0.0

def empreinte(d_bandes: np.ndarray, brut, part_spectre: float) -> np.ndarray:
    d = np.asarray(d_bandes, dtype=float)
    e = 10.0 * np.log10(d + 1e-06 * float(d.max()) + 1e-30)
    s = _unitaire(e - e.mean())
    z = _unitaire(traits_frappe(brut))
    return _unitaire(np.concatenate([part_spectre * s, (1.0 - part_spectre) * z]))

def gabarit_valide(g) -> np.ndarray | None:
    if g is None:
        return None
    g = np.asarray(g, dtype=float).reshape(-1)
    if len(g) != EMPREINTE_BANDES + NB_TRAITS or not np.all(np.isfinite(g)) or np.linalg.norm(g) < 1e-06:
        return None
    return _unitaire(g)

class _FrappeLibre:
    classe = ''

    def __init__(self, sr: int=44100, ecoute: _Ecoute | None=None, seuil: float | None=None, reseau=None, anti_kick: bool=True):
        r = REGLAGES[self.classe]
        self.sr = sr
        self.bande, self.autre = (r['bande'], r['autre'])
        self.seuil = r['seuil'] if seuil is None else seuil
        reseau = r['reseau'] if reseau is None else reseau
        self.reseau = None if reseau is None else [np.asarray(a, dtype=float) for a in reseau]
        self.anti_kick = anti_kick
        self.marge_kick = r['marge_kick']
        self.releve = None
        self.gabarit = None
        self._gabarit_avant = None
        self._fondu_t = -1000000000.0
        g = GABARIT[self.classe]
        self._poids_gabarit, self._ref_gabarit, self._part_spectre = (g['poids'], g['ref'], g['spectre'])
        self.empreintes = collections.deque(maxlen=256)
        self.releve_empreintes = None
        self._propre = ecoute is None
        self.ecoute = _Ecoute(sr) if ecoute is None else ecoute
        self._pas = self.ecoute.pas
        self._dt = self._pas / sr
        self._fort = int(round(FORT_S / self._dt))
        self._nfft = int(round(FENETRE_FFT * sr / 44100))
        self._colle = int(np.ceil(COLLE_KICK_S / self._dt))
        f = np.fft.rfftfreq(self._nfft, 1.0 / sr)
        lo, hi = BANDES_FRAPPE[self.bande]
        self._bins = (f >= lo) & (f <= min(hi, 0.45 * sr))
        self._bandes_emp = bandes_empreinte(f, sr)
        self._hann = np.hanning(self._nfft)
        self._remet()

    def apprendre(self, gabarit: np.ndarray | None) -> None:
        g = gabarit_valide(gabarit)
        if g is None and gabarit is not None:
            return
        if g is None and self.gabarit is None:
            return
        self._gabarit_avant = self.gabarit
        self.gabarit = g
        self._fondu_t = self.ecoute.t0 + self.ecoute.fin_brut / self.sr

    def _apport(self, u: np.ndarray, t: float) -> float:
        f = min(max((t - self._fondu_t) / FONDU_S, 0.0), 1.0)
        a = 0.0
        for g, part in ((self._gabarit_avant, 1.0 - f), (self.gabarit, f)):
            if g is not None and part > 0.0:
                a += part * self._poids_gabarit * (float(u @ g) - self._ref_gabarit)
        return a

    def _remet(self) -> None:
        self._sautes = self.ecoute.sautes
        self._E = np.zeros((len(BANDES_FRAPPE), 0))
        self._n0 = 0
        self._juge_jusqua = AVANT_IMG + 1
        self._ref = None
        self._dernier = -1000000000.0
        self._fuites = collections.deque(maxlen=16)
        self._kick_vu = -10 ** 9
        self._kick_juge = -10 ** 9

    def pousse(self, bloc, t0: float) -> list[float]:
        return self.juge(self.ecoute.pousse(bloc, t0))

    def juge(self, db: np.ndarray) -> list[float]:
        if self.ecoute.sautes != self._sautes:
            self._remet()
        out = []
        q = 0
        while q < db.shape[1]:
            fin = self._n0 + self._E.shape[1]
            r = min(db.shape[1], q + 16 - fin % 16)
            out += self._ajoute(db[:, q:r])
            q = r
        return out

    def _ajoute(self, db: np.ndarray) -> list[float]:
        if self._ref is not None:
            db = np.maximum(db, self._ref[:, None] - PLAGE_DB)
        E = np.concatenate([self._E, db], axis=1)
        garde = self._fort + 40
        if E.shape[1] > garde:
            self._n0 += E.shape[1] - garde
            E = E[:, -garde:]
        self._E = E
        fin = self._n0 + E.shape[1]
        if fin % 16 == 0 and E.shape[1] > 100:
            self._ref = np.percentile(E[:, -self._fort::4], 95, axis=1)
        out = []
        for n in range(self._juge_jusqua, fin - APRES_IMG):
            t = self._candidat(n)
            if t is not None:
                out.append(t)
        self._juge_jusqua = max(self._juge_jusqua, fin - APRES_IMG)
        return out

    def _montee(self, k: int, n: int) -> float:
        e = self._E[k]
        i = n - self._n0
        return float(e[i] - e[i - AVANT_IMG:i].min())

    def _candidat(self, n: int):
        E, i = (self._E, n - self._n0)
        if i - AVANT_IMG - 2 < 0 or self._ref is None:
            return None
        e = E[self.bande]
        g = E[IG]
        mg = float(g[i] - g[i - AVANT_IMG:i].min())
        if mg >= MONTEE_GRAVE_DB and g[i] > max(PLANCHER_DB + 10, self._ref[IG] - SOUS_REF_DB):
            if n - self._kick_vu > self._colle:
                self._kick_juge = n + APRES_IMG
            self._kick_vu = n
        if n == self._kick_juge:
            j = i - APRES_IMG
            self._fuites.append(float((e[j:i + 1] - g[j:i + 1]).max()))
        m = e[i] - e[i - AVANT_IMG:i].min()
        if m < MONTEE_MIN_DB or e[i] < max(PLANCHER_DB + 10, self._ref[self.bande] - SOUS_REF_DB):
            return None
        voisins = [float(e[q] - e[q - AVANT_IMG:q].min()) for q in range(i - 2, i + APRES_IMG + 1) if q != i]
        if max(voisins[:2]) >= m or max(voisins[2:]) > m:
            return None
        base = float(e[i - AVANT_IMG:i].min())
        k = i
        while k > i - AVANT_IMG and e[k - 1] >= base + m / 2:
            k -= 1
        t = self.ecoute.t0 + (self._n0 + k) * self._dt
        f = i + APRES_IMG
        tenue = float(e[f] - e[i])
        plat, nouveau = self._platitude(self._n0 + k)
        lo = max(0, i - self._colle)
        mont_g = max((float(g[q] - g[q - AVANT_IMG:q].min()) for q in range(max(lo, AVANT_IMG), f + 1)))
        ecart = float((e[i - 1:f + 1] - g[i - 1:f + 1]).max())
        a = E[self.autre]
        mont_a = max((float(a[q] - a[q - AVANT_IMG:q].min()) for q in range(i - 1, i + 2)))
        niv_a = float(e[i] - a[i])
        c = E[IC]
        mont_c = max((float(c[q] - c[q - AVANT_IMG:q].min()) for q in range(i - 1, f + 1)))
        fuite = float(np.percentile(self._fuites, 25)) if len(self._fuites) >= 4 else FUITE_DEFAUT_DB
        brut = (m, e[i] - self._ref[self.bande], tenue, plat, mont_g, ecart, mont_a, niv_a, mont_c, nouveau, ecart - fuite)
        if self.releve is not None:
            self.releve.append((t, *brut, fuite))
        score = float(score_frappe(traits_frappe(brut), self.reseau)) if self.reseau is not None else brut[0]
        u = None
        if self.gabarit is not None or self._gabarit_avant is not None or self.releve_empreintes is not None:
            u = empreinte(self._d_nouveau, brut, self._part_spectre)
            if self.releve_empreintes is not None:
                self.releve_empreintes.append((t, u))
            score += self._apport(u, t)
        if score < self.seuil:
            return None
        if self.anti_kick and colle_au_kick(mont_g, ecart, fuite, self.marge_kick):
            return None
        if t - self._dernier < REPOS_FRAPPE_S:
            return None
        self._dernier = t
        self.empreintes.append((t, empreinte(self._d_nouveau, brut, self._part_spectre) if u is None else u))
        return t

    def _platitude(self, k: int) -> tuple[float, float]:
        a = k * self._pas
        pre = self.ecoute.extrait(a - self._nfft, a)
        post = self.ecoute.extrait(a, a + self._nfft)
        Q1 = np.abs(np.fft.rfft(pre * self._hann)) ** 2
        Q2 = np.abs(np.fft.rfft(post * self._hann)) ** 2
        self._d_nouveau = bandes_du_nouveau(Q1, Q2, self._bandes_emp)
        P1, P2 = (Q1[self._bins], Q2[self._bins])
        d = np.maximum(P2 - P1, 0.0)
        s = d.sum()
        if s <= 0:
            return (-30.0, -30.0)
        nouveau = float(10.0 * np.log10(s / P2.sum()))
        d = d + 1e-06 * d.max()
        return (float(10.0 * np.log10(np.exp(np.mean(np.log(d))) / d.mean())), nouveau)

class CaisseLibre(_FrappeLibre):
    classe = 'caisse'

class CharlestonLibre(_FrappeLibre):
    classe = 'charleston'

class Batterie:

    def __init__(self, sr: int=44100, attaque: bool=True):
        self.sr = sr
        self.kick = KickLibre(sr, attaque=attaque)
        self.ecoute = _Ecoute(sr)
        self.caisse = CaisseLibre(sr, ecoute=self.ecoute)
        self.charleston = CharlestonLibre(sr, ecoute=self.ecoute)

    def apprendre(self, gabarits) -> None:
        if isinstance(gabarits, dict):
            self.caisse.apprendre(gabarits.get('caisse'))
            self.charleston.apprendre(gabarits.get('charleston'))
        else:
            self.caisse.apprendre(gabarits)
            self.charleston.apprendre(gabarits)

    def empreintes(self) -> dict:
        out = {}
        for c, det in (('caisse', self.caisse), ('charleston', self.charleston)):
            out[c] = list(det.empreintes)
            det.empreintes.clear()
        return out

    def pousse(self, bloc, t0: float) -> dict:
        kicks = self.kick.pousse(bloc, t0)
        db = self.ecoute.pousse(bloc, t0)
        return {'kick': kicks, 'caisse': self.caisse.juge(db), 'charleston': self.charleston.juge(db)}
