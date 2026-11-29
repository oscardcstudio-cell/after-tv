import json
import os
from aftertv_td import bibliotheque as B
from aftertv_td import manifeste
LOOPS = [{'id': 'a1', 'video': 'loops/a1.mp4', 'nom': 'tunnel bleu', 'mood': 'techno', 'colonne': 3, 'theme': 'animation', 'tags': ['couleur:bleu'], 'roles': ['drop'], 'octets': 4, 'duree_s': 8.0}, {'id': 'b2', 'video': 'loops/b2.mp4', 'nom': 'danse', 'mood': 'house', 'colonne': 1, 'theme': 'films', 'tags': ['sujet:personne'], 'roles': ['break'], 'octets': 4, 'duree_s': 9.0}, {'id': 'c3', 'video': 'loops/c3.mp4', 'nom': 'fumee', 'mood': 'les deux', 'colonne': 2, 'theme': 'matiere', 'tags': ['couleur:noir et blanc'], 'roles': ['drop'], 'octets': 4, 'duree_s': 7.0, 'video_hd': 'loops_hd/c3.mp4', 'vignette': 'vignettes/c3.jpg'}]

def faux_reseau(appels=None):

    def lire(url, delai=20.0):
        if appels is not None:
            appels.append(url)
        if url.endswith('config.json'):
            return json.dumps({'medias': 'https://medias.test/'}).encode()
        if url.endswith('manifest.json'):
            return json.dumps({'version': 1, 'loops': LOOPS}).encode()
        if url.endswith('library.json'):
            return json.dumps({'noms_en': {'c3': 'smoke'}}).encode()
        return b'mp4!'
    return lire

def test_choix_mood_recherche_nombre():
    m = {'loops': LOOPS}
    assert [l['id'] for l in B.choisit(m, 10, 'techno')] == ['c3', 'a1']
    assert [l['id'] for l in B.choisit(m, 10, 'tout', 'bleu')] == ['a1']
    assert [l['id'] for l in B.choisit(m, 10, 'tout', 'drop couleur')] == ['c3', 'a1']
    deux = B.choisit(m, 2, 'tout', '', graine=7)
    assert len(deux) == 2 and deux == B.choisit(m, 2, 'tout', '', graine=7)
    assert B.choisit(m, 10, 'tout', 'introuvable') == []

def test_lot_telecharge_et_ecrit_un_manifeste_pour_le_montage(tmp_path):
    appels = []
    lot = B.Telechargement(str(tmp_path), nombre=10, lire=faux_reseau(appels))
    chemin = lot.fait()
    e = lot.etat()
    assert e['fini'] and e['manifeste'] == chemin and (e['message'] == '3 loops ready')
    assert 'https://medias.test/loops/a1.mp4' in appels
    assert sorted(os.listdir(tmp_path / 'loops')) == ['a1.mp4', 'b2.mp4', 'c3.mp4']
    m = manifeste.charge(chemin)
    assert [l['colonne'] for l in m['loops']] == [1, 2, 3]
    assert all((os.path.exists(l['fichier']) for l in m['loops']))
    assert 'video_hd' not in m['loops'][1] and 'vignette' not in m['loops'][1]
    assert [l['nom'] for l in m['loops']] == ['danse', 'smoke', 'tunnel bleu']

    def hors_ligne(url, delai=20.0):
        raise OSError('pas de reseau')
    lot2 = B.Telechargement(str(tmp_path), nombre=10, lire=hors_ligne)
    assert lot2.fait() == chemin
    assert {l[2] for l in lot2.etat()['lignes']} == {'already here'}

def test_lot_sans_reseau_ni_copie_le_dit(tmp_path):

    def hors_ligne(url, delai=20.0):
        raise OSError('pas de reseau')
    lot = B.Telechargement(str(tmp_path), lire=hors_ligne)
    assert lot.fait() == ''
    assert lot.etat()['fini'] and lot.etat()['message'].startswith('error')

def test_montage_tourne_sur_les_loops_telechargees(tmp_path):
    from aftertv_td import briques
    chemin = B.Telechargement(str(tmp_path), nombre=10, lire=faux_reseau()).fait()
    mt = briques.Montage(manifeste.charge(chemin), graine=1)
    out = {}
    for i in range(400):
        out = mt.cuit(i * 0.12, None, briques.Entrees({'temps': 1.0, 'drop': 1.0, 'bpm': 125.0}, {'temps': 1}))
    assert out.get('c1_loop', -1) >= 0
    assert any((os.path.exists(r[1]) for r in mt.table))
