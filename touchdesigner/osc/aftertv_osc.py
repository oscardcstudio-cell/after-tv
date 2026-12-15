import argparse
import os
import queue
import shutil
import subprocess
import sys
import time
import numpy as np
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
from aftertv_td import briques, english, manifeste
import motifs
SR = 44100
BLOC = 512
COMMANDES = ('bpm', 'tap', 'one', 'force_drop', 'force_break')
NOTES_BATTERIE = {'kick': 36, 'snare': 38, 'hihat': 42}
CANAL_BATTERIE, CANAL_MELODIE = (9, 0)
DUREE_NOTE_S = 0.03
NOM_OSC = {'kick': 'kick', 'caisse': 'snare', 'charleston': 'hihat'}
SOURCES_MIDI = ('auto', 'heard', 'predicted')
APPARIE_S = 0.1
IMPULSIONS = {'grille': ('temps', 'premier', 'kick_cale'), 'oreille': ('temps',), 'montage': ('temps', 'c1_coupe', 'c2_coupe', 'c3_coupe')}

class SortieMidi:

    def __init__(self, port, source: str='auto'):
        import mido
        if source not in SOURCES_MIDI:
            raise ValueError(f'source: {SOURCES_MIDI}')
        self.mido, self.port, self.source = (mido, port, source)
        self._offs: list = []

    def _envoie(self, **kw) -> None:
        self.port.send(self.mido.Message(**kw))

    def avance(self, t: float) -> None:
        dus = [o for o in self._offs if o[0] <= t]
        self._offs = [o for o in self._offs if o[0] > t]
        for _quand, msg in dus:
            self.port.send(msg)

    def coup(self, nom: str, prevu: bool, instant: float, t: float, doublon: bool=False) -> None:
        if self.source == ('heard' if prevu else 'predicted'):
            return
        if self.source == 'auto' and doublon:
            return
        note = NOTES_BATTERIE[nom]
        self._envoie(type='note_on', channel=CANAL_BATTERIE, note=note, velocity=100)
        self._offs.append((t + DUREE_NOTE_S, self.mido.Message('note_off', channel=CANAL_BATTERIE, note=note, velocity=0)))

    def note_on(self, hauteur: float, vitesse: int) -> int:
        n = int(min(127, max(0, round(hauteur))))
        self._envoie(type='note_on', channel=CANAL_MELODIE, note=n, velocity=int(vitesse))
        return n

    def note_off(self, note: int) -> None:
        self._envoie(type='note_off', channel=CANAL_MELODIE, note=int(note), velocity=0)

    def ferme(self) -> None:
        for _quand, msg in self._offs:
            self.port.send(msg)
        self._offs = []

def ouvre_midi(nom: str):
    try:
        import mido
    except ImportError:
        raise SystemExit('pip install mido python-rtmidi  (for --midi)')
    try:
        return mido.open_output(nom)
    except (OSError, IOError, ValueError):
        if sys.platform.startswith('win'):
            raise SystemExit(f'MIDI port "{nom}" not found: create it with loopMIDI, then restart')
        return mido.open_output(nom, virtual=True)

def vitesse(db: float) -> int:
    return int(min(127, max(1, round(1 + (db + 50.0) / 44.0 * 126.0))))

class Programme:

    def __init__(self, envoyer, sr: int=SR, bpm: float=128.0, fine: bool=True, loops: str | None=None, dossier: str | None=None, prefixe: str='/aftertv', mood: str='all', avance_ms: float=0.0, midi: SortieMidi | None=None):
        self.envoyer, self.sr, self.prefixe = (envoyer, sr, prefixe.rstrip('/'))
        self.midi = midi
        self._note_midi: int | None = None
        self._prevus_osc = {k: [] for k in NOTES_BATTERIE}
        self._prevus_osc['note'] = []
        self.grille = briques.Grille(sr, bpm=bpm)
        self.oreille = briques.oreille(sr, fine=fine)
        self.montage = briques.Montage(manifeste.charge(loops, dossier), mood={'all': 'tout'}.get(mood, mood)) if loops else None
        self.echantillons = 0
        self.commandes: queue.Queue = queue.Queue()
        self._envoye: dict = {}
        self._a_zero: dict = {}
        self._bpm: float | None = None
        self._coups_vus = {k: 0 for k in ('kick', 'snare', 'hihat')}
        self.melodie = motifs.Melodie(sr)
        self._hauteur = 0.0
        self.prevue = briques.Prevue(avance_ms)
        self._vu_pour_prevue = {'kick': -1.0, 'caisse': -1.0, 'charleston': -1.0}
        self._notes_sures: list = []

    def commande(self, nom: str, valeur=1.0) -> None:
        self.commandes.put((nom, valeur))

    def _commandes(self) -> briques.Entrees:
        valeurs, ev = ({}, {})
        while True:
            try:
                nom, v = self.commandes.get_nowait()
            except queue.Empty:
                break
            if nom == 'bpm':
                self._bpm = float(v)
            elif nom in COMMANDES:
                n = english.channel_fr(nom)
                ev[n] = ev.get(n, 0) + 1
        if self._bpm:
            valeurs['bpm'] = self._bpm
        return briques.Entrees(valeurs, ev)

    def bloc(self, x) -> None:
        x = np.asarray(x, dtype=np.float32).reshape(-1)
        self.echantillons += len(x)
        t = self.echantillons / self.sr
        cmd = self._commandes()
        for adresse, zero in list(self._a_zero.items()):
            self._envoie(adresse, zero)
        self._a_zero.clear()
        if self.midi is not None:
            self.midi.avance(t - len(x) / self.sr)
        g = self.grille.cuit(t, x, cmd)
        ev = {'temps': int(g['temps']), 'premier': int(g['premier'])}
        ev.update({k: v for k, v in cmd.evenements.items() if k.startswith('force_')})
        o = self.oreille.cuit(t, x, briques.Entrees({'bpm': g['bpm']}, ev))
        self._sortie('grille', g)
        self._sortie('oreille', o)
        self._coups(t)
        self._melodie(x, t - len(x) / self.sr, t)
        self._prevision(t, len(x) / self.sr, g, o)
        if self.montage is not None:
            m = self.montage.cuit(t, None, briques.Entrees(o, {'temps': int(o['temps'])}), oreille=self.oreille)
            self._sortie('montage', m)
            for k, fichier, nom, _depart in self.montage.table:
                self._envoie(f'{self.prefixe}/text/montage/layer{k}', fichier)
            self._textes('montage', self.montage.textes)
        self._textes('oreille', self.oreille.textes)

    def _coups(self, t: float) -> None:
        o = self.oreille.o
        listes = {'kick': o._kicks_libre, 'snare': o._marques.get('caisses', []), 'hihat': o._marques.get('hats', [])}
        for nom, liste in listes.items():
            for instant in [a for a in liste if a > self._coups_vus[nom]]:
                self._coups_vus[nom] = instant
                self._coup(nom, False, instant, t)

    def _coup(self, nom: str, prevu: bool, instant: float, t: float) -> None:
        recents = self._prevus_osc[nom]
        recents[:] = [x for x in recents if x > instant - 1.0]
        doublon = False
        if prevu:
            recents.append(instant)
        else:
            proche = [x for x in recents if abs(x - instant) <= APPARIE_S]
            if proche:
                recents.remove(min(proche, key=lambda x: abs(x - instant)))
                doublon = True
        if not doublon:
            self._impulsion(f'{self.prefixe}/{nom}')
            adresse = f'{self.prefixe}/{nom}/info'
            self._envoye.pop(adresse, None)
            self._envoie(adresse, [1.0 if prevu else 0.0, round(float(instant), 4)])
        if self.midi is not None and nom in NOTES_BATTERIE:
            self.midi.coup(nom, prevu, instant, t, doublon)

    def _melodie(self, x, t0: float, t: float) -> None:
        for instant, quoi, h in self.melodie.pousse(x, t0):
            if quoi == 'on':
                self._coup('note', False, instant, t)
            elif quoi == 'hauteur':
                self._notes_sures.append((instant, h))
                self._hauteur = float(h)
                f = self.melodie.force()
                v = vitesse(f if f is not None else -20.0)
                self._envoie(f'{self.prefixe}/note/onset', round(float(instant), 4))
                self._envoie(f'{self.prefixe}/note/pitch', round(self._hauteur, 2))
                self._envoie(f'{self.prefixe}/note/velocity', float(v))
                if self.midi is not None:
                    if self._note_midi is not None:
                        self.midi.note_off(self._note_midi)
                    self._note_midi = self.midi.note_on(h, v)
            elif quoi == 'off' and h is not None:
                if abs(h - self._hauteur) < 1e-06:
                    self._hauteur = 0.0
                    self._envoie(f'{self.prefixe}/note/pitch', 0.0)
                    self._envoie(f'{self.prefixe}/note/velocity', 0.0)
                if self.midi is not None and self._note_midi is not None:
                    self.midi.note_off(self._note_midi)
                    self._note_midi = None

    def _prevision(self, t: float, dt: float, g: dict, o: dict) -> None:
        if g['temps'] and self.grille._dernier is not None:
            b = self.grille._dernier
            self.prevue.temps_tombe(b.t, premier=b.beat == 1)
        ore = self.oreille.o
        listes = {'kick': ore._kicks_libre, 'caisse': ore._marques.get('caisses', []), 'charleston': ore._marques.get('hats', [])}
        coups = {'note': self._notes_sures}
        for c, liste in listes.items():
            neufs = [a for a in liste if a > self._vu_pour_prevue[c]]
            if neufs:
                self._vu_pour_prevue[c] = neufs[-1]
                coups[c] = neufs
        self.prevue.entend(coups, t)
        self._notes_sures = []
        for _e, c, h, du in self.prevue.prevus_dus(t, t + dt, section='break' if o.get('break') else None):
            nom = english.channel(briques.CANAL_PREVU[c])
            if c == 'note' and h is not None:
                self._envoie(f'{self.prefixe}/note/predicted/pitch', round(float(h), 2))
            self._impulsion(f'{self.prefixe}/{nom}/predicted')
            self._coup(nom, True, du, t)
        armees = self.prevue.armees()
        for c, canal in briques.CANAL_PREVU.items():
            self._envoie(f'{self.prefixe}/{english.channel(canal)}/armed', 1.0 if c in armees else 0.0)

    def _sortie(self, brique: str, sortie: dict) -> None:
        for canal, v in sortie.items():
            adresse = f'{self.prefixe}/{english.bricks(brique)}/{english.channel(canal)}'
            if canal in IMPULSIONS.get(brique, ()):
                if v:
                    self._impulsion(adresse)
            else:
                self._envoie(adresse, round(float(v), 3))

    def _textes(self, brique: str, textes: dict) -> None:
        for nom, v in english.texts(textes.items()):
            self._envoie(f'{self.prefixe}/text/{english.bricks(brique)}/{nom}', v)

    def _impulsion(self, adresse: str, valeur=1.0, zero=0.0) -> None:
        self._envoye.pop(adresse, None)
        self._envoie(adresse, valeur)
        self._a_zero[adresse] = zero

    def _envoie(self, adresse: str, v) -> None:
        if self._envoye.get(adresse) == v:
            return
        self._envoye[adresse] = list(v) if isinstance(v, (list, tuple)) else v
        self.envoyer(adresse, v)

def blocs_fichier(chemin: str, sr: int=SR, bloc: int=BLOC):
    if chemin.endswith('.npy'):
        x = np.load(chemin).astype(np.float32).reshape(-1)
        for k in range(0, len(x) - bloc + 1, bloc):
            yield x[k:k + bloc]
        return
    if not shutil.which('ffmpeg'):
        raise SystemExit('ffmpeg not found: it reads the sound file')
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', chemin, '-f', 'f32le', '-ac', '1', '-ar', str(sr), '-'], stdout=subprocess.PIPE)
    try:
        while True:
            brut = p.stdout.read(bloc * 4)
            if len(brut) < bloc * 4:
                break
            yield np.frombuffer(brut, dtype=np.float32)
    finally:
        p.kill()

def blocs_entree(appareil, sr: int=SR, bloc: int=BLOC):
    try:
        import sounddevice as sd
    except ImportError:
        raise SystemExit('pip install sounddevice  (to read a sound card input)')
    file: queue.Queue = queue.Queue(maxsize=256)

    def rappel(data, frames, temps, statut):
        file.put(data[:, 0].copy() if data.ndim > 1 else data.copy())
    appareil = int(appareil) if isinstance(appareil, str) and appareil.isdigit() else appareil
    with sd.InputStream(device=appareil, channels=1, samplerate=sr, blocksize=bloc, dtype='float32', callback=rappel):
        while True:
            yield file.get()

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='After TV -> OSC (TouchDesigner, Resolume...)')
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument('--input', help='sound card input (name or number); --list shows them')
    source.add_argument('--file', help='a sound file, played in real time (--fast: without waiting)')
    source.add_argument('--list', action='store_true', help='list the sound card inputs')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=10000, help="the OSC In CHOP's port")
    ap.add_argument('--listen', type=int, default=10001, help='port that receives bpm, tap, one...')
    ap.add_argument('--prefix', default='/aftertv')
    ap.add_argument('--bpm', type=float, default=128.0)
    ap.add_argument('--no-fine', action='store_true', help='without fine listening (4 times less work)')
    ap.add_argument('--loops', help='tags.json (tagger) or manifest.json (prepare.py): runs the montage')
    ap.add_argument('--folder', help='the folder of the --loops loops')
    ap.add_argument('--mood', default='all', choices=('all', 'house', 'techno'))
    ap.add_argument('--fast', action='store_true')
    ap.add_argument('--advance-ms', type=float, default=0.0, help='predicted hits leave this much before the hit is due (/kick/predicted...)')
    ap.add_argument('--midi', metavar='PORT', help='also play the hits and the melody on this MIDI output port (on Windows, create a virtual port with loopMIDI)')
    ap.add_argument('--midi-source', default='auto', choices=SOURCES_MIDI, help='MIDI hits: auto = predicted when the pattern is armed, else heard (default)')
    a = ap.parse_args(argv)
    if a.list:
        import sounddevice as sd
        print(sd.query_devices())
        return 0
    from pythonosc.dispatcher import Dispatcher
    from pythonosc.osc_server import ThreadingOSCUDPServer
    from pythonosc.udp_client import SimpleUDPClient
    client = SimpleUDPClient(a.host, a.port)
    sortie_midi = SortieMidi(ouvre_midi(a.midi), a.midi_source) if a.midi else None
    prog = Programme(client.send_message, bpm=a.bpm, fine=not a.no_fine, loops=a.loops, dossier=a.folder, prefixe=a.prefix, mood=a.mood, avance_ms=a.advance_ms, midi=sortie_midi)
    d = Dispatcher()
    for nom in COMMANDES:
        d.map(f'{prog.prefixe}/{nom}', lambda adr, *args, n=nom: prog.commande(n, args[0] if args else 1.0))
        d.map(f'/{nom}', lambda adr, *args, n=nom: prog.commande(n, args[0] if args else 1.0))
    serveur = ThreadingOSCUDPServer(('0.0.0.0', a.listen), d)
    import threading
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    print(f'After TV -> osc://{a.host}:{a.port}{prog.prefixe}/...  (commands on port {a.listen})')
    blocs = blocs_fichier(a.file) if a.file else blocs_entree(a.input)
    depart = time.monotonic()
    try:
        for x in blocs:
            prog.bloc(x)
            if a.file and (not a.fast):
                attente = prog.echantillons / SR - (time.monotonic() - depart)
                if attente > 0:
                    time.sleep(attente)
    except KeyboardInterrupt:
        pass
    finally:
        serveur.shutdown()
        if sortie_midi is not None:
            sortie_midi.ferme()
    return 0
if __name__ == '__main__':
    sys.exit(main())
