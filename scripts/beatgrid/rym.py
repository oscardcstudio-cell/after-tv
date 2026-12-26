# Traduit les tags d'un morceau en descripteurs, ambiances, chaleur, lumière et énergie pour guider le choix des clips. Importé par lastfm.py.
import re
import unicodedata
AMBIANCES = ('violent', 'inquiétant', 'sensuel', 'tendu', 'hypnotique', 'épique', 'contemplatif', 'onirique')
DESCRIPTEURS = {'aggressive': {'amb': ['violent', 'tendu'], 'energie': 1}, 'angry': {'amb': ['violent'], 'energie': 1}, 'chaotic': {'amb': ['violent', 'tendu'], 'energie': 1}, 'manic': {'amb': ['violent', 'tendu'], 'energie': 1}, 'noisy': {'amb': ['violent'], 'energie': 1}, 'heavy': {'amb': ['violent', 'inquiétant'], 'cle': 'low key', 'energie': 1}, 'raw': {'amb': ['violent']}, 'rebellious': {'amb': ['violent', 'épique'], 'energie': 1}, 'misanthropic': {'amb': ['violent', 'inquiétant'], 'cle': 'low key'}, 'infernal': {'amb': ['inquiétant', 'violent'], 'chaleur': 'chaud', 'cle': 'low key'}, 'apocalyptic': {'amb': ['inquiétant', 'épique'], 'cle': 'low key'}, 'dark': {'amb': ['inquiétant'], 'cle': 'low key'}, 'ominous': {'amb': ['inquiétant', 'tendu'], 'cle': 'low key'}, 'menacing': {'amb': ['inquiétant', 'violent'], 'cle': 'low key'}, 'disturbing': {'amb': ['inquiétant'], 'cle': 'low key'}, 'scary': {'amb': ['inquiétant'], 'cle': 'low key'}, 'haunting': {'amb': ['inquiétant', 'onirique'], 'cle': 'low key'}, 'mysterious': {'amb': ['inquiétant', 'onirique']}, 'cryptic': {'amb': ['inquiétant']}, 'desolate': {'amb': ['inquiétant', 'contemplatif'], 'chaleur': 'froid'}, 'nocturnal': {'amb': ['hypnotique', 'inquiétant'], 'cle': 'low key'}, 'cold': {'amb': ['tendu', 'inquiétant'], 'chaleur': 'froid'}, 'tense': {'amb': ['tendu']}, 'suspenseful': {'amb': ['tendu']}, 'anxious': {'amb': ['tendu', 'inquiétant']}, 'urban': {'amb': ['tendu']}, 'hypnotic': {'amb': ['hypnotique']}, 'repetitive': {'amb': ['hypnotique']}, 'rhythmic': {'amb': ['hypnotique'], 'energie': 1}, 'mechanical': {'amb': ['hypnotique', 'tendu'], 'chaleur': 'froid'}, 'minimalistic': {'amb': ['hypnotique', 'contemplatif']}, 'ritualistic': {'amb': ['hypnotique', 'inquiétant']}, 'psychedelic': {'amb': ['hypnotique', 'onirique']}, 'drugs': {'amb': ['hypnotique', 'onirique']}, 'futuristic': {'amb': ['onirique', 'hypnotique'], 'chaleur': 'froid'}, 'sensual': {'amb': ['sensuel'], 'chaleur': 'chaud'}, 'sexual': {'amb': ['sensuel'], 'chaleur': 'chaud'}, 'romantic': {'amb': ['sensuel', 'contemplatif'], 'chaleur': 'chaud'}, 'passionate': {'amb': ['sensuel', 'épique'], 'chaleur': 'chaud'}, 'hedonistic': {'amb': ['sensuel', 'épique'], 'chaleur': 'chaud', 'energie': 1}, 'warm': {'amb': ['sensuel', 'contemplatif'], 'chaleur': 'chaud'}, 'lush': {'amb': ['sensuel', 'onirique']}, 'summer': {'amb': ['sensuel'], 'chaleur': 'chaud', 'cle': 'high key'}, 'tropical': {'amb': ['sensuel'], 'chaleur': 'chaud'}, 'epic': {'amb': ['épique'], 'energie': 1}, 'triumphant': {'amb': ['épique'], 'energie': 1}, 'anthemic': {'amb': ['épique'], 'energie': 1}, 'uplifting': {'amb': ['épique'], 'cle': 'high key', 'energie': 1}, 'euphoric': {'amb': ['épique', 'onirique'], 'energie': 1}, 'energetic': {'amb': ['épique', 'violent'], 'energie': 1}, 'party': {'amb': ['épique', 'sensuel'], 'energie': 1}, 'optimistic': {'amb': ['épique'], 'cle': 'high key'}, 'happy': {'amb': ['épique'], 'chaleur': 'chaud', 'cle': 'high key'}, 'playful': {'amb': ['épique'], 'chaleur': 'chaud', 'cle': 'high key'}, 'calm': {'amb': ['contemplatif'], 'energie': -1}, 'peaceful': {'amb': ['contemplatif'], 'energie': -1}, 'soothing': {'amb': ['contemplatif', 'onirique'], 'energie': -1}, 'mellow': {'amb': ['contemplatif'], 'energie': -1}, 'meditative': {'amb': ['contemplatif', 'hypnotique'], 'energie': -1}, 'introspective': {'amb': ['contemplatif'], 'energie': -1}, 'melancholic': {'amb': ['contemplatif'], 'cle': 'low key'}, 'sad': {'amb': ['contemplatif'], 'cle': 'low key'}, 'depressive': {'amb': ['contemplatif', 'inquiétant'], 'cle': 'low key', 'energie': -1}, 'lonely': {'amb': ['contemplatif']}, 'longing': {'amb': ['contemplatif', 'sensuel']}, 'bittersweet': {'amb': ['contemplatif']}, 'sentimental': {'amb': ['contemplatif', 'sensuel']}, 'sparse': {'amb': ['contemplatif'], 'energie': -1}, 'pastoral': {'amb': ['contemplatif'], 'chaleur': 'chaud'}, 'lethargic': {'amb': ['contemplatif', 'onirique'], 'energie': -1}, 'winter': {'amb': ['contemplatif'], 'chaleur': 'froid'}, 'autumn': {'amb': ['contemplatif'], 'chaleur': 'chaud'}, 'dreamy': {'amb': ['onirique']}, 'ethereal': {'amb': ['onirique', 'contemplatif']}, 'surreal': {'amb': ['onirique']}, 'atmospheric': {'amb': ['onirique', 'contemplatif']}, 'spiritual': {'amb': ['onirique', 'contemplatif']}, 'dense': {'amb': ['hypnotique', 'violent']}}
SYNONYMES = {'chill': 'calm', 'chillout': 'calm', 'relaxing': 'calm', 'relax': 'calm', 'calme': 'calm', 'sexy': 'sensual', 'sensuel': 'sensual', 'seductive': 'sensual', 'groovy': 'rhythmic', 'groove': 'rhythmic', 'funky': 'rhythmic', 'trippy': 'psychedelic', 'psyche': 'psychedelic', 'psychédélique': 'psychedelic', 'melancholy': 'melancholic', 'melancolique': 'melancholic', 'mélancolique': 'melancholic', 'atmosphere': 'atmospheric', 'ambient': 'atmospheric', 'hypnotique': 'hypnotic', 'trance-like': 'hypnotic', 'sombre': 'dark', 'noir': 'dark', 'night': 'nocturnal', 'nuit': 'nocturnal', 'late night': 'nocturnal', 'night music': 'nocturnal', 'creepy': 'scary', 'eerie': 'haunting', 'spooky': 'scary', 'energique': 'energetic', 'énergique': 'energetic', 'high energy': 'energetic', 'banger': 'energetic', 'violent': 'aggressive', 'brutal': 'aggressive', 'hard': 'aggressive', 'dreamlike': 'dreamy', 'onirique': 'dreamy', 'reveur': 'dreamy', 'rêveur': 'dreamy', 'happy music': 'happy', 'feel good': 'happy', 'fun': 'playful', 'joyeux': 'happy', 'sad songs': 'sad', 'triste': 'sad', 'depressing': 'depressive', 'epique': 'epic', 'épique': 'epic', 'anthem': 'anthemic', 'hymne': 'anthemic', 'euphorique': 'euphoric', 'uplifting trance': 'uplifting', 'minimal': 'minimalistic', 'minimaliste': 'minimalistic', 'industrial': 'mechanical', 'robotic': 'mechanical', 'tendu': 'tense', 'inquietant': 'ominous', 'inquiétant': 'ominous', 'romantique': 'romantic', 'love': 'romantic', 'love songs': 'romantic', 'futuriste': 'futuristic', 'sci-fi': 'futuristic', 'space': 'futuristic'}
GENRES = {'techno': {'raw techno', 'dark techno', 'warehouse techno'}, 'hard techno, industriel': {'electro-industrial', 'industrial hardcore', 'rave'}, 'acid': {'acid trance'}, 'dub techno, deep': {'deep minimal'}, 'melodic techno': {'melodic house', 'organic house'}, 'house': {'ghetto house', 'lo-fi house', 'outsider house', 'ambient house', 'filter house', 'disco house', 'amapiano', 'kwaito', 'gqom', 'ballroom house', 'hard house'}, 'tech house, minimal': {'microhouse', 'minimal house', 'rominimal'}, 'electro, synth': {'coldwave', 'minimal wave', 'synthpop', 'electropop', 'dance-punk', 'witch house', 'vaporwave', 'glitch', 'ghettotech', 'electro-disco', 'minimal synth'}, 'disco, funk, soul': {'hi-nrg', 'post-disco', 'space disco', 'cosmic disco', 'balearic', 'balearic beat', 'neo-soul', 'boogie funk'}, 'hip hop, rap': {'drill', 'uk drill', 'phonk', 'memphis rap', 'jazz rap', 'hardcore hip hop', 'pop rap', 'french hip hop', 'french rap', 'southern hip hop', 'alternative hip hop'}, 'pop, rock, psyché': {'dream pop', 'art pop', 'neo-psychedelia', 'garage rock', 'noise rock', 'post-rock', 'space rock', 'synth punk'}, 'trance, hard dance': {'progressive trance', 'uplifting trance', 'psytrance', 'frenchcore', 'speedcore', 'eurobeat', 'makina', 'hard nrg'}, 'breaks, drum and bass': {'2-step', 'liquid drum and bass', 'neurofunk', 'jersey club', 'juke', 'uk bass', 'bass music', 'breakcore', 'wonky', 'uk funky', 'baile funk'}, 'ambiant, expérimental': {'dark ambient', 'deconstructed club', 'microsound', 'sound collage', 'field recordings', 'ambient dub', 'illbient'}}

def _mot(s) -> str:
    s = str(s or '').strip().lower()
    return re.sub('\\s+', ' ', s)

def _sans_accents(s: str) -> str:
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()

def descripteur(tag) -> str | None:
    n = _mot(tag)
    for essai in (n, _sans_accents(n), n.replace('-', ' ')):
        if essai in DESCRIPTEURS:
            return essai
        if essai in SYNONYMES:
            return SYNONYMES[essai]
    return None

def champ(tags) -> dict:
    vus: dict[str, float] = {}
    for i, t in enumerate(tags or []):
        nom, poids = t if isinstance(t, (list, tuple)) else (t, None)
        d = descripteur(nom)
        if d is None:
            continue
        p = float(poids) if isinstance(poids, (int, float)) and poids > 0 else 100.0 / (1 + i)
        vus[d] = max(vus.get(d, 0.0), p)
    if not vus:
        return {}
    amb: dict[str, float] = {}
    chaleur: dict[str, float] = {}
    cle: dict[str, float] = {}
    energie = 0.0
    for d, p in vus.items():
        f = DESCRIPTEURS[d]
        for rang, a in enumerate(f['amb']):
            amb[a] = amb.get(a, 0.0) + p * (1.0 if rang == 0 else 0.5)
        if f.get('chaleur'):
            chaleur[f['chaleur']] = chaleur.get(f['chaleur'], 0.0) + p
        if f.get('cle'):
            cle[f['cle']] = cle.get(f['cle'], 0.0) + p
        energie += p * f.get('energie', 0)
    out = {'descripteurs': [d for d, _ in sorted(vus.items(), key=lambda kv: -kv[1])], 'ambiances': [a for a, _ in sorted(amb.items(), key=lambda kv: (-kv[1], AMBIANCES.index(kv[0])))][:3]}

    def net(scores: dict):
        if not scores:
            return None
        rang = sorted(scores.items(), key=lambda kv: -kv[1])
        return rang[0][0] if len(rang) == 1 or rang[0][1] >= 2 * rang[1][1] else None
    if net(chaleur):
        out['chaleur'] = net(chaleur)
    if net(cle):
        out['cle'] = net(cle)
    total = sum(vus.values())
    if abs(energie) >= 0.25 * total:
        out['energie'] = 'haute' if energie > 0 else 'basse'
    return out
