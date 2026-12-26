# Croise le manifeste en ligne avec les tags locaux et les identifiants Drive, et écrit un JSON : originaux, noms anglais et clips réservés aux adultes. Aussi appelé par le script de déploiement.
# Lancer : python scripts/aftertv/bibliotheque.py <manifeste.json> <sortie.json>
import json
import ntpath
import os
import sys
import unicodedata
ICI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(ICI, '..', '..'))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(REPO, 'scripts', 'beatgrid'))
from noms_publics import NOMS_PUBLICS, nom_public
import etiquettes as E
import live
TAGS = os.path.join(REPO, 'scripts', 'beatgrid', 'tags.json')
DRIVE = os.path.join(REPO, 'scripts', 'beatgrid', 'drive_ids.json')
NOMS_EN = os.path.join(ICI, 'noms_en.json')
DOSSIER = 'videos converties classées par genre'
THEMES_PRIVES = {'du cul'}
VIDEO = {'.mov', '.mp4', '.avi', '.mkv', '.webm', '.m4v'}
CHAMPS = ('mood', 'roles', 'vitesse', 'loop', 'one_shot', 'mask', 'old', 'compo_nom')

def theme(path: str) -> str:
    q = path.replace('/', '\\').split('\\')
    i = next((k for k, x in enumerate(q) if DOSSIER in x.lower()), None)
    if i is None or i + 2 >= len(q):
        return ''
    return q[i + 1].lower()

def _stem(path: str) -> str:
    return os.path.splitext(ntpath.basename(path))[0]

def nom_en(nom: str, noms_en: dict) -> str | None:
    en = noms_en.get(unicodedata.normalize('NFC', nom or ''))
    return en if en and en != nom else None

def est_nsfw(tag: dict, path: str) -> bool:
    return live.est_nsfw(tag) or theme(path) in THEMES_PRIVES

def _renommee(tag: dict, path: str) -> bool:
    return any(((n or '').strip().lower() in NOMS_PUBLICS for n in (tag.get('name'), _stem(path))))

def entree_nsfw(tag: dict, path: str, drive_id: str) -> dict:
    e = {'id': 'nsfw-' + drive_id, 'nom': nom_public(tag.get('name') or _stem(path)), 'theme': theme(path), 'nsfw': 1, 'original': drive_id}
    if isinstance(tag.get('column'), int):
        e['colonne'] = tag['column']
    for k in CHAMPS:
        if k in tag:
            e[k] = tag[k]
    if tag.get('mood') in (None, '', 'les deux') and (tag.get('styles') or {}).get('humeur'):
        e['mood'] = tag['styles']['humeur']
    t = E.etiquettes(tag)
    if t:
        e['tags'] = t
    st = sorted(live.familles_effectives(tag)) if tag.get('styles') or tag.get('styles_pose') else []
    if st:
        e['styles'] = st
    return e

def construit(manifeste: dict | None, clips: dict, drive: dict, noms_en: dict | None=None) -> dict:
    ids = drive.get('ids') or {}
    noms_en = {unicodedata.normalize('NFC', k): v for k, v in (noms_en or {}).items()}
    par_loop = {}
    for path, tag in clips.items():
        if not isinstance(tag, dict) or est_nsfw(tag, path) or _renommee(tag, path):
            continue
        for n in {tag.get('name'), _stem(path)}:
            if n:
                par_loop.setdefault((tag.get('column'), nom_public(n)), path)
    originaux, anglais = ({}, {})
    for loop in (manifeste or {}).get('loops', []):
        en = nom_en(loop.get('nom'), noms_en)
        if en and loop.get('id'):
            anglais[loop['id']] = en
        path = par_loop.get((loop.get('colonne'), loop.get('nom')))
        if path and ids.get(path) and loop.get('id'):
            originaux[loop['id']] = ids[path]
    nsfw = []
    for path, tag in clips.items():
        if not isinstance(tag, dict) or os.path.splitext(path)[1].lower() not in VIDEO:
            continue
        if est_nsfw(tag, path) and ids.get(path):
            e = entree_nsfw(tag, path, ids[path])
            en = nom_en(e['nom'], noms_en)
            if en:
                e['nom_en'] = en
            nsfw.append(e)
    nsfw.sort(key=lambda e: (e.get('colonne', 10 ** 6), e['nom']))
    return {'version': 1, 'originaux': originaux, 'noms_en': anglais, 'nsfw': nsfw}

def charge(path: str) -> dict:
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}

def bibliotheque(manifeste: dict | None, tags_path: str=TAGS, drive_path: str=DRIVE, noms_path: str=NOMS_EN) -> dict:
    return construit(manifeste, charge(tags_path).get('clips') or {}, charge(drive_path), charge(noms_path))
if __name__ == '__main__':
    m = charge(sys.argv[1])
    b = bibliotheque(m)
    with open(sys.argv[2], 'w', encoding='utf-8') as fh:
        json.dump(b, fh, ensure_ascii=False, separators=(',', ':'))
    print(f"{len(b['originaux'])} originaux, {len(b['nsfw'])} NSFW")
