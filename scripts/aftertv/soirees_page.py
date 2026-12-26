# Construit la liste des loops et la configuration d'une page de soirée à thème : ajoute les tags, met en avant les colonnes du thème et les loops en plus. Importé par le script de déploiement.
import os
REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
SOIREES = os.path.join(REPO, 'aftertv', 'soirees')
TAG_THEME = 'party:theme'
TAG_TOUS = 'party:all'

def manifeste_soiree(manifeste: dict, definition: dict) -> dict:
    theme = set(definition.get('colonnes_theme') or [])
    loops = []
    for e in manifeste.get('loops') or []:
        e = dict(e)
        tags = [t for t in e.get('tags') or [] if not t.startswith('party:')] + [definition['tag_tous']]
        if e.get('colonne') in theme:
            tags.append(definition['tag_theme'])
            e['mood'] = 'les deux'
        e['tags'] = tags
        loops.append(e)
    deja = {e['id'] for e in loops}
    loops += [e for e in definition.get('loops_en_plus') or [] if e['id'] not in deja]
    return {'version': manifeste.get('version', 1), 'loops': loops}

def config_page(nom: str, definition: dict) -> dict:
    return {'nom': nom, 'titre': definition['titre'], 'manifest': f'soirees/{nom}-manifest.json', 'tag_theme': definition['tag_theme'], 'tag_tous': definition['tag_tous'], 'filtre': definition.get('filtre'), 'adulte': bool(definition.get('adulte'))}
