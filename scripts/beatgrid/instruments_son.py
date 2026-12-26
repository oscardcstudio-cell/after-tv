# Détecte à chaque temps la présence d'une basse, d'un synthé mélodique et d'une nappe, avec lissage et temps de tenue. Chargé par l'écoute de la page.
import numpy as np
BANDE_GRAVE = 0
BANDES_MEDIUM = slice(2, 7)
BANDES_NAPPE = slice(4, 11)
GAP_AVANT_S = 0.03
GAP_APRES_S = 0.14
GAP_MIN_TRAMES = 4
BASSE_INCLINAISON_DB = 5.0
BASSE_GRAVE_MIN_DB = -35.0
NOTE_SURE = 0.25
MELODIE_TEMPS = 8
MELODIE_SURES = 6
LEAD_MEDIUM_MIN_DB = -55.0
SUST_MIN = -7.0
STAB_MIN = 0.8
TOP3_MIN = 0.55
NAPPE_MEDIUM_MIN_DB = -50.0
LISSAGE = 0.4
SEUILS = {'basse': 0.6, 'synthe1': 0.6, 'synthe2': 0.6}
LACHER = 0.5
TENUE = {'basse': 2, 'synthe1': 2, 'synthe2': 3}
COUCHES = ('basse', 'synthe1', 'synthe2')

def _cos(a, b) -> float:
    n = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(a @ b) / n if n > 0 else 0.0

def _db_moyen(m: np.ndarray) -> np.ndarray:
    return 10.0 * np.log10(np.mean(10.0 ** (m / 10.0), axis=1) + 1e-12)

class InstrumentsSon:

    def __init__(self):
        self.remettre()

    def remettre(self) -> None:
        self.niveaux = {c: 0.0 for c in COUCHES}
        self._tenue = {c: 0 for c in COUCHES}
        self._dites = {c: False for c in COUCHES}
        self._sures: list = []
        self._accords: list = []
        self.mesures: dict = {}

    def _trames(self, e: dict):
        tr = e.get('trames') or []
        if len(tr) < 2 * GAP_MIN_TRAMES:
            return (None, None)
        t = np.array([a for a, _ in tr], dtype=float)
        m = np.array([b for _, b in tr], dtype=float)
        return (t - e['debut'], m)

    def _inclinaison(self, e: dict, rel, m):
        libre = np.ones(len(rel), dtype=bool)
        for k in e.get('kicks') or []:
            libre &= ~((rel >= k - GAP_AVANT_S) & (rel < k + GAP_APRES_S))
        if libre.sum() < GAP_MIN_TRAMES:
            return (None, None)
        g = m[libre].mean(axis=0)
        return (float(g[BANDE_GRAVE]), float(g[BANDE_GRAVE] - g[BANDES_MEDIUM].mean()))

    def _lead(self, chroma) -> bool:
        sure = int(np.argmax(chroma)) if chroma is not None and max(chroma) >= NOTE_SURE else None
        self._sures = (self._sures + [sure])[-MELODIE_TEMPS:]
        vues = [n for n in self._sures if n is not None]
        return len(self._sures) >= MELODIE_TEMPS and len(vues) >= MELODIE_SURES and (len(set(vues)) >= 2)

    def _nappe(self, chroma, m) -> bool:
        mid = _db_moyen(m[:, BANDES_NAPPE])
        sust = float(np.percentile(mid, 20) - np.percentile(mid, 90))
        stab = _cos(chroma, np.mean(self._accords[-3:], axis=0)) if len(self._accords) >= 3 else 0.0
        top3 = float(np.sort(chroma)[-3:].sum())
        self.mesures.update(sust=sust, stab=stab, top3=top3)
        return float(np.median(mid)) >= NAPPE_MEDIUM_MIN_DB and sust >= SUST_MIN and (stab >= STAB_MIN) and (top3 >= TOP3_MIN)

    def temps(self, e: dict) -> None:
        rel, m = self._trames(e)
        if m is None:
            return
        chroma = e.get('chroma_haut') or e.get('chroma')
        chroma = np.asarray(chroma, dtype=float) if chroma is not None else None
        medium = float(np.median(_db_moyen(m[:, BANDES_MEDIUM])))
        grave, incl = self._inclinaison(e, rel, m)
        basse = grave is not None and grave >= BASSE_GRAVE_MIN_DB and (incl >= BASSE_INCLINAISON_DB)
        lead = nappe = False
        if chroma is not None and chroma.sum() > 0:
            lead = self._lead(chroma) and medium >= LEAD_MEDIUM_MIN_DB
            nappe = self._nappe(chroma, m)
            self._accords = (self._accords + [chroma])[-8:]
        else:
            self._sures = (self._sures + [None])[-MELODIE_TEMPS:]
        self.mesures.update(grave=grave, inclinaison=incl, medium=medium)
        for c, vu in zip(COUCHES, (basse, lead, nappe)):
            self.niveaux[c] = (1 - LISSAGE) * self.niveaux[c] + LISSAGE * (1.0 if vu else 0.0)
            n = self.niveaux[c]
            self._tenue[c] = self._tenue[c] + 1 if n >= SEUILS[c] else 0
            self._dites[c] = self._tenue[c] >= TENUE[c] or (self._dites[c] and n >= SEUILS[c] * LACHER)

    def etat(self) -> dict:
        return {'instruments': [c for c in COUCHES if self._dites[c]], 'instruments_niveaux': {c: round(v, 3) for c, v in self.niveaux.items()}, 'instruments_seuils': dict(SEUILS)}
