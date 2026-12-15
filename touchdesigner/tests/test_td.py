import os
import tempfile
import numpy as np
from aftertv_td import briques, english, td
from conftest import BPM, SR, images, morceau
import faux_td
ICI = os.path.dirname(os.path.abspath(__file__))
DOSSIER_TD = os.path.dirname(ICI)

def construit(with_demo=True):
    os.environ['AFTERTV_TOX'] = os.path.join(tempfile.gettempdir(), 'aftertv-tox')
    td.ETATS.clear()
    noms, projet = faux_td.noms_td()
    chemin = os.path.join(DOSSIER_TD, 'build.py')
    g = dict(noms, __file__=chemin, __name__='build')
    src = open(chemin, encoding='utf-8').read().replace('from td import *', 'pass')
    exec(compile(src, chemin, 'exec'), g)
    return (projet, g)

def test_construit_fait_une_brique_par_module_et_les_enregistre():
    projet, g = construit()
    for nom in td.REGLAGES:
        en = english.bricks(nom)
        comp = projet.enfants['aftertv_' + en]
        assert comp.par.Brick.eval() == en
        assert comp.par.Tdfolder.eval() == DOSSIER_TD
        assert comp.sauve.endswith(os.path.join('aftertv-tox', f'aftertv_{en}.tox'))
        s = comp.enfants['brick']
        assert [i.name for i in s.inputs] == ['sound', 'control']
        assert comp.enfants['out1'].inputs == [s]
        assert 'aftertv.cuisson(scriptOp)' in comp.enfants['brick_callbacks'].text
        assert 'cook(force=True)' in comp.enfants['every_frame'].text
        for cle, defaut in td.REGLAGES[nom].items():
            assert getattr(comp.par, cle).eval() == defaut, (nom, cle)

def test_la_demo_branche_grille_oreille_montage_et_les_loops():
    projet, g = construit()
    d = projet.enfants['aftertv_demo']
    o, m = (d.enfants['aftertv_ear'], d.enfants['aftertv_montage'])
    assert o.enfants['sound'] is not None
    assert (o.enfants['sound'].par.connectorder.eval(), o.enfants['control'].par.connectorder.eval()) == (0, 1)
    assert 'aftertv_library' in m.par.Loops.expr and 'paths' in m.par.Loops.expr
    assert d.enfants['aftertv_library'].par.Montage.eval() == '../aftertv_montage'
    assert m.par.Ear.eval() == '../aftertv_ear'
    assert d.enfants['aftertv_grid'] in d.enfants['aftertv_kick'].inputs
    assert d.enfants['sound'].inputs == [d.enfants['sound_file'], d.enfants['sound_card']]
    assert 'c1_opacity' in d.enfants['opacity1'].par.opacity.expr
    assert "'file'" in d.enfants['layer1'].par.file.expr

def test_chemins_retrouve_les_loops_d_exemple():
    projet, g = construit()
    d = projet.enfants['aftertv_demo']
    ns = {'op': lambda c: type('M', (), {'module': type('C', (), {'_folder': staticmethod(lambda: DOSSIER_TD)})})}
    exec(d.enfants['paths'].text, ns)
    assert ns['tags']().endswith('tags.json') and os.path.exists(ns['tags']())
    assert os.path.isdir(ns['loops']()) and ns['first']().endswith('.mp4')

def test_les_callbacks_s_importent_dans_un_composant():
    projet, g = construit(with_demo=False)
    comp = projet.enfants['aftertv_kick']
    ns = {'parent': lambda: comp}
    exec(compile(comp.enfants['brick_callbacks'].text, 'brick_callbacks', 'exec'), ns)
    assert callable(ns['onCook'])

def test_le_tox_part_sans_chemin_et_se_retrouve(tmp_path):
    projet, g = construit(with_demo=False)
    comp = projet.enfants['aftertv_kick']
    vus = []
    comp.save = lambda chemin: vus.append(comp.par.Tdfolder.eval())
    g['save_tox'](comp)
    assert vus == [''] and comp.par.Tdfolder.eval() == DOSSIER_TD
    comp.par.Tdfolder = ''
    projet_td = type('P', (), {'folder': os.path.dirname(DOSSIER_TD)})
    ns = {'parent': lambda: comp, 'project': projet_td}
    exec(compile(comp.enfants['brick_callbacks'].text, 'brick_callbacks', 'exec'), ns)
    assert ns['_d'] == DOSSIER_TD

def cuire(comp, son=None, controle=None):
    s = comp.enfants['brick']
    s._entrees = {0: son or faux_td.SourceCHOP([], SR), 1: controle or faux_td.SourceCHOP([], SR)}
    td.cuisson(s)
    fr = {english.channel(c): c for c in td.ETATS[s.path].brique.canaux} if td.ETATS[s.path].brique else {}
    return {fr.get(k, k): v[0] for k, v in s.sortie.items()}

def test_chaine_grille_puis_sections_image_par_image():
    projet, g = construit(with_demo=False)
    grille, sec = (projet.enfants['aftertv_grid'], projet.enfants['aftertv_sections'])
    grille.par.Bpm = BPM
    x, periode, temps = morceau(12, 8, 8, decalage_s=0.2)
    son = faux_td.SourceCHOP(['chan1', 'chan2'], SR)
    ctl = faux_td.SourceCHOP([english.channel(c) for c in briques.Grille.canaux], SR)
    bascules = []
    for t, bloc in images(x):
        son.tranche = np.stack([bloc, bloc])
        sg = cuire(grille, son)
        assert set(sg) == set(briques.Grille.canaux)
        sg = {english.channel(c): v for c, v in sg.items()}
        ctl.tranche = np.array([[sg[c]] for c in ctl.noms], dtype=np.float32)
        ss = cuire(sec, son, ctl)
        if ss['bascule']:
            bascules.append((int(ss['mesure']), 'break' if ss['break'] else 'drop'))
    assert {'switch', 'bar', 'bars_to_next'} <= set(sec.enfants['brick'].sortie)
    assert 'break' in [b for _, b in bascules] and bascules[-1][1] == 'drop', bascules
    textes = dict(sec.enfants['texts'].lignes)
    assert textes['section'] == 'drop'

def test_changer_un_reglage_refait_la_brique():
    projet, g = construit(with_demo=False)
    o = projet.enfants['aftertv_ear']
    son = faux_td.SourceCHOP(['chan1'], SR)
    son.tranche = np.zeros((1, 735), np.float32)
    assert any((k.startswith('fine_') for k in cuire(o, son)))
    o.par.Fine = False
    assert not any((k.startswith('fine_') for k in cuire(o, son)))

def test_le_montage_ecrit_ses_couches(exemples):
    projet, g = construit(with_demo=False)
    m = projet.enfants['aftertv_montage']
    m.par.Loops = os.path.join(exemples, 'tags.json')
    m.par.Loopsfolder = os.path.join(exemples, 'loops')
    ctl = faux_td.SourceCHOP(['beat', 'drop', 'kick_beat', 'bpm'], SR)
    for i in range(40):
        ctl.tranche = np.array([[1.0 if i % 2 else 0.0], [1.0], [1.0], [BPM]], np.float32)
        out = cuire(m, None, ctl)
    assert out['c1_loop'] >= 0
    lignes = m.enfants['layers'].lignes
    assert lignes[0] == ['layer', 'file', 'name', 'start'] and lignes[1][1].endswith('.mp4')

def test_une_brique_ne_cuit_qu_une_fois_par_image(monkeypatch):
    projet, g = construit(with_demo=False)
    k = projet.enfants['aftertv_kick']
    son = faux_td.SourceCHOP(['chan1'], SR)
    x, periode, temps = morceau(2, 0, 0)
    image = {'n': 0}
    monkeypatch.setattr(td, '_image', lambda: image['n'])
    coups = 0
    for t, bloc in images(x):
        image['n'] += 1
        son.tranche = bloc[None, :]
        a = cuire(k, son)
        son.tranche = np.zeros((1, 0), np.float32)
        b = cuire(k, son)
        assert a == b
        coups += a['kick']
    assert coups >= 6
    assert td.ETATS[k.enfants['brick'].path].echantillons == len(x) - len(x) % (SR // 60)

def test_la_grille_part_sans_kick():
    x = (0.05 * np.sin(2 * np.pi * 440 * np.arange(SR * 8) / SR)).astype(np.float32)
    gr = briques.Grille(SR, bpm=124.0)
    vus = sum((gr.cuit(t, b, briques.Entrees())['temps'] for t, b in images(x)))
    assert 6 <= vus <= 10, vus

def test_le_kick_prend_hits_et_advance():
    k = td.fabrique('kick', 44100, {'Hits': 'heard', 'Advance': 0.0})
    assert k.source == 'entendu' and k.prevue is None
    k = td.fabrique('kick', 44100, dict(td.REGLAGES['kick'], Advance=25.0))
    assert k.source == 'prevu' and k.prevue.avance_ms == 25.0
