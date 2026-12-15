import os
import time
import numpy as np
from . import bibliotheque, briques, english, manifeste
REGLAGES = {'kick': {'Hits': 'predicted', 'Advance': 0.0}, 'grille': {'Bpm': 128.0, 'Phrase': 16}, 'sections': {'Source': 'sound', 'Linearbass': False}, 'oreille': {'Fine': True, 'Kick': 'sound'}, 'montage': {'Loops': '', 'Loopsfolder': '', 'Mood': 'all', 'Ear': ''}}
MENUS = {'sound': 'son', 'channels': 'canaux', 'channel': 'canal', 'all': 'tout', 'predicted': 'prevu', 'heard': 'entendu'}

def _par(comp, nom, defaut):
    p = getattr(getattr(comp, 'par', None), nom, None)
    if p is None:
        return defaut
    v = p.eval()
    return type(defaut)(v) if defaut is not None and v is not None and (not isinstance(defaut, str)) else v
ETATS: dict = {}

def _image():
    try:
        import td as _td
        return int(_td.absTime.frame)
    except Exception:
        return None

def _maintenant() -> float:
    try:
        import td as _td
        return float(_td.absTime.seconds)
    except Exception:
        return time.monotonic()

def reglages(comp, nom: str) -> dict:
    return {k: _par(comp, k, d) for k, d in REGLAGES[nom].items()}

def fabrique(nom: str, sr: int, r: dict, trouver=None):
    if nom == 'kick':
        return briques.Kick(sr, source=MENUS.get(r['Hits'], r['Hits']), avance_ms=float(r['Advance'] or 0.0))
    if nom == 'grille':
        return briques.Grille(sr, bpm=r['Bpm'] or 128.0, mesures_par_phrase=int(r['Phrase'] or 16))
    if nom == 'sections':
        return briques.Sections(sr, source=MENUS.get(r['Source'], r['Source']), grave_lineaire=bool(r['Linearbass']))
    if nom == 'oreille':
        return briques.oreille(sr, fine=bool(r['Fine']), kick=MENUS.get(r['Kick'], r['Kick']))
    if nom == 'montage':
        if not r['Loops']:
            return None
        return briques.Montage(manifeste.charge(r['Loops'], r['Loopsfolder'] or None), mood=MENUS.get(r['Mood'], r['Mood']))
    raise ValueError(f'brique inconnue : {nom}')

class Etat:

    def __init__(self, nom, sr, r, brique):
        self.nom, self.sr, self.reglages, self.brique = (nom, sr, r, brique)
        self.echantillons = 0
        self.dernieres: dict = {}
        self.image = None
        self.sortie: dict = {}

def _entrees(chop, etat: Etat) -> briques.Entrees:
    if chop is None or not getattr(chop, 'numChans', 0):
        return briques.AUCUNE
    tableau = chop.numpyArray()
    valeurs, evenements = ({}, {})
    for i, c in enumerate(chop.chans()):
        n, fin = briques.fronts(etat.dernieres.get(c.name), tableau[i])
        etat.dernieres[c.name] = fin
        nom = english.channel_fr(c.name)
        valeurs[nom] = fin
        evenements[nom] = n
    return briques.Entrees(valeurs, evenements)

def _ecrit_table(dat, lignes) -> None:
    if dat is None:
        return
    dat.clear()
    for ligne in lignes:
        dat.appendRow([str(x) for x in ligne])

def cuisson(scriptOp, nom: str | None=None, trouver=None) -> dict:
    comp = scriptOp.parent()
    nom = nom or english.brick_fr(_par(comp, 'Brick', ''))
    entrees_op = list(scriptOp.inputs)
    son = entrees_op[0] if entrees_op else None
    controle = entrees_op[1] if len(entrees_op) > 1 else None
    sr = int(son.rate) if son is not None and getattr(son, 'numChans', 0) else 44100
    r = reglages(comp, nom)
    cle = scriptOp.path
    etat = ETATS.get(cle)
    refaire = bool(scriptOp.storage.pop('refaire', False))
    if etat is None or etat.nom != nom or etat.reglages != r or (etat.sr != sr) or refaire:
        etat = Etat(nom, sr, r, fabrique(nom, sr, r))
        ETATS[cle] = etat
    b = etat.brique
    image = _image()
    if image is not None and image == etat.image:
        sortie = etat.sortie
    else:
        etat.image = image
        audio = None
        if son is not None and getattr(son, 'numChans', 0):
            audio = np.asarray(son.numpyArray(), dtype=np.float32)
            etat.echantillons += audio.shape[-1]
            t = etat.echantillons / sr
        else:
            t = _maintenant()
        entrees = _entrees(controle, etat)
        if b is None:
            sortie = {}
        elif nom == 'montage':
            sortie = b.cuit(t, None, entrees, oreille=_oreille_de(comp, r['Ear'], trouver))
        else:
            sortie = b.cuit(t, audio, entrees)
        etat.sortie = sortie
    scriptOp.clear()
    try:
        scriptOp.isTimeSlice = False
    except Exception:
        pass
    scriptOp.numSamples = 1
    for canal in b.canaux if b is not None else ():
        scriptOp.appendChan(english.channel(canal))[0] = float(sortie.get(canal, 0.0))
    if b is not None:
        _ecrit_table(comp.op('texts'), english.texts(b.textes.items()))
        if nom == 'montage':
            _ecrit_table(comp.op('layers'), [['layer', 'file', 'name', 'start']] + b.table)
    return sortie

def _oreille_de(comp, chemin: str, trouver=None):
    if not chemin:
        return None
    try:
        cible = (trouver or comp.op)(chemin)
        e = ETATS.get(cible.op('brick').path)
        return e.brique if e is not None and e.nom == 'oreille' else None
    except Exception:
        return None

def refaire(scriptOp) -> None:
    scriptOp.storage['refaire'] = True
LOTS: dict = {}

def dossier_library(comp) -> str:
    d = _par(comp, 'Folder', '')
    if d:
        return d
    try:
        import td as _td
        return os.path.join(_td.project.folder, 'aftertv_loops')
    except Exception:
        return os.path.abspath('aftertv_loops')

def library_lance(comp) -> 'bibliotheque.Telechargement | None':
    lot = LOTS.get(comp.path)
    if lot is not None and (not lot.fini):
        return lot
    lot = bibliotheque.Telechargement(dossier_library(comp), nombre=int(_par(comp, 'Count', 12)), mood=MENUS.get(_par(comp, 'Mood', 'all'), 'tout'), recherche=_par(comp, 'Search', ''), graine=int(_par(comp, 'Seed', 0)))
    LOTS[comp.path] = lot
    return lot.lance()

def library_image(comp, trouver=None) -> dict | None:
    lot = LOTS.get(comp.path)
    if lot is None:
        return None
    e = lot.etat()
    vu = getattr(lot, '_vu', None)
    if vu == (e['message'], e['fini'], [l[2] for l in e['lignes']]):
        return e
    lot._vu = (e['message'], e['fini'], [l[2] for l in e['lignes']])
    _ecrit_table(comp.op('loops'), [['id', 'name', 'status']] + e['lignes'])
    _ecrit_table(comp.op('texts'), [['status', e['message']]])
    if e['fini'] and e['manifeste']:
        comp.par.Manifest = e['manifeste']
        cible = _par(comp, 'Montage', '')
        if cible:
            try:
                m = (trouver or comp.op)(cible)
                m.op('brick').storage['refaire'] = True
            except Exception:
                pass
    return e
