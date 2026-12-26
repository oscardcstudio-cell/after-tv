# Signale qu'un nouveau morceau a commencé en faisant voter plusieurs indices : fin de mix, silence, tempo, tonalité, timbre et kick. Chargé par l'écoute de la page.
import numpy as np
MIN_ENTRE_S = 120.0
VOTE_S = 20.0
SEUIL = 1.0
POIDS = {'mix': 0.6, 'silence': 0.6, 'tempo': 0.6, 'tonalite': 0.6, 'tonalite_libre': 0.4, 'ton_plein': 0.6, 'timbre': 0.6, 'kick': 0.6}
FAMILLE = {'tonalite_libre': 'tonalite', 'ton_plein': 'tonalite'}
MIX_MIN_TEMPS = 12
SILENCE_MIN_TEMPS = 4
TEMPO_FENETRE_S = 8.0
TEMPO_REFERENCE_S = 30.0
TEMPO_REFERENCE_MIN_S = 15.0
TEMPO_ECART = 0.03
TEMPO_TENU_S = 4.0
TEMPO_STABLE = 0.06
TEMPO_OCTAVE = 0.04
PLEIN_NOW = 16
PLEIN_REF = 64
PLEIN_TENU = 8
PLEIN_SEUILS = {'ton_plein': 0.6, 'timbre': 4.0, 'kick': 5.0}
KICK_MEME = 1.2
KICK_BANDES = 14
KICK_APRES_S = 0.06
TON_FENETRE_S = 10.0
TON_REFERENCE_S = 50.0
TON_REFERENCE_MIN_S = 25.0
TON_SEUIL = 0.3
TON_TENU_S = 6.0
MONTEE_MAX = 0.3
PLEIN_TEMPS, PLEIN_MIN = (4, 3)
MEMOIRE_S = 120.0

def _cosinus(a, b) -> float:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    a = a - a.mean()
    b = b - b.mean()
    d = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(a @ b) / d if d > 1e-12 else 0.0

class _Profil:

    def __init__(self):
        self.vider()

    def vider(self) -> None:
        self.chromas = []
        self.hist = []
        self.cosinus = None
        self.depuis = None

    def pousse(self, t: float, c, juge: bool) -> None:
        if juge:
            self.chromas.append((t, c))
        while self.chromas and self.chromas[0][0] < t - MEMOIRE_S:
            self.chromas.pop(0)
        self.cosinus = None
        maintenant = [v for u, v in self.chromas if u > t - TON_FENETRE_S]
        avant = [v for u, v in self.chromas if t - TON_FENETRE_S - TON_REFERENCE_S < u <= t - TON_FENETRE_S]
        couvert = bool(self.chromas) and self.chromas[0][0] <= t - TON_FENETRE_S - TON_REFERENCE_MIN_S
        if juge and maintenant and avant and couvert:
            self.cosinus = round(_cosinus(np.mean(maintenant, axis=0), np.mean(avant, axis=0)), 3)
            self.hist.append((t, self.cosinus))
        while self.hist and self.hist[0][0] < t - TON_TENU_S:
            self.hist.pop(0)
        vals = [v for _u, v in self.hist]
        self.depuis = self.hist[0][0] if len(vals) >= 4 and self.hist[0][0] <= t - 0.8 * TON_TENU_S and (float(np.median(vals)) < TON_SEUIL) else None

def signature_kick(e: dict) -> np.ndarray | None:
    trames, kicks, debut = (e.get('trames') or [], e.get('kicks') or [], e.get('debut'))
    if not trames or not kicks or debut is None:
        return None
    out = []
    for k in kicks:
        tk = debut + k
        dedans = [v for t, v in trames if tk <= t <= tk + KICK_APRES_S]
        if dedans:
            out.append(max(dedans, key=lambda v: sum(v[:4]))[:KICK_BANDES])
    return np.mean(np.asarray(out, dtype=float), axis=0) if out else None

class _Plein:

    def __init__(self):
        self.vider()

    def vider(self) -> None:
        self.hist = []
        self.vals = {k: [] for k in PLEIN_SEUILS}
        self.dernieres = {}

    def pousse(self, e: dict, plein: bool) -> None:
        c, tim = (e.get('chroma_haut'), e.get('timbre'))
        if not plein or not c or (not tim) or (len(c) != 12) or (sum(c) <= 0):
            return
        tim = np.asarray(tim, dtype=float)
        self.hist.append((np.asarray(c, dtype=float), tim - tim.mean(), signature_kick(e)))
        del self.hist[:-(PLEIN_NOW + PLEIN_REF)]
        if len(self.hist) < PLEIN_NOW + PLEIN_REF // 2:
            return
        now, ref = (self.hist[-PLEIN_NOW:], self.hist[:-PLEIN_NOW])
        m = {'ton_plein': 1.0 - _cosinus(np.mean([h[0] for h in now], axis=0), np.mean([h[0] for h in ref], axis=0)), 'timbre': float(np.mean(np.abs(np.median([h[1] for h in now], axis=0) - np.median([h[1] for h in ref], axis=0))))}
        kn = [h[2] for h in now if h[2] is not None]
        kr = [h[2] for h in ref if h[2] is not None]
        if len(kn) >= PLEIN_NOW // 2 and len(kr) >= PLEIN_REF // 3:
            a, b = (np.median(kn, axis=0), np.median(kr, axis=0))
            m['kick'] = float(np.mean(np.abs(a - a.mean() - (b - b.mean()))))
        self.dernieres = {k: round(v, 3) for k, v in m.items()}
        for k, v in m.items():
            self.vals[k] = (self.vals[k] + [v])[-PLEIN_TENU:]

    def meme_kick(self) -> bool:
        v = self.vals.get('kick') or []
        return len(v) == PLEIN_TENU and float(np.median(v)) < KICK_MEME

    def tenus(self) -> list:
        return [k for k, v in self.vals.items() if len(v) == PLEIN_TENU and float(np.median(v)) > PLEIN_SEUILS[k]]

class ChangementMorceau:

    def __init__(self):
        self._interne = None
        self.remettre()

    def remettre(self) -> None:
        self._change = None
        self._pourquoi = None
        self._cause = None
        self._derniere_s = None
        self._votes = {}
        self._profil_net, self._profil_libre = (_Profil(), _Profil())
        self._plein = _Plein()
        self._kicks_recents = []
        self._ton_libre = None
        self._periodes = []
        self._tempo_tenu = None
        self._mix_run = 0
        self._mix_prec = False
        self._retour_vu = None
        self._ton = None
        self._ecart_tempo = None
        self._mix_dure = 0
        if self._interne is not None:
            for m in self._interne:
                m.remettre()

    def temps(self, e: dict, amont: dict | None=None) -> None:
        rang = e.get('rang')
        if rang is None:
            return
        amont = amont if amont is not None else self._amont_interne(e)
        self._chroma(e, amont)
        self._periode(e)
        self._votes_du_temps(rang, e, amont)
        self._decider(rang, e)

    def temps_amont(self, e: dict, amont: dict) -> None:
        self.temps(e, amont)

    def etat(self) -> dict:
        indices = {'cause': self._cause, 'tonalite': self._ton, 'tonalite_libre': self._ton_libre, 'tempo_ecart': self._ecart_tempo, 'plein': dict(self._plein.dernieres), 'mix_temps': self._mix_dure, 'votes': {k: v[0] for k, v in self._votes.items()}}
        return {'change': self._change, 'pourquoi': self._pourquoi, 'indices': indices}

    def _amont_interne(self, e: dict) -> dict:
        if self._interne is None:
            import montee_mix
            import motifs
            self._interne = (motifs.Motifs(), montee_mix.MonteeMix())
        out = {}
        for m in self._interne:
            m.temps(e)
            out.update(m.etat())
        return out

    def _chroma(self, e: dict, amont: dict) -> None:
        t = e.get('debut')
        c = e.get('chroma_haut') or e.get('chroma')
        self._ton = None
        if t is None:
            return
        self._kicks_recents.append(1 if e.get('kicks') else 0)
        del self._kicks_recents[:-PLEIN_TEMPS]
        plein = sum(self._kicks_recents) >= PLEIN_MIN and (amont.get('montee') or 0.0) < MONTEE_MAX
        self._plein.pousse(e, plein)
        if c and len(c) == 12 and (sum(c) > 0):
            c = np.asarray(c, dtype=float)
            self._profil_net.pousse(t, c, plein)
            self._profil_libre.pousse(t, c, True)
        self._ton = self._profil_net.cosinus
        self._ton_libre = self._profil_libre.cosinus

    def _periode(self, e: dict) -> None:
        t, p = (e.get('debut'), e.get('periode'))
        self._ecart_tempo = None
        if t is None:
            return
        if p and p > 0:
            self._periodes.append((t, float(p)))
        while self._periodes and self._periodes[0][0] < t - MEMOIRE_S:
            self._periodes.pop(0)
        maintenant = [v for u, v in self._periodes if u > t - TEMPO_FENETRE_S]
        avant = [v for u, v in self._periodes if t - TEMPO_FENETRE_S - TEMPO_REFERENCE_S < u <= t - TEMPO_FENETRE_S]
        couvert = self._periodes[0][0] <= t - TEMPO_FENETRE_S - TEMPO_REFERENCE_MIN_S if self._periodes else False
        ecart = False
        if len(maintenant) >= 4 and avant and couvert:
            ref, m = (float(np.median(avant)), float(np.median(maintenant)))
            rapport = m / ref if ref > 0 else 1.0
            q1, q3 = np.percentile(maintenant, [25, 75])
            stable = q3 - q1 <= TEMPO_STABLE * m
            octave = any((abs(rapport / o - 1.0) < TEMPO_OCTAVE for o in (2.0, 0.5)))
            self._ecart_tempo = round(rapport - 1.0, 4)
            ecart = abs(rapport - 1.0) > TEMPO_ECART and stable and (not octave)
        if ecart:
            if self._tempo_tenu is None:
                self._tempo_tenu = t
        else:
            self._tempo_tenu = None

    def _votes_du_temps(self, rang: int, e: dict, amont: dict) -> None:
        t = e.get('debut')
        if t is None:
            return
        mix = bool(amont.get('mix'))
        if mix:
            self._mix_run += 1
        else:
            if self._mix_prec and self._mix_run >= MIX_MIN_TEMPS:
                self._votes['mix'] = (rang, 'mix', t)
            self._mix_run = 0
        self._mix_dure = self._mix_run
        self._mix_prec = mix
        retour, depuis = (amont.get('silence_retour'), amont.get('silence_depuis'))
        if retour is not None and retour != self._retour_vu:
            self._retour_vu = retour
            if depuis is not None and retour - depuis >= SILENCE_MIN_TEMPS:
                self._votes['silence'] = (rang, 'silence', t)
        if self._tempo_tenu is not None and t - self._tempo_tenu >= TEMPO_TENU_S:
            self._votes['tempo'] = (rang, 'tempo', t)
        if self._profil_net.depuis is not None:
            self._votes.pop('tonalite_libre', None)
            self._votes['tonalite'] = (rang, 'tonalite', t)
        elif self._profil_libre.depuis is not None and 'tonalite' not in self._votes:
            self._votes['tonalite_libre'] = (rang, 'tonalite', t)
        for k in self._plein.tenus():
            self._votes[k] = (rang, k, t)

    def _decider(self, rang: int, e: dict) -> None:
        t = e.get('debut')
        for k in [k for k, v in self._votes.items() if t is not None and t - v[2] > VOTE_S]:
            del self._votes[k]
        if self._derniere_s is not None and t is not None and (t - self._derniere_s < MIN_ENTRE_S):
            return
        familles = {}
        for k in self._votes:
            f = FAMILLE.get(k, k)
            familles[f] = max(familles.get(f, 0.0), POIDS[k])
        score = sum(familles.values())
        if score < SEUIL:
            return
        if 'silence' not in self._votes and self._plein.meme_kick():
            self._votes = {}
            return
        mots = {'mix': 'a mix ended', 'silence': 'silence, then the sound came back', 'tempo': 'the tempo changed and stayed', 'tonalite': 'the key no longer matches', 'timbre': 'the full sound no longer matches', 'kick': 'the kick sounds different'}
        causes = sorted(self._votes, key=lambda k: self._votes[k][0])
        causes = list(dict.fromkeys((k.replace('_libre', '').replace('ton_plein', 'tonalite') for k in causes)))
        self._change, self._cause = (rang, causes[0] if len(causes) == 1 else '+'.join(causes))
        self._pourquoi = ' + '.join((mots[k] for k in causes))
        self._derniere_s = t if t is not None else 0.0
        self._votes = {}
        self._profil_net.vider()
        self._profil_libre.vider()
        self._plein.vider()
        self._periodes = []
        self._tempo_tenu = None
