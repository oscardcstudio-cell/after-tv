import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bibliotheque as B
G = 'X:\\VJ\\videos converties classées par genre\\'
CLIPS = {G + 'nature\\plage.mov': {'column': 1, 'name': 'plage', 'mood': 'house', 'roles': ['break'], 'nsfw': 0}, G + 'films\\juif mural.mov': {'column': 2, 'name': 'juif mural', 'nsfw': 0}, G + 'films\\secret.mov': {'column': 3, 'name': 'secret', 'nsfw': 1, 'roles': ['drop'], 'vitesse': 'lent', 'visuel': {'forme': {'forme': 'organique'}}}, G + 'du cul\\x.mov': {'column': 4, 'name': 'x', 'nsfw': 0}, G + 'du cul\\absent.mov': {'column': 5, 'name': 'absent', 'nsfw': 0}, G + 'films\\image.png': {'column': 6, 'name': 'image', 'nsfw': 1}}
DRIVE = {'ids': {G + 'nature\\plage.mov': 'ID1', G + 'films\\juif mural.mov': 'ID2', G + 'films\\secret.mov': 'ID3', G + 'du cul\\x.mov': 'ID4', G + 'films\\image.png': 'ID6'}}
MANIFESTE = {'loops': [{'id': 'h1', 'colonne': 1, 'nom': 'plage'}, {'id': 'h2', 'colonne': 2, 'nom': 'mural'}]}

def test_l_original_de_chaque_loop_en_ligne():
    b = B.construit(MANIFESTE, CLIPS, DRIVE)
    assert b['originaux'] == {'h1': 'ID1'}

def test_les_loops_nsfw_et_du_cul_avec_leurs_tags_sans_chemin():
    b = B.construit(MANIFESTE, CLIPS, DRIVE)
    assert [e['nom'] for e in b['nsfw']] == ['secret', 'x']
    s = b['nsfw'][0]
    assert s['original'] == 'ID3' and s['nsfw'] == 1 and (s['theme'] == 'films') and (s['colonne'] == 3)
    assert s['roles'] == ['drop'] and s['vitesse'] == 'lent' and ('forme:organique' in s['tags'])
    assert b['nsfw'][1]['theme'] == 'du cul'
    assert '\\' not in json.dumps(b) and 'F:' not in json.dumps(b)

def test_les_noms_en_anglais():
    noms = {'plage': 'beach', 'secret': 'secret', 'merè lumière': 'x'}
    m = {'loops': MANIFESTE['loops'] + [{'id': 'h3', 'colonne': 9, 'nom': 'x'}]}
    b = B.construit(m, CLIPS, DRIVE, {'plage': 'beach', 'secret': 'the secret'})
    assert b['noms_en'] == {'h1': 'beach'}
    assert b['nsfw'][0]['nom_en'] == 'the secret' and 'nom_en' not in b['nsfw'][1]
    assert B.nom_en('lumière', {'lumière': 'light'}) == 'light'
    assert B.nom_en('plage', noms) == 'beach' and B.nom_en('secret', noms) is None

def test_sans_manifeste_ni_fichiers():
    assert B.construit(None, {}, {}) == {'version': 1, 'originaux': {}, 'noms_en': {}, 'nsfw': []}
    assert B.bibliotheque(None, '/nulle/part.json', '/nulle/part.json')['nsfw'] == []
