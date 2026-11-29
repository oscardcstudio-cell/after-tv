import json
import os
import random
import threading
import urllib.request
SITE = 'https://odcstudio.fr/after-tv/'
AGENT = {'User-Agent': 'after-tv-touchdesigner'}
MOODS = ('tout', 'house', 'techno')

def _lit(url: str, delai: float=20.0) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=delai) as r:
        return r.read()

def catalogue(dossier: str | None=None, lire=_lit) -> tuple[dict, str]:
    copie = os.path.join(dossier, 'catalogue.json') if dossier else None
    try:
        medias = json.loads(lire(SITE + 'config.json')).get('medias')
        if not medias:
            raise ValueError('config.json has no media address')
        m = json.loads(lire(SITE + 'manifest.json'))
        if not m.get('loops'):
            raise ValueError('empty manifest')
        if copie:
            os.makedirs(dossier, exist_ok=True)
            with open(copie, 'w', encoding='utf-8') as fh:
                json.dump({'medias': medias, 'manifeste': m}, fh, ensure_ascii=False)
        return (m, medias)
    except Exception:
        if copie and os.path.exists(copie):
            with open(copie, encoding='utf-8') as fh:
                c = json.load(fh)
            return (c['manifeste'], c['medias'])
        raise

def texte(loop: dict) -> str:
    morceaux = [loop.get('nom'), loop.get('theme'), loop.get('mood'), loop.get('vitesse'), *(loop.get('styles') or []), *(loop.get('roles') or []), *(loop.get('tags') or [])]
    return ' '.join((str(m) for m in morceaux if m)).lower()

def choisit(manifeste: dict, nombre: int=12, mood: str='tout', recherche: str='', graine: int | None=0) -> list[dict]:
    mots = [m for m in (recherche or '').lower().split() if m]
    gardees = []
    for l in manifeste.get('loops') or []:
        if not l.get('video') or l.get('nsfw'):
            continue
        if mood in ('house', 'techno') and l.get('mood') not in (mood, 'les deux', None, ''):
            continue
        t = texte(l)
        if all((m in t for m in mots)):
            gardees.append(l)
    gardees.sort(key=lambda l: (l.get('colonne') or 0, l.get('id') or ''))
    n = max(0, int(nombre))
    if n >= len(gardees):
        return gardees
    return sorted(random.Random(graine).sample(gardees, n), key=lambda l: l.get('colonne') or 0)

def _local(loop: dict) -> str:
    return 'loops/' + str(loop['id']) + '.mp4'

def ecrit_manifeste(dossier: str, loops: list[dict]) -> str:
    sortie = []
    for l in loops:
        e = {k: v for k, v in l.items() if k not in ('video_hd', 'vignette', 'fichier')}
        e['video'] = _local(l)
        sortie.append(e)
    chemin = os.path.join(dossier, 'manifest.json')
    with open(chemin + '.part', 'w', encoding='utf-8') as fh:
        json.dump({'version': 1, 'source': SITE + 'library.html', 'loops': sortie}, fh, ensure_ascii=False)
    os.replace(chemin + '.part', chemin)
    return chemin

def _present(chemin: str, octets) -> bool:
    return os.path.exists(chemin) and (not octets or os.path.getsize(chemin) == octets)

def telecharge(url: str, chemin: str, lire=_lit) -> None:
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin + '.part', 'wb') as fh:
        fh.write(lire(url, 120.0))
    os.replace(chemin + '.part', chemin)

class Telechargement:

    def __init__(self, dossier: str, nombre: int=12, mood: str='tout', recherche: str='', graine: int | None=0, lire=_lit):
        self.dossier, self.nombre, self.mood = (dossier, nombre, mood)
        self.recherche, self.graine, self.lire = (recherche, graine, lire)
        self._verrou = threading.Lock()
        self.lignes: list[list[str]] = []
        self.message = 'ready'
        self.fini = False
        self.manifeste = ''
        self._fil = None
        self._noms_en = None

    @property
    def noms_en(self) -> dict:
        if self._noms_en is None:
            try:
                self._noms_en = json.loads(self.lire(SITE + 'library.json')).get('noms_en') or {}
            except Exception:
                self._noms_en = {}
        return self._noms_en

    def lance(self) -> 'Telechargement':
        self._fil = threading.Thread(target=self.fait, name='after-tv-library', daemon=True)
        self._fil.start()
        return self

    def _dit(self, message: str) -> None:
        with self._verrou:
            self.message = message

    def etat(self) -> dict:
        with self._verrou:
            return {'message': self.message, 'fini': self.fini, 'manifeste': self.manifeste, 'lignes': [list(x) for x in self.lignes]}

    def fait(self) -> str:
        try:
            self._dit('reading the online catalogue')
            m, medias = catalogue(self.dossier, self.lire)
            choix = [dict(l, nom=n) if (n := self.noms_en.get(str(l.get('id')))) else l for l in choisit(m, self.nombre, self.mood, self.recherche, self.graine)]
            if not choix:
                self._dit(f"no loop for '{self.recherche}' ({self.mood})")
                return ''
            with self._verrou:
                self.lignes = [[str(l['id']), str(l.get('nom') or ''), 'waiting'] for l in choix]
            faites = []
            for i, l in enumerate(choix):
                chemin = os.path.join(self.dossier, *_local(l).split('/'))
                statut = 'already here'
                try:
                    if not _present(chemin, l.get('octets')):
                        self._dit(f"{i + 1}/{len(choix)}: {l.get('nom')}")
                        telecharge(medias.rstrip('/') + '/' + l['video'], chemin, self.lire)
                        statut = 'downloaded'
                    faites.append(l)
                except Exception as e:
                    statut = f'error {type(e).__name__}'
                with self._verrou:
                    self.lignes[i][2] = statut
            if not faites:
                self._dit('no loop downloaded (network?)')
                return ''
            chemin = ecrit_manifeste(self.dossier, faites)
            with self._verrou:
                self.manifeste = chemin
            self._dit(f'{len(faites)} loops ready')
            return chemin
        except Exception as e:
            self._dit(f'error: {type(e).__name__} {e}')
            return ''
        finally:
            with self._verrou:
                self.fini = True
