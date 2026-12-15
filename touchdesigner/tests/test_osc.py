import importlib.util
import os
import threading
import numpy as np
import pytest
from conftest import BPM, SR, morceau
ICI = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('aftertv_osc', os.path.join(ICI, '..', 'osc', 'aftertv_osc.py'))
osc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(osc)

def test_la_chaine_envoie_break_drop_kick_et_textes(exemples):
    recus = []
    prog = osc.Programme(lambda a, v: recus.append((a, v)), bpm=BPM, fine=False, loops=os.path.join(exemples, 'tags.json'), dossier=os.path.join(exemples, 'loops'))
    x, periode, temps = morceau(12, 8, 8, decalage_s=0.2)
    for k in range(0, len(x) - osc.BLOC + 1, osc.BLOC):
        prog.bloc(x[k:k + osc.BLOC])
    adresses = {a for a, _ in recus}
    assert ('/aftertv/ear/break', 1.0) in recus and ('/aftertv/ear/drop', 1.0) in recus
    assert sum((1 for a, v in recus if a == '/aftertv/kick' and v == 1.0)) >= 60
    assert sum((1 for a, v in recus if a == '/aftertv/grid/beat' and v == 1.0)) >= 100
    assert ('/aftertv/grid/beat', 0.0) in recus
    assert any((a == '/aftertv/text/ear/part' and v == 'break' for a, v in recus))
    assert any((a == '/aftertv/text/montage/layer1' and str(v).endswith('.mp4') for a, v in recus))
    assert '/aftertv/montage/c1_loop' in adresses
    bpms = [v for a, v in recus if a == '/aftertv/grid/bpm']
    temps = sum((1 for a, v in recus if a == '/aftertv/grid/beat' and v == 1.0))
    assert len(bpms) <= temps + 2

def test_une_commande_de_touchdesigner_pose_le_tempo():
    prog = osc.Programme(lambda a, v: None, bpm=128.0, fine=False)
    prog.commande('bpm', 120.0)
    prog.bloc(np.zeros(osc.BLOC, np.float32))
    assert abs(prog.grille.clock.bpm - 120.0) < 1e-06

def test_de_bout_en_bout_en_udp(tmp_path):
    pytest.importorskip('pythonosc')
    from pythonosc.dispatcher import Dispatcher
    from pythonosc.osc_server import ThreadingOSCUDPServer
    recus = []
    d = Dispatcher()
    d.set_default_handler(lambda adr, *args: recus.append((adr, args)))
    serveur = ThreadingOSCUDPServer(('127.0.0.1', 0), d)
    port = serveur.server_address[1]
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    x, periode, temps = morceau(4, 0, 0)
    f = tmp_path / 'son.npy'
    np.save(f, x)
    try:
        assert osc.main(['--file', str(f), '--fast', '--port', str(port), '--listen', '0', '--bpm', str(BPM), '--no-fine']) == 0
    finally:
        import time
        time.sleep(0.3)
        serveur.shutdown()
    assert any((a == '/aftertv/kick' for a, _ in recus)), recus[:5]

def test_la_note_osc_est_la_melodie_comme_la_brique():
    from aftertv_td import briques
    notes = [(0.5, 69), (1.0, 72), (1.5, 76)]
    x = np.zeros(int(2.5 * SR), dtype=np.float32)
    for debut, h in notes:
        i, n = (int(debut * SR), int(0.4 * SR))
        t = np.arange(n) / SR
        f = 440.0 * 2 ** ((h - 69) / 12)
        x[i:i + n] += 0.3 * sum((np.sin(2 * np.pi * f * k * t) / k for k in range(1, 6)))
    recus = []
    prog = osc.Programme(lambda a, v: recus.append((a, v)), bpm=BPM, fine=False)
    for k in range(0, len(x) - osc.BLOC + 1, osc.BLOC):
        prog.bloc(x[k:k + osc.BLOC])
    impulsions = [v for a, v in recus if a == '/aftertv/note' and v == 1.0]
    assert len(impulsions) >= 3, [r for r in recus if r[0].startswith('/aftertv/note')]
    hauteurs = [v for a, v in recus if a == '/aftertv/note/pitch' and v]
    attaques = [v for a, v in recus if a == '/aftertv/note/onset']
    assert [round(h) for h in hauteurs] == [69, 72, 76]
    assert all((abs(a - d) <= 0.03 for a, (d, _h) in zip(attaques, notes))), attaques
    assert [v for a, v in recus if a == '/aftertv/note/pitch'][-1] == 0.0
    brique = briques.Kick(SR)
    departs = sum((brique.cuit((k + osc.BLOC) / SR, x[k:k + osc.BLOC])['note'] for k in range(0, len(x) - osc.BLOC + 1, osc.BLOC)))
    assert departs == 3

def test_les_coups_prevus_partent_avant_le_coup_et_les_entendus_apres():
    x, periode, temps = morceau(16, 4, 0)
    recus, horloge = ([], [0.0])
    prog = osc.Programme(lambda a, v: recus.append((horloge[0], a, v)), bpm=BPM, fine=False)
    for k in range(0, len(x) - osc.BLOC + 1, osc.BLOC):
        horloge[0] = (k + osc.BLOC) / SR
        prog.bloc(x[k:k + osc.BLOC])
    kicks = np.array([a for i, a in enumerate(temps) if i // 4 < 16])
    fin_drop = 16 * 4 * periode

    def ecarts(adresse):
        return np.array([kicks[np.argmin(np.abs(kicks - t))] - t for t, a, v in recus if a == adresse and v == 1.0 and (t < fin_drop - 0.05)])
    prevus = ecarts('/aftertv/kick/predicted')
    infos = [(t, v) for t, a, v in recus if a == '/aftertv/kick/info' and t < fin_drop - 0.05]
    entendus = np.array([kicks[np.argmin(np.abs(kicks - t))] - t for t, v in infos if v[0] == 0.0])
    assert len(prevus) >= 30, len(prevus)
    assert np.all(prevus >= -0.003) and np.all(prevus <= osc.BLOC / SR + 0.01), prevus
    assert np.all(entendus < 0)
    instants = sorted((v[1] for t, v in infos))
    assert all((b - a > 0.2 for a, b in zip(instants, instants[1:])))
    armes = [(t, v) for t, a, v in recus if a == '/aftertv/kick/armed']
    assert any((v == 1.0 for _t, v in armes)) and armes[-1][1] == 0.0
    assert not [t for t, a, v in recus if a == '/aftertv/kick/predicted' and v and (t > fin_drop + 0.05)]

def _flux(recus_osc, **kw):
    x, periode, temps = morceau(8, 4, 4)
    prog = osc.Programme(recus_osc, bpm=BPM, fine=False, **kw)
    for k in range(0, len(x) - osc.BLOC + 1, osc.BLOC):
        prog.bloc(x[k:k + osc.BLOC])
    return (prog, temps)

def test_un_coup_par_impulsion_avec_son_info():
    recus = []
    x, periode, temps = morceau(16, 0, 0)
    prog = osc.Programme(lambda a, v: recus.append((a, v)), bpm=BPM, fine=False)
    for k in range(0, len(x) - osc.BLOC + 1, osc.BLOC):
        prog.bloc(x[k:k + osc.BLOC])
    pulses = [v for a, v in recus if a == '/aftertv/kick' and v == 1.0]
    infos = [v for a, v in recus if a == '/aftertv/kick/info']
    assert len(pulses) == len(infos) and all((isinstance(v, float) for a, v in recus if a == '/aftertv/kick'))
    assert 60 <= len(pulses) <= len(temps) // 1 and any((i[0] == 1.0 for i in infos)) and any((i[0] == 0.0 for i in infos))
    attaques = np.array(temps)
    assert all((np.min(np.abs(attaques - i[1])) < 0.05 for i in infos if i[1] < attaques[-1] + 0.1))
    instants = [i[1] for i in infos]
    assert all((b - a > 0.2 for a, b in zip(instants, instants[1:]))), "deux impulsions pour un meme coup, ou hors d'ordre"

def test_avance_150_ms_un_coup_une_impulsion_osc_et_midi():
    pytest.importorskip('mido')
    x, periode, temps = morceau(16, 0, 0)
    recus, port = ([], _FauxPort())
    prog = osc.Programme(lambda a, v: recus.append((a, v)), bpm=BPM, fine=False, avance_ms=150.0, midi=osc.SortieMidi(port, 'auto'))
    for k in range(0, len(x) - osc.BLOC + 1, osc.BLOC):
        prog.bloc(x[k:k + osc.BLOC])
    infos = [v for a, v in recus if a == '/aftertv/kick/info']
    pulses = [v for a, v in recus if a == '/aftertv/kick' and v == 1.0]
    assert any((i[0] == 1.0 for i in infos)) and len(pulses) == len(infos)
    instants = [i[1] for i in infos if i[1] < temps[-1] - 0.1]
    assert all((b - a > 0.2 for a, b in zip(instants, instants[1:]))), 'deux impulsions pour un meme coup'
    attaques = np.array(temps)
    assert all((np.min(np.abs(attaques - i[1])) < 0.05 for i in infos if i[1] < attaques[-1] + 0.1))
    notes = [m for m in port.messages if m.type == 'note_on' and m.channel == 9 and (m.note == 36)]
    assert len(notes) == len(infos)

def test_appariement_du_prevu_et_de_l_entendu():
    envoyes = []
    prog = osc.Programme(lambda a, v: envoyes.append((a, v)), bpm=BPM, fine=False)
    prog._coup('kick', True, 1.0, 1.0)
    prog._coup('kick', False, 1.05, 1.07)
    prog._coup('kick', False, 1.3, 1.37)
    prog._coup('kick', True, 2.0, 2.0)
    prog._coup('kick', False, 2.15, 2.2)
    assert [v for a, v in envoyes if a == '/aftertv/kick/info'] == [[1.0, 1.0], [0.0, 1.3], [1.0, 2.0], [0.0, 2.15]]

def test_deux_coups_dans_un_bloc_partent_tous():
    envoyes = []
    p2 = osc.Programme(lambda a, v: envoyes.append((a, v)), bpm=BPM, fine=False)
    p2.oreille.o._kicks = [9.0]
    p2.oreille.o._kicks_libre = [1.0, 1.004]
    p2._coups(1.0)
    assert [v for a, v in envoyes if a == '/aftertv/kick/info'] == [[0.0, 1.0], [0.0, 1.004]]
    assert [v for a, v in envoyes if a == '/aftertv/kick'] == [1.0, 1.0]

def test_osc_boucle():
    pytest.importorskip('pythonosc')
    import time
    from pythonosc.dispatcher import Dispatcher
    from pythonosc.osc_server import ThreadingOSCUDPServer
    from pythonosc.udp_client import SimpleUDPClient
    recus = []
    d = Dispatcher()
    d.set_default_handler(lambda adr, *args: recus.append((adr, list(args))))
    serveur = ThreadingOSCUDPServer(('127.0.0.1', 0), d)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    client = SimpleUDPClient('127.0.0.1', serveur.server_address[1])
    partis = []

    def envoie(adresse, v):
        v = list(v) if isinstance(v, (list, tuple)) else [v]
        partis.append((adresse, v))
        client.send_message(adresse, v)
        if len(partis) % 50 == 0:
            time.sleep(0.002)
    try:
        _flux(envoie)
        for _ in range(100):
            if len(recus) >= len(partis):
                break
            time.sleep(0.05)
    finally:
        serveur.shutdown()
    assert len(partis) > 200
    assert len(recus) == len(partis)
    for (a1, v1), (a2, v2) in zip(partis, recus):
        assert a1 == a2 and len(v1) == len(v2) and all((x == y if isinstance(x, str) else abs(x - y) <= 0.0001 * max(1.0, abs(x)) for x, y in zip(v1, v2)))
    assert any((a == '/aftertv/kick/info' and len(v) == 2 for a, v in recus))

def _melodie_son(notes, duree):
    x = np.zeros(int(duree * SR), dtype=np.float32)
    for debut, h in notes:
        i, n = (int(debut * SR), int(0.4 * SR))
        t = np.arange(n) / SR
        f = 440.0 * 2 ** ((h - 69) / 12)
        x[i:i + n] += 0.3 * sum((np.sin(2 * np.pi * f * k * t) / k for k in range(1, 6)))
    return x

def test_note_porte_la_hauteur():
    notes = [(0.5, 69), (1.0, 72), (1.5, 76)]
    x = _melodie_son(notes, 2.5)
    recus = []
    prog = osc.Programme(lambda a, v: recus.append((a, v)), bpm=BPM, fine=False)
    for k in range(0, len(x) - osc.BLOC + 1, osc.BLOC):
        prog.bloc(x[k:k + osc.BLOC])
    for debut, h in notes:
        attaque = [i for i, (a, v) in enumerate(recus) if a == '/aftertv/note/info' and abs(v[1] - debut) < 0.04]
        sure = [i for i, (a, v) in enumerate(recus) if a == '/aftertv/note/pitch' and v and (abs(v - h) < 0.5)]
        assert attaque and sure, (debut, h)
        assert attaque[0] < sure[0]
    pitch = [v for a, v in recus if a == '/aftertv/note/pitch' and v]
    assert all((isinstance(v, float) and abs(v - round(v)) < 0.3 for v in pitch))
    vel = [v for a, v in recus if a == '/aftertv/note/velocity' and v]
    assert len(vel) == len(pitch) and all((1 <= v <= 127 for v in vel))

class _FauxPort:

    def __init__(self):
        self.messages = []

    def send(self, msg):
        self.messages.append(msg)

def test_midi_batterie_et_melodie_sur_un_faux_port():
    pytest.importorskip('mido')
    port = _FauxPort()
    midi = osc.SortieMidi(port, 'heard')
    midi.coup('kick', False, 1.0, 1.0)
    midi.coup('snare', False, 1.1, 1.1)
    midi.coup('hihat', True, 1.2, 1.2)
    assert [(m.type, m.channel, m.note) for m in port.messages] == [('note_on', 9, 36), ('note_on', 9, 38)]
    midi.avance(1.02)
    assert len(port.messages) == 2
    midi.avance(1.04)
    assert (port.messages[-1].type, port.messages[-1].note) == ('note_off', 36)
    midi.avance(1.2)
    assert (port.messages[-1].type, port.messages[-1].note) == ('note_off', 38)
    port2 = _FauxPort()
    m2 = osc.SortieMidi(port2, 'auto')
    m2.coup('kick', True, 2.0, 1.99)
    m2.coup('kick', False, 2.01, 2.07, doublon=True)
    m2.coup('kick', False, 3.0, 3.07)
    assert [m.note for m in port2.messages if m.type == 'note_on'] == [36, 36]
    x = _melodie_son([(0.5, 69.0), (1.0, 72.0)], 2.0)
    port3 = _FauxPort()
    prog = osc.Programme(lambda a, v: None, bpm=BPM, fine=False, midi=osc.SortieMidi(port3, 'auto'))
    for k in range(0, len(x) - osc.BLOC + 1, osc.BLOC):
        prog.bloc(x[k:k + osc.BLOC])
    notes = [(m.type, m.channel, m.note) for m in port3.messages if m.channel == 0]
    assert notes[:2] == [('note_on', 0, 69), ('note_off', 0, 69)]
    assert ('note_on', 0, 72) in notes
    sonne = set()
    for t_, c_, n_ in notes:
        if t_ == 'note_on':
            assert not sonne
            sonne.add(n_)
        else:
            sonne.discard(n_)
    assert not sonne

def test_midi_virtuel():
    mido = pytest.importorskip('mido')
    pytest.importorskip('rtmidi')
    try:
        entree = mido.open_input('aftertv-test', virtual=True)
        sortie = osc.ouvre_midi('aftertv-test')
    except Exception as e:
        pytest.skip(f'pas de port MIDI virtuel: {e}')
    try:
        midi = osc.SortieMidi(sortie, 'heard')
        midi.coup('kick', False, 0.0, 0.0)
        midi.avance(0.1)
        import time
        time.sleep(0.2)
        recus = [(m.type, m.channel, m.note) for m in entree.iter_pending()]
        assert recus == [('note_on', 9, 36), ('note_off', 9, 36)]
    finally:
        sortie.close()
        entree.close()
