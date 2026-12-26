# Demande à Last.fm les tags d'un morceau reconnu, ou de son artiste, écarte le bruit et en tire les champs d'ambiance. Importé par morceau.py.
import json
import re
import urllib.parse
import urllib.request
import rym
API = 'https://ws.audioscrobbler.com/2.0/'
POIDS_MIN = 10
TAGS_MAX = 12
BRUIT = {'seen live', 'favorites', 'favourite', 'favorite', 'favourites', 'my favorite', 'awesome', 'love it', 'loved', 'good', 'great', 'best', 'cool', 'beautiful', 'amazing', 'spotify', 'albums i own', 'under 2000 listeners'}

def _json(url: str, delai: float=6.0):
    req = urllib.request.Request(url, headers={'User-Agent': 'vj-rien/1.0 (outil de VJ)', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=delai) as resp:
        return json.loads(resp.read().decode('utf-8'))

def _lis(reponse) -> list[tuple[str, int]]:
    tags = ((reponse or {}).get('toptags') or {}).get('tag') or []
    tags = [tags] if isinstance(tags, dict) else tags
    out = []
    for t in tags:
        nom = str((t or {}).get('name') or '').strip().lower()
        try:
            poids = int(t.get('count') or 0)
        except (TypeError, ValueError):
            poids = 0
        if nom and poids >= POIDS_MIN and (nom not in BRUIT) and (not re.fullmatch('\\d{2,4}s?', nom)):
            out.append((nom, poids))
    return out[:TAGS_MAX]

def tags(m: dict, cle: str, lire=None) -> dict:
    lire = lire or (lambda url: _json(url))
    artiste = re.split('\\s*(?:,|&| feat\\.?| ft\\.?)\\s*', str(m.get('artiste') or ''))[0].strip()
    titre = re.sub('[\\(\\[][^\\)\\]]*[\\)\\]]', ' ', str(m.get('titre') or '')).strip()
    if not artiste:
        return {}
    base = {'api_key': cle, 'format': 'json', 'autocorrect': 1, 'artist': artiste}
    trouves, de = ([], None)
    if titre:
        trouves, de = (_lis(lire(API + '?' + urllib.parse.urlencode(dict(base, method='track.gettoptags', track=titre)))), 'morceau')
    if not trouves:
        trouves, de = (_lis(lire(API + '?' + urllib.parse.urlencode(dict(base, method='artist.gettoptags')))), 'artiste')
    if not trouves:
        return {}
    return {'tags_lastfm': [n for n, _ in trouves], 'tags_lastfm_de': de, **rym.champ(trouves)}
