from aftertv_td import briques, english

def test_every_output_channel_is_english():
    francais = {'temps', 'premier', 'mesure', 'partie', 'caisse', 'grave', 'aigu', 'confiance', 'coupe', 'depart', 'opacite', 'bascule', 'suite', 'rang', 'revient', 'ecrans', 'monte', 'plein', 'hauteur'}
    for b in (briques.Kick, briques.Grille, briques.Sections, briques.Oreille, briques.Montage):
        for c in b.canaux:
            en = english.channel(c)
            assert not set(en.split('_')) & francais, (b.__name__, c, en)

def test_melody_channels():
    assert english.channel('note') == 'note' and english.channel('note_hauteur') == 'note_pitch'

def test_control_channels_come_back_to_the_bricks():
    assert english.channel_fr('beat') == 'temps' and english.channel_fr('downbeat') == 'premier'
    assert english.channel_fr('bar') == 'bar'
    assert english.channel_fr('one') == 'un' and english.channel_fr('pulse') == 'pulse'
    assert english.channel_fr('kick_beat') == 'kick_temps' and english.channel_fr('part') == 'partie'

def test_text_tables_in_english():
    rows = dict(english.texts([('partie', 'couplet'), ('accord', 'sol# mineur'), ('note', 'ré#'), ('raison', 'une phrase en francais'), ('filtre', 'se ferme'), ('mix_mot', 'pas de grosse caisse'), ('tonalite', 'F# maj')]))
    assert rows == {'part': 'verse', 'chord': 'G# minor', 'note': 'D#', 'filter': 'closing', 'mix': 'no kick drum', 'key': 'F# maj'}

def test_brick_names():
    assert [english.bricks(n) for n in briques.BRIQUES] == ['kick', 'grid', 'sections', 'ear', 'montage']

def test_predicted_hits_in_english():
    assert [english.channel(c) for c in ('kick_prevu', 'caisse_prevu', 'hihat_prevu', 'note_prevu')] == ['kick_predicted', 'snare_predicted', 'hihat_predicted', 'note_predicted']
    assert dict(english.texts([('source', 'prevu')])) == {'source': 'predicted'}
    assert dict(english.texts([('source', 'entendu')])) == {'source': 'heard'}
