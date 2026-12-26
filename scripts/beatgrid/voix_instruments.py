# Lisse les scores d'un classifieur audio pour dire s'il y a du chant ou de la parole, puis oriente le choix des clips (visages, plans larges, mouvements). Importé par l'écoute de la page.
CHANT = {'Singing', 'Male singing', 'Female singing', 'Child singing', 'Synthetic singing', 'Rapping', 'Choir', 'Humming', 'Chant', 'Vocal music', 'A capella', 'Yodeling'}
PAROLE = {'Speech', 'Narration, monologue', 'Conversation', 'Male speech, man speaking', 'Female speech, woman speaking'}
CLASSES = CHANT | PAROLE
LISSAGE = 0.3
SEUIL_VOIX = 0.08
LACHER = 0.6
TENUE = 2

def _max(scores: dict, classes: set) -> float:
    return max((float(scores.get(c, 0.0)) for c in classes), default=0.0)

class VoixInstruments:

    def __init__(self):
        self.niveaux = {'chant': 0.0, 'parole': 0.0}
        self._voix = None
        self._tenue = {k: 0 for k in self.niveaux}

    def _tient(self, k: str, seuil: float, deja: bool) -> bool:
        n = self.niveaux[k]
        self._tenue[k] = self._tenue[k] + 1 if n >= seuil else 0
        return self._tenue[k] >= TENUE or (deja and n >= seuil * LACHER)

    def seconde(self, scores: dict) -> None:
        brut = {'chant': _max(scores, CHANT), 'parole': _max(scores, PAROLE)}
        for k, x in brut.items():
            self.niveaux[k] = (1 - LISSAGE) * self.niveaux[k] + LISSAGE * x
        tient = {k: self._tient(k, SEUIL_VOIX, self._voix == k) for k in ('chant', 'parole')}
        dites = [k for k in ('chant', 'parole') if tient[k]]
        self._voix = max(dites, key=lambda k: self.niveaux[k]) if dites else None

    def etat(self) -> dict:
        return {'voix': self._voix, 'niveaux': {k: round(v, 3) for k, v in self.niveaux.items()}}

def _p(poids: float, **regle) -> dict:
    return {**regle, 'poids': poids}

def vers_tags(etat: dict) -> dict:
    t = {}
    if etat.get('voix'):
        t['cadre.echelle'] = _p(0.5, dans=['visage', 'full body', 'mi-hauteur'])
        t['contenu.sujet'] = _p(0.5, dans=['visage', 'personne', 'danse', 'foule', 'œil'])
    if 'synthe2' in (etat.get('instruments') or []):
        t['vitesse'] = _p(0.5, dans=['lent'])
        t.setdefault('cadre.echelle', _p(0.4, dans=['plan large']))
        t['mouvement.mvt'] = _p(0.3, dans=['matière', 'panoramique', 'montée-descente', 'zoom avant', 'zoom arrière'])
    return t

def fusion(*propositions: dict) -> dict:
    out = {}
    for p in propositions:
        for cle, regle in (p or {}).items():
            if cle not in out or regle.get('poids', 0) > out[cle].get('poids', 0):
                out[cle] = regle
    return out
