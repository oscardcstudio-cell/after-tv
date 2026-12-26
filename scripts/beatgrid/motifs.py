# Relève la figure de kick, caisse claire et charleston sur seize pas, les silences, les notes, les riffs qui reviennent et les accords. Chargé par l'écoute de la page et la détection de nouveau morceau.
import collections
import numpy as np
TEMPS_PAR_MESURE = 4
PAS_PAR_TEMPS = 4
LATENCE_S = 0.02
COLLE_AU_KICK_S = 0.04
MOTIF_TENIR = 2
CASSE_PAREIL = 0.6
SILENCE_DB = 20.0
SILENCE_HABITUDE = 32
SILENCE_MIN_ENTENDU = 16
NOTE_PART_MIN = 0.2
SUITE_TEMPS = 16
RIFF_TEMPS = 8
RIFF_ACCORD = 7
RIFF_INCONNUES_MAX = 2
ACCORD_TENIR = 2
NOTE_SURE = 0.25
MELODIE_TEMPS = 8
MELODIE_SURES = 6
NOTES = ['la', 'la#', 'si', 'do', 'do#', 'ré', 'ré#', 'mi', 'fa', 'fa#', 'sol', 'sol#']

def _gabarits():
    noms, g = ([], [])
    for r in range(12):
        for nom, tierce in (('majeur', 4), ('mineur', 3)):
            v = np.zeros(12)
            v[[r, (r + tierce) % 12, (r + 7) % 12]] = 1.0
            noms.append(f'{NOTES[r]} {nom}')
            g.append(v / np.linalg.norm(v))
    return (noms, np.array(g))
ACCORDS, GABARITS = _gabarits()

def nommer_motif(kick: set) -> str:
    if not kick:
        return 'sans kick'
    sur = len(kick & {0, 4, 8, 12})
    hors = len(kick) - sur
    if hors >= 2:
        return 'cassé'
    if sur >= 3:
        return 'kick 4/4'
    return 'kick léger'

class Motifs:

    def __init__(self, avance_ms: float=0.0):
        self.prevision = Prevision(avance_ms)
        self.remettre()

    def remettre(self) -> None:
        self._mesure = None
        self._lignes = {'kick': set(), 'caisse': set(), 'hat': set()}
        self._derniere = None
        self._noms = []
        self._motif = None
        self._motif_change = None
        self._habitude = collections.deque(maxlen=SILENCE_HABITUDE)
        self._silence = False
        self._silence_depuis = None
        self._silence_retour = None
        self._notes = []
        self._sures = []
        self._riff_revient = None
        self._accord = None
        self._accord_candidat = None
        self._accord_change = None
        self.prevision = Prevision(self.prevision.avance_ms)

    def entend(self, coups: dict, maintenant: float | None=None) -> None:
        self.prevision.entend(coups, maintenant)

    def prevus(self, t0: float, t1: float, temps, lecture: dict | None=None, **reglages) -> list:
        return self.prevision.prevus(t0, t1, temps, lecture, **reglages)

    def prevus_dus(self, t0: float, t1: float, temps, lecture: dict | None=None, **reglages) -> list:
        return self.prevision.prevus_dus(t0, t1, temps, lecture, **reglages)

    def _pas(self, rang: int, instants: list, periode: float) -> set:
        base = rang % TEMPS_PAR_MESURE * PAS_PAR_TEMPS
        out = set()
        for t in instants:
            p = int(round((t + LATENCE_S) / (periode / PAS_PAR_TEMPS)))
            if 0 <= p < PAS_PAR_TEMPS:
                out.add(base + p)
        return out

    def _rythme(self, e: dict) -> None:
        rang, periode = (e['rang'], e['periode'])
        mesure = rang // TEMPS_PAR_MESURE
        if self._mesure is not None and mesure != self._mesure:
            self._finir_la_mesure()
        self._mesure = mesure
        kicks = e.get('kicks') or []
        colle = 0.0 if e.get('frappes_sans_kick') else COLLE_AU_KICK_S

        def seuls(instants):
            if not colle:
                return list(instants or [])
            return [t for t in instants or [] if all((abs(t - k) > colle for k in kicks))]
        self._lignes['kick'] |= self._pas(rang, kicks, periode)
        self._lignes['caisse'] |= self._pas(rang, seuls(e.get('caisses')), periode)
        self._lignes['hat'] |= self._pas(rang, seuls(e.get('hats')), periode)
        if rang % TEMPS_PAR_MESURE == TEMPS_PAR_MESURE - 1:
            self._finir_la_mesure()

    def _finir_la_mesure(self) -> None:
        if self._mesure is None:
            return
        self._derniere = {k: set(v) for k, v in self._lignes.items()}
        self._noms.append((self._mesure, nommer_motif(self._lignes['kick']), frozenset(self._lignes['kick'])))
        self._noms = self._noms[-8:]
        self._lignes = {'kick': set(), 'caisse': set(), 'hat': set()}
        self._mesure = None
        fin = self._noms[-MOTIF_TENIR:]
        if len(fin) == MOTIF_TENIR and len({n for _m, n, _k in fin}) == 1:
            nom = fin[0][1]
            if nom == 'cassé':
                a, b = (fin[-2][2], fin[-1][2])
                if len(a & b) < CASSE_PAREIL * len(a | b):
                    return
            if nom != self._motif:
                if self._motif is not None:
                    self._motif_change = {'de': self._motif, 'vers': nom, 'mesure': fin[0][0]}
                self._motif = nom

    def _silence_net(self, e: dict) -> None:
        niveaux = [e.get('grave'), e.get('medium'), e.get('aigu')]
        if len(self._habitude) >= SILENCE_MIN_ENTENDU:
            ref = np.median(np.array(self._habitude, dtype=float), axis=0)
            bas = all((v is None or v <= r - SILENCE_DB for v, r in zip(niveaux, ref)))
            muet = bas and (not e.get('kicks'))
        else:
            muet = False
        if muet and (not self._silence):
            self._silence, self._silence_depuis = (True, e['rang'])
        elif not muet and self._silence:
            self._silence, self._silence_retour = (False, e['rang'])
        if not muet and None not in niveaux:
            self._habitude.append(niveaux)

    def _note(self, e: dict) -> None:
        c = e.get('chroma')
        n = None
        if c is not None and max(c) >= NOTE_PART_MIN:
            n = int(np.argmax(c))
        self._notes.append((e['rang'], n))
        self._notes = self._notes[-256:]
        self._sures = (self._sures + [n if c is not None and max(c) >= NOTE_SURE else None])[-MELODIE_TEMPS:]
        if e['rang'] % TEMPS_PAR_MESURE == TEMPS_PAR_MESURE - 1:
            self._riff()

    def _riff(self) -> None:
        if len(self._notes) < 2 * RIFF_TEMPS:
            return
        par_rang = dict(self._notes)
        fin = self._notes[-1][0]
        debut = fin - RIFF_TEMPS + 1

        def fenetre(d):
            return [par_rang.get(d + k) for k in range(RIFF_TEMPS)]

        def pareil(a, b):
            return sum((1 for x, y in zip(a, b) if x is not None and x == y)) >= RIFF_ACCORD
        ici = fenetre(debut)
        if sum((1 for x in ici if x is None)) > RIFF_INCONNUES_MAX:
            self._riff_revient = None
            return
        if pareil(ici, fenetre(debut - RIFF_TEMPS)):
            return
        self._riff_revient = None
        d = self._notes[0][0]
        d += -d % TEMPS_PAR_MESURE
        while d <= debut - 2 * RIFF_TEMPS:
            if pareil(ici, fenetre(d)):
                self._riff_revient = d // TEMPS_PAR_MESURE
                break
            d += TEMPS_PAR_MESURE

    def _accorder(self, e: dict) -> None:
        c = e.get('chroma')
        if c is None:
            return
        v = np.asarray(c, dtype=float)
        if np.linalg.norm(v) <= 0:
            return
        nom = ACCORDS[int(np.argmax(GABARITS @ (v / np.linalg.norm(v))))]
        if nom == self._accord:
            self._accord_candidat = None
            return
        if self._accord_candidat is None or self._accord_candidat[0] != nom:
            self._accord_candidat = (nom, e['rang'], 1)
        else:
            self._accord_candidat = (nom, self._accord_candidat[1], self._accord_candidat[2] + 1)
        if self._accord_candidat[2] >= ACCORD_TENIR:
            if self._accord is not None:
                self._accord_change = self._accord_candidat[1]
            self._accord = nom
            self._accord_candidat = None

    def melodie_claire(self) -> bool:
        sures = [n for n in self._sures if n is not None]
        return len(self._sures) >= MELODIE_TEMPS and len(sures) >= MELODIE_SURES and (len(set(sures)) >= 2)

    def temps(self, e: dict) -> None:
        self._rythme(e)
        self._silence_net(e)
        self._note(e)
        self._accorder(e)

    def etat(self) -> dict:

        def ligne(cle):
            if self._derniere is None:
                return None
            return ''.join(('x' if k in self._derniere[cle] else '.' for k in range(TEMPS_PAR_MESURE * PAS_PAR_TEMPS)))
        notes = [NOTES[n] if n is not None else '·' for _r, n in self._notes[-SUITE_TEMPS:]]
        derniere = self._notes[-1][1] if self._notes else None
        return {'motif': self._motif, 'motif_change': self._motif_change, 'pas_kick': ligne('kick'), 'pas_caisse': ligne('caisse'), 'pas_hat': ligne('hat'), 'silence': self._silence, 'silence_depuis': self._silence_depuis, 'silence_retour': self._silence_retour, 'note': NOTES[derniere] if derniere is not None else None, 'suite': ' '.join(notes) if notes else None, 'riff_revient': self._riff_revient, 'note_sure': NOTES[self._sures[-1]] if self._sures and self._sures[-1] is not None else None, 'melodie_claire': self.melodie_claire(), 'accord': self._accord, 'accord_change': self._accord_change}
MEL_N = 2048
MEL_PAS = 256
MEL_COURT = 512
MEL_PLANCHER_HZ = 260.0
MEL_HARMONIQUES = 8
MEL_POIDS = 0.8
MEL_BAS, MEL_HAUT = (60.0, 96.0)
MEL_GRILLE = 0.1
MEL_CONTINUITE = 0.2
MEL_TENIR = 3
MEL_ECART = 0.5
MEL_SEUIL_DB = -50.0
MEL_CLARTE = 7.0
MEL_PART = 0.5
MEL_PART_HAUT_HZ = 6000.0
MEL_RELATIF_DB = 15.0
MEL_REATTAQUE_DB = 5.0
MEL_ANNULE = 4
MEL_DATATION_S = 0.02
MEL_DATATION_COURT_S = 0.006

def _hz_midi(midi):
    return 440.0 * 2.0 ** ((np.asarray(midi, dtype=float) - 69.0) / 12.0)

class Melodie:

    def __init__(self, sr: int=44100):
        from kick_libre import Horloge
        self.sr = sr
        self.journal = None
        self._horloge = Horloge()
        self._fen = np.hanning(MEL_N)
        self._fen_court = np.hanning(MEL_COURT)
        f = np.fft.rfftfreq(MEL_N, 1.0 / sr)
        self._garde = f >= MEL_PLANCHER_HZ
        self._compte = self._garde & (f <= MEL_PART_HAUT_HZ)
        self.grille = np.arange(MEL_BAS, MEL_HAUT + 1e-09, MEL_GRILLE)
        h = np.arange(1, MEL_HARMONIQUES + 1)
        pos = _hz_midi(self.grille)[:, None] * h[None, :] / (sr / MEL_N)
        ok = pos < len(f) - 2
        self._i0 = np.where(ok, np.floor(pos), 0).astype(int)
        self._fr = np.where(ok, pos - np.floor(pos), 0.0)
        self._w = np.where(ok, MEL_POIDS ** (h[None, :] - 1), 0.0)
        self._norme = 2.0 / self._fen.sum()
        self._norme_court = 2.0 / self._fen_court.sum()
        self._f_court = np.fft.rfftfreq(MEL_COURT, 1.0 / sr)
        self.remet(0.0)

    def remet(self, t0: float) -> None:
        self._buf = np.zeros(MEL_N)
        self._attente = 0
        self._t = t0
        self._debut = t0
        self._n = 0
        self._note = None
        self._cand = None
        self._on = None
        self._courts = []
        self._recente = MEL_SEUIL_DB

    def _bins_courts(self, hauteur: float) -> np.ndarray:
        f = _hz_midi(hauteur) * np.arange(1, MEL_HARMONIQUES + 1)
        f = f[(f >= MEL_PLANCHER_HZ) & (f < self.sr / 2 - self.sr / MEL_COURT)]
        return np.unique(np.round(f / (self.sr / MEL_COURT)).astype(int))

    def _lire(self):
        spec = np.abs(np.fft.rfft(self._buf * self._fen)) * self._norme
        spec[~self._garde] = 0.0
        a = spec[self._i0] * (1 - self._fr) + spec[self._i0 + 1] * self._fr
        brut = (a * self._w).sum(axis=1)
        sal = brut
        if self._note is not None:
            sal = np.where(np.abs(self.grille - self._note[1]) <= MEL_ECART, brut * (1 + MEL_CONTINUITE), brut)
        k = int(np.argmax(sal))
        crete = brut[k]
        hauteur = self._affine(spec, float(self.grille[k]), a[k] * self._w[k])
        i = self._i0[k][self._w[k] > 0]
        pris = np.unique(np.concatenate([i - 1, i, i + 1, i + 2]))
        e = spec ** 2
        part = e[pris][self._compte[pris]].sum() / (e[self._compte].sum() + 1e-20)
        return (hauteur, 20.0 * np.log10(crete + 1e-12), crete / (np.median(brut) + 1e-12), part)

    def _affine(self, spec, hauteur: float, contributions) -> float:
        h = int(np.argmax(contributions)) + 1
        b = int(round(_hz_midi(hauteur) * h / (self.sr / MEL_N)))
        if not 1 <= b < len(spec) - 2:
            return hauteur
        b = b - 1 + int(np.argmax(spec[b - 1:b + 2]))
        y0, y1, y2 = np.log(spec[b - 1:b + 2] + 1e-12)
        d = y0 - 2 * y1 + y2
        decal = 0.5 * (y0 - y2) / d if d < 0 else 0.0
        f = (b + float(np.clip(decal, -0.5, 0.5))) * self.sr / MEL_N / h
        fin = 69.0 + 12.0 * np.log2(max(f, 1e-06) / 440.0)
        return fin if abs(fin - hauteur) <= MEL_ECART else hauteur

    def _force_courte(self, bins=None) -> float:
        spec = np.abs(np.fft.rfft(self._buf[-MEL_COURT:] * self._fen_court)) * self._norme_court
        return 10.0 * np.log10((spec[self._note[2] if bins is None else bins] ** 2).sum() + 1e-20)

    def force(self) -> float | None:
        return None if self._note is None else float(self._force_courte())

    def _trame(self, fin: float, out: list) -> None:
        hauteur, force, clarte, part = self._lire()
        chante = force >= MEL_SEUIL_DB and clarte >= MEL_CLARTE and (part >= MEL_PART) and (force >= self._recente - MEL_RELATIF_DB)
        if self.journal is not None:
            self.journal.append((fin, hauteur, force, clarte, part, chante))
        self._recente = max(force, self._recente - 0.05) if chante else max(self._recente - 0.05, MEL_SEUIL_DB)
        meme = self._note is not None and abs(hauteur - self._note[1]) <= MEL_ECART
        if self._note is not None:
            fc = self._force_courte()
            avant = self._courts
            self._courts = (avant + [fc])[-4:]
            monte = len(avant) >= 2 and fc - max(avant[-2:]) >= MEL_REATTAQUE_DB
            if fc < MEL_SEUIL_DB - 6.0:
                self._fermer(fin, out)
            elif chante and meme and monte:
                self._fermer(fin, out)
                self._ouvrir(hauteur, round(max(fin - MEL_DATATION_COURT_S, self._debut), 4), out)
                self._compter(out, fin)
                return
        if not chante:
            self._cand = None
            self._compter(out, fin)
            return
        if meme:
            self._cand = None
            self._compter(out, fin)
            return
        if self._cand is not None and abs(hauteur - self._cand[0]) <= MEL_ECART:
            self._cand[1] += 1
            self._cand[0] = 0.5 * (self._cand[0] + hauteur)
        else:
            self._ouvrir(hauteur, round(max(fin - MEL_DATATION_S, self._debut), 4), out)
        if self._cand[1] >= MEL_TENIR:
            h = round(float(self._cand[0]), 2)
            bins = self._bins_courts(h)
            if self._force_courte(bins) < MEL_SEUIL_DB - 6.0:
                self._cand = None
                self._compter(out, fin)
                return
            if self._note is not None:
                self._fermer(fin, out)
            attaque = self._on[0] if self._on is not None else self._cand[2]
            out.append((attaque, 'hauteur', h))
            self._note = [attaque, h, bins]
            self._courts = []
            self._cand, self._on = (None, None)
        self._compter(out, fin)

    def _ouvrir(self, hauteur: float, attaque: float, out: list) -> None:
        self._cand = [hauteur, 1, attaque]
        if self._on is None:
            out.append((attaque, 'on', None))
            self._on = [attaque, 0]

    def _fermer(self, fin: float, out: list) -> None:
        out.append((round(fin, 4), 'off', self._note[1]))
        self._note, self._courts = (None, [])

    def _compter(self, out: list, fin: float) -> None:
        if self._on is not None:
            self._on[1] += 1
            if self._on[1] > MEL_ANNULE:
                out.append((round(fin, 4), 'off', None))
                self._on = None

    def pousse(self, bloc, t0: float) -> list:
        bloc = np.asarray(bloc, dtype=np.float64)
        if bloc.ndim > 1:
            bloc = bloc.mean(axis=1)
        out = []
        if self._n == 0:
            self._t = self._debut = t0
        else:
            d = self._horloge.ecart(t0, self._t, len(bloc), self.sr)
            if d is None:
                if self._note is not None:
                    out.append((round(self._t, 4), 'off', self._note[1]))
                if self._on is not None:
                    out.append((round(self._t, 4), 'off', None))
                self.remet(t0)
            else:
                self._t += d
        self._n += 1
        i = 0
        while i < len(bloc):
            prendre = min(MEL_PAS - self._attente, len(bloc) - i)
            self._buf = np.concatenate([self._buf[prendre:], bloc[i:i + prendre]])
            i += prendre
            self._attente += prendre
            if self._attente == MEL_PAS:
                self._attente = 0
                self._trame(self._t + i / self.sr, out)
        self._t += len(bloc) / self.sr
        return out
PREV_CLASSES = ('kick', 'caisse', 'charleston', 'note')
PREV_LONGUEURS = (1, 2, 4, 8)
PREV_FENETRE = 8
PREV_ACCORD = 0.9
PREV_PRESENT = 0.4
PREV_SUR = 0.9
PREV_RARE = 1
PREV_HORS_DESARME = True
PREV_HORS_PAR_MESURE = 1
PREV_INVRAISEMBLABLE = 0.05
PREV_CONFIRME_S = 0.04
PREV_JUGE_S = {'kick': 0.12, 'caisse': 0.07, 'charleston': 0.075, 'note': 0.13}
PREV_FRAIS_MESURES = 2
PREV_PHRASES = (8, 16)
PREV_REPRISE_ENTENDUE = True
PREV_RECALAGE_N = 32
PREV_MEMOIRE = 24
PREV_DATATION_S = {'kick': 0.0014, 'caisse': -0.0014, 'charleston': -0.0005, 'note': 0.01}
PREV_SANS_PHRASE_STRICT = True
PREV_MARGE_S = 0.002
PREV_GRILLE_N = 32
PREV_GRILLE_TIENT = 0.125

class _Grille:

    def __init__(self):
        self.temps = []
        self.un = 0

    def periode(self) -> float | None:
        if len(self.temps) < 2:
            return None
        T = self.temps[-9:]
        d = [(b - a) / (j - i) for (i, a), (j, b) in zip(T[:-1], T[1:]) if j > i]
        return float(np.median(d)) if d else None

    def recoit(self, temps) -> None:
        for t in sorted((float(x) for x in temps)):
            if not self.temps:
                self.temps.append((0, t))
                continue
            p = self.periode() or 0.5
            n, dernier = self.temps[-1]
            if t > dernier + 0.5 * p:
                self.temps.append((n + max(1, int(round((t - dernier) / p))), t))
            else:
                k = min(range(len(self.temps)), key=lambda i: abs(self.temps[i][1] - t))
                if abs(self.temps[k][1] - t) < 0.25 * p:
                    self.temps[k] = (self.temps[k][0], t)
        del self.temps[:-64]

    def numero(self, t: float) -> float:
        T = self.temps
        p = self.periode()
        if t >= T[-1][1] or len(T) < 2:
            return T[-1][0] + (t - T[-1][1]) / p
        if t <= T[0][1]:
            return T[0][0] + (t - T[0][1]) / p
        for (i, a), (j, b) in zip(T[:-1], T[1:]):
            if a <= t < b:
                return i + (j - i) * (t - a) / (b - a)
        return T[-1][0]

    def instant(self, n: float) -> float:
        T = self.temps
        p = self.periode()
        if n >= T[-1][0] or len(T) < 2:
            return T[-1][1] + (n - T[-1][0]) * p
        if n <= T[0][0]:
            return T[0][1] + (n - T[0][0]) * p
        for (i, a), (j, b) in zip(T[:-1], T[1:]):
            if i <= n < j:
                return a + (b - a) * (n - i) / (j - i)
        return T[-1][1]

    def pas(self, t: float) -> int:
        return int(round(PAS_PAR_TEMPS * self.numero(t)))

    def instant_du_pas(self, g: int) -> float:
        return self.instant(g / PAS_PAR_TEMPS)

    def mesure(self, g: int) -> tuple[int, int]:
        r = g - PAS_PAR_TEMPS * self.un
        return (r // 16, r % 16)

class Prevision:

    def __init__(self, avance_ms: float=0.0):
        self.avance_ms = float(avance_ms)
        self.remettre()

    def remettre(self) -> None:
        self._grille = _Grille()
        self._histo = {c: {} for c in PREV_CLASSES}
        self._modele = {c: None for c in PREV_CLASSES}
        self._arme = {c: False for c in PREV_CLASSES}
        self._rate = {c: False for c in PREV_CLASSES}
        self._hors = {c: False for c in PREV_CLASSES}
        self._phrase_entendue = {c: None for c in PREV_CLASSES}
        self._coupure = {c: None for c in PREV_CLASSES}
        self._hors_mesure = {c: (None, 0) for c in PREV_CLASSES}
        self._depuis = {c: None for c in PREV_CLASSES}
        self._ecarts = {c: collections.deque(maxlen=PREV_RECALAGE_N) for c in PREV_CLASSES}
        self._residus = collections.deque(maxlen=PREV_GRILLE_N)
        self._attente = {c: [] for c in PREV_CLASSES}
        self._vraisemblance = {c: 1.0 for c in PREV_CLASSES}
        self._dernier_pas = {c: None for c in PREV_CLASSES}
        self._premiere = None
        self._finie = None
        self._phrase = None
        self._un_fixe = False
        self._lecture_t1 = None
        self.coupe = None
        self.journal = None

    def _note(self, t, quoi, c) -> None:
        if self.journal is not None:
            self.journal.append((round(t, 4), quoi, c))

    def _ecart(self, c: str) -> float:
        e = self._ecarts[c]
        return float(np.median(e)) if e else 0.0

    def grille_tient(self) -> bool:
        return len(self._residus) >= PREV_GRILLE_N // 2 and float(np.median(self._residus)) <= PREV_GRILLE_TIENT

    def _range(self, c: str, t: float, v) -> int | None:
        if not self._grille.temps or self._grille.periode() is None:
            return None
        g = self._grille.pas(t - self._ecart(c))
        d = t - self._grille.instant_du_pas(g)
        seizieme = self._grille.periode() / PAS_PAR_TEMPS
        self._residus.append(abs(d - self._ecart(c)) / seizieme)
        if abs(d) < 0.3 * seizieme:
            self._ecarts[c].append(d)
        m, p = self._grille.mesure(g)
        self._histo[c].setdefault(m, {})[p] = v
        return g

    def _pas_du_motif(self, c: str, g: int):
        mo = self._modele[c]
        if mo is None:
            return None
        m, p = self._grille.mesure(g)
        return mo[1].get((m % mo[0], p))

    def _debut_de_phrase(self, m: int) -> int | None:
        if self._phrase is None:
            return None
        return m - (m - self._phrase[0]) % self._phrase[1]

    def entend(self, coups: dict, maintenant: float | None=None) -> None:
        for c, liste in (coups or {}).items():
            if c not in self._histo:
                continue
            for x in liste or []:
                t, v = (float(x[0]), int(round(x[1]))) if c == 'note' else (float(x), 1)
                for a in self._attente[c]:
                    if not a[3] and abs(t - a[0]) <= PREV_CONFIRME_S and (c != 'note' or a[2] == v):
                        a[3] = True
                        if a[4] < PREV_SUR:
                            self._vraisemblance[c] = 1.0
                        break
                g = self._range(c, t, v)
                if g is None or self.coupe or self._modele[c] is None:
                    continue
                x = self._pas_du_motif(c, g)
                if x is not None and x[1] >= PREV_SUR and (c != 'note' or x[0] == v):
                    self._phrase_entendue[c] = self._debut_de_phrase(self._grille.mesure(g)[0])
                    if self._rate[c] and (not self._hors[c]):
                        self._arme[c], self._rate[c], self._coupure[c] = (True, False, None)
                        self._note(t, 'rearme', c)
                elif x is None or x[2] <= PREV_RARE or (c == 'note' and x[0] != v and (x[1] >= PREV_PRESENT)):
                    m = self._grille.mesure(g)[0]
                    n = self._hors_mesure[c][1] + 1 if self._hors_mesure[c][0] == m else 1
                    self._hors_mesure[c] = (m, n)
                    if n < PREV_HORS_PAR_MESURE:
                        continue
                    if self._arme[c] and PREV_HORS_DESARME:
                        self._arme[c], self._rate[c] = (False, True)
                        self._coupure[c] = m
                        self._note(t, 'hors motif', c)
                    self._hors[c] = True

    def _passe_la_main(self, m: int) -> bool:
        return self._phrase is not None and (m - self._phrase[0]) % self._phrase[1] == self._phrase[1] - 1

    def _attend_l_entendu(self, c: str, m: int) -> bool:
        return PREV_REPRISE_ENTENDUE and self._phrase is not None and (self._phrase_entendue[c] != self._debut_de_phrase(m))

    def _ajuste(self, c: str, fin: int):
        H = self._histo[c]
        if not self._arme[c] and self._coupure[c] is not None:
            if not all((self._mesure_expliquee(c, m) for m in range(self._coupure[c], fin + 1))):
                self._depuis[c] = self._coupure[c]
            self._coupure[c] = None
        debut = max(self._premiere, self._depuis[c] if self._depuis[c] is not None else self._premiere)
        for L in PREV_LONGUEURS:
            plus = max(PREV_FENETRE, 2 * L)
            n = min(plus, fin - debut + 1)
            n -= n % L
            while n >= 2 * L:
                mo = self._explique(H, L, [m for m in range(fin - n + 1, fin + 1) if not self._passe_la_main(m)])
                if mo is not None:
                    return (L, mo)
                n -= L
        return None

    def _mesure_expliquee(self, c: str, m: int) -> bool:
        mo = self._modele[c]
        if mo is None:
            return False
        L, modele = mo
        h = self._histo[c].get(m, {})
        presents = [(p, v) for (r, p), (v, w, _n) in modele.items() if r == m % L and w >= PREV_PRESENT]
        rares = sum((1 for p, v in h.items() if (modele.get((m % L, p)) or (None, 0.0, 0))[2] <= PREV_RARE))
        return 2 * sum((1 for p, v in presents if h.get(p) == v)) >= len(presents) and rares <= 1

    @staticmethod
    def _explique(H: dict, L: int, mesures: list):
        tranches = collections.Counter((m % L for m in mesures))
        if len(tranches) < L or min(tranches.values()) < 2:
            return None
        votes = collections.defaultdict(list)
        for m in mesures:
            for p, v in H.get(m, {}).items():
                votes[m % L, p].append(v)
        modele = {}
        for k, v in votes.items():
            val, n = collections.Counter(v).most_common(1)[0]
            modele[k] = (val, n / tranches[k[0]] if n >= 2 else 0.0, n)
        entendus = sum((len(v) for v in votes.values()))
        pris = sum((collections.Counter(v).most_common(1)[0][1] for k, v in votes.items() if modele[k][1] >= PREV_PRESENT))
        if not entendus or pris < PREV_ACCORD * entendus or (not any((w >= PREV_SUR for _v, w, _n in modele.values()))):
            return None
        for m in mesures:
            presents = [(p, v) for (r, p), (v, w, _n) in modele.items() if r == m % L and w >= PREV_PRESENT]
            h = H.get(m, {})
            if 2 * sum((1 for p, v in presents if h.get(p) == v)) < len(presents):
                return None
        return modele

    def _clore(self, fin: int) -> None:
        for c in PREV_CLASSES:
            mo = self._ajuste(c, fin) if fin >= self._premiere + 1 else None
            self._modele[c] = mo
            arme = mo is not None and (not self.coupe)
            if arme:
                L, modele = mo
                for p, v in self._histo[c].get(fin + 1, {}).items():
                    x = modele.get(((fin + 1) % L, p))
                    if x is None or x[2] <= PREV_RARE or (c == 'note' and x[0] != v and (x[1] >= PREV_PRESENT)):
                        arme = False
            if arme:
                self._coupure[c] = None
            if arme and (not self._arme[c]):
                self._vraisemblance[c] = 1.0
                self._note(self._grille.instant_du_pas(PAS_PAR_TEMPS * self._grille.un + 16 * (fin + 1)), 'arme', c)
            self._arme[c] = arme
            self._rate[c] = mo is not None and (not arme) and (not self.coupe)
            self._hors[c] = self._rate[c]
            for m in [m for m in self._histo[c] if m < fin - PREV_MEMOIRE]:
                del self._histo[c][m]
        self._finie = fin

    def _lit(self, lecture: dict) -> None:
        if not lecture or lecture.get('t1') == self._lecture_t1 or self._grille.periode() is None:
            return
        self._lecture_t1 = lecture.get('t1')
        m0, p0 = self._grille.mesure(self._grille.pas(float(lecture['t0'])))
        m1, _p1 = self._grille.mesure(self._grille.pas(float(lecture['t1'])))
        m0 += 1 if p0 else 0
        if m1 <= m0:
            return
        par_classe = dict(lecture.get('coups') or {})
        par_classe['note'] = [(n[0], n[2]) for n in lecture.get('notes') or []]
        for c, liste in par_classe.items():
            if c not in self._histo or (c == 'note' and (not liste)):
                continue
            for m in range(m0, m1):
                self._histo[c][m] = {}
            for x in liste:
                t, v = (float(x[0]), int(round(x[1]))) if c == 'note' else (float(x), 1)
                m, p = self._grille.mesure(self._grille.pas(t - self._ecart(c)))
                if m0 <= m < m1:
                    self._histo[c][m][p] = v

    def prevus(self, *args, **kw) -> list:
        return [(e, c, h) for e, c, h, _du in self.prevus_dus(*args, **kw)]

    def prevus_dus(self, t0: float, t1: float, temps, lecture: dict | None=None, phrase=None, section: str | None=None, grille: dict | None=None, un: float | None=None) -> list:
        if grille:
            temps, un = (grille.get('temps') or temps, grille.get('un', un))
        G = self._grille
        G.recoit(temps or [])
        p = G.periode()
        if p is None:
            return []
        if phrase is not None and un is None:
            un = phrase[0]
        if un is not None and (not self._un_fixe):
            G.un = int(round(G.numero(float(un))))
            self._un_fixe = True
        if phrase is not None and phrase[1] in PREV_PHRASES:
            self._phrase = (G.mesure(G.pas(float(phrase[0])))[0], int(phrase[1]))
        else:
            self._phrase = None
        if lecture:
            self._lit(lecture)
        for c in PREV_CLASSES:
            reste = []
            for a in self._attente[c]:
                if a[0] + PREV_JUGE_S[c] > t0:
                    reste.append(a)
                elif not a[3] and self._arme[c]:
                    if a[4] < PREV_SUR and (not (self._phrase is None and PREV_SANS_PHRASE_STRICT)):
                        self._vraisemblance[c] *= 1.0 - a[4]
                        if self._vraisemblance[c] >= PREV_INVRAISEMBLABLE:
                            continue
                    self._arme[c], self._rate[c], self._hors[c] = (False, True, False)
                    self._vraisemblance[c] = 1.0
                    self._coupure[c] = G.mesure(a[1])[0]
                    self._note(a[0], 'desarme', c)
            self._attente[c] = reste
        frais = G.temps[-1][1] >= t0 - PREV_FRAIS_MESURES * TEMPS_PAR_MESURE * p
        coupe = 'break' if section == 'break' else 'sans temps' if not frais else None if self.grille_tient() else 'grille'
        if coupe and coupe != self.coupe:
            for c in PREV_CLASSES:
                self._arme[c] = False
                self._attente[c] = []
            self._note(t0, coupe, '*')
        self.coupe = coupe
        close = G.mesure(G.pas(t0 - max(PREV_JUGE_S.values())))[0] - 1
        if self._premiere is None:
            self._premiere, self._finie = (close + 1, close)
        elif close > self._finie:
            self._clore(close)
        if self.coupe:
            return []
        out = []
        avance = self.avance_ms / 1000.0
        g_debut = G.pas(t0 + avance) - 1
        g_fin = G.pas(t1 + avance + PREV_MARGE_S + 0.02) + 1
        for c in PREV_CLASSES:
            mo = self._modele[c]
            if not self._arme[c] or mo is None:
                continue
            L, modele = mo
            for g in range(g_debut, g_fin + 1):
                if self._dernier_pas[c] is not None and g <= self._dernier_pas[c]:
                    continue
                m, pas = G.mesure(g)
                x = modele.get((m % L, pas))
                if x is None or x[1] < PREV_PRESENT or self._passe_la_main(m) or self._attend_l_entendu(c, m):
                    continue
                instant = G.instant_du_pas(g) + self._ecart(c)
                emis = instant - PREV_DATATION_S[c] - PREV_MARGE_S - avance
                if not t0 <= emis < t1:
                    continue
                self._dernier_pas[c] = g
                self._attente[c].append([instant, g, x[0], False, x[1]])
                out.append((round(emis, 4), c, float(x[0]) if c == 'note' else None, round(instant, 4)))
        out.sort()
        return out

    def etat(self) -> dict:
        return {c: {'arme': self._arme[c] and (not self.coupe), 'mesures': self._modele[c][0] if self._modele[c] else None, 'ecart_ms': round(1000 * self._ecart(c), 1)} for c in PREV_CLASSES} | {'coupe': self.coupe}
