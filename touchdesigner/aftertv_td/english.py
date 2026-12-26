# Traduit entre français et anglais les noms de blocs, de canaux et les textes exposés hors du moteur. Importé par le composant TouchDesigner et la passerelle OSC.
import re
BRICKS = {'kick': 'kick', 'grille': 'grid', 'sections': 'sections', 'oreille': 'ear', 'montage': 'montage'}
BRICKS_FR = {v: k for k, v in BRICKS.items()}
PARTS = {'intro': 'intro', 'couplet': 'verse', 'montee': 'build', 'refrain': 'chorus', 'break': 'break', 'outro': 'outro'}
CHANNELS = {'caisse': 'snare', 'grave_db': 'bass_db', 'depuis_kick': 'since_kick', 'note_hauteur': 'note_pitch', 'kick_prevu': 'kick_predicted', 'caisse_prevu': 'snare_predicted', 'hihat_prevu': 'hihat_predicted', 'note_prevu': 'note_predicted', 'temps': 'beat', 'premier': 'downbeat', 'temps_mesure': 'beat_in_bar', 'mesure': 'bar', 'rampe': 'ramp', 'confiance': 'confidence', 'kick_cale': 'kick_locked', 'bascule': 'switch', 'mesures_dans_section': 'bars_in_section', 'mesures_avant_suite': 'bars_to_next', 'suite_drop': 'next_drop', 'suite_break': 'next_break', 'niveau_db': 'level_db', 'kick_temps': 'kick_beat', 'partie': 'part', 'rang': 'rank', 'place_phrase': 'phrase_bar', 'drop_dans': 'drop_in', 'revient': 'returns', 'revient_comme': 'returns_as', 'revient_fin_dans': 'return_ends_in', 'montee_signe': 'build_sign', 'grave': 'low_db', 'medium': 'mid_db', 'aigu': 'high_db', 'fine_plein': 'fine_full', 'fine_monte': 'fine_rising', 'fine_silence': 'fine_silence', 'fine_brillance': 'fine_brightness', 'fine_grain': 'fine_grain', 'fine_dynamique': 'fine_dynamics', 'fine_dynamique_db': 'fine_dynamics_db', 'fine_tonalite_conf': 'fine_key_confidence', 'fine_swing_pct': 'fine_swing_pct', 'fine_fill': 'fine_fill', 'fine_pompage': 'fine_pumping', 'fine_pompage_db': 'fine_pumping_db', 'fine_demi_temps': 'fine_half_time', 'fine_crash': 'fine_crash', 'fine_filtre_valeur': 'fine_filter', 'fine_bruit_valeur': 'fine_noise', 'fine_hauteur_valeur': 'fine_pitch', 'fine_energie_valeur': 'fine_energy', 'fine_montee': 'fine_build', 'fine_mix': 'fine_mix', 'fine_mix_confiance': 'fine_mix_confidence', 'fine_refrain': 'fine_chorus', 'ecrans': 'screens', 'un': 'one'}
CHANNELS.update({'partie_' + fr: 'part_' + en for fr, en in PARTS.items()})
CHANNELS.update({f'c{k}_{fr}': f'c{k}_{en}' for k in (1, 2, 3) for fr, en in (('depart', 'start'), ('opacite', 'opacity'), ('coupe', 'cut'))})
CHANNELS_FR = {v: k for k, v in CHANNELS.items() if v != 'bar'}
TEXT_KEYS = {'partie': 'part', 'raison': None, 'section': 'section', 'suite': 'next', 'montee_signe': None, 'mode': 'mode', 'motif': 'pattern', 'pas_kick': 'steps_kick', 'pas_caisse': 'steps_snare', 'pas_hat': 'steps_hihat', 'note': 'note', 'accord': 'chord', 'tonalite': 'key', 'mode_mot': 'scale', 'brillance_mot': 'brightness', 'grain_mot': 'grain', 'dynamique_mot': 'dynamics', 'filtre': 'filter', 'bruit': 'noise', 'hauteur': 'pitch', 'mix_mot': 'mix', 'source': 'source', 'plein_pourquoi': None, 'monte_pourquoi': None}
WORDS = {**PARTS, 'majeur': 'major', 'mineur': 'minor', 'sourd': 'dull', 'brillant': 'bright', 'rugueux': 'rough', 'lisse': 'smooth', 'ecrase': 'squashed', 'aere': 'airy', 'monte': 'rising', 'descend': 'falling', 'se ferme': 'closing', "s'ouvre": 'opening', 'coups trop libres': 'hits too loose', 'pas de grosse caisse': 'no kick drum', 'deux morceaux': 'two tracks', 'un morceau': 'one track', 'prevu': 'predicted', 'entendu': 'heard'}
NOTES = {'do': 'C', 'ré': 'D', 're': 'D', 'mi': 'E', 'fa': 'F', 'sol': 'G', 'la': 'A', 'si': 'B'}
_NOTE = re.compile('\\b(do|ré|re|mi|fa|sol|la|si)(#|b)?(?=\\s|$)')

def bricks(nom: str) -> str:
    return BRICKS.get(nom, nom)

def brick_fr(nom: str) -> str:
    return BRICKS_FR.get(nom, nom)

def channel(nom: str) -> str:
    return CHANNELS.get(nom, nom)

def channel_fr(nom: str) -> str:
    return CHANNELS_FR.get(nom, nom)

def value(v) -> str:
    s = '' if v is None else str(v)
    if s in WORDS:
        return WORDS[s]
    s = _NOTE.sub(lambda m: NOTES[m.group(1)] + (m.group(2) or ''), s)
    return ' '.join((WORDS.get(w, w) for w in s.split(' ')))

def texts(items) -> list[list[str]]:
    rows = []
    for k, v in items:
        en = TEXT_KEYS.get(k, k)
        if en is not None:
            rows.append([en, value(v)])
    return sorted(rows)
