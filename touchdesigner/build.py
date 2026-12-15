import os
import sys
try:
    from td import *
except ImportError:
    pass
if '__file__' not in globals():
    raise SystemExit('Run: p = r"...\\build.py"; exec(open(p, encoding="utf-8").read(), {"__file__": p})')
TD_FOLDER = os.path.dirname(os.path.abspath(__file__))
CALLBACKS = os.path.join(TD_FOLDER, 'callbacks', 'aftertv_callbacks.py')
TOX = os.environ.get('AFTERTV_TOX') or os.path.join(TD_FOLDER, 'tox')
if TD_FOLDER not in sys.path:
    sys.path.insert(0, TD_FOLDER)
BRICKS = {'kick': 'kick', 'grille': 'grid', 'sections': 'sections', 'oreille': 'ear', 'montage': 'montage'}
PARAMS = {'kick': [('Hits', 'menu', 'predicted', ['predicted', 'heard']), ('Advance', 'float', 0.0, None)], 'grille': [('Bpm', 'float', 128.0, None), ('Phrase', 'int', 16, None)], 'sections': [('Source', 'menu', 'sound', ['sound', 'channels']), ('Linearbass', 'toggle', False, None)], 'oreille': [('Fine', 'toggle', True, None), ('Kick', 'menu', 'sound', ['sound', 'channel'])], 'montage': [('Loops', 'file', '', None), ('Loopsfolder', 'folder', '', None), ('Mood', 'menu', 'all', ['all', 'house', 'techno']), ('Ear', 'str', '', None)]}
LABELS = {'Bpm': 'Starting BPM', 'Phrase': 'Bars per phrase', 'Source': 'Bass and kick from', 'Linearbass': 'Linear bass (audioAnalysis)', 'Fine': 'Fine listening', 'Kick': 'Kick', 'Loops': 'tags.json or manifest.json', 'Loopsfolder': 'Loops folder', 'Mood': 'Mood', 'Ear': 'Ear component (path)', 'Hits': 'Hits (predicted needs a grid)', 'Advance': 'Predicted hits advance (ms)'}
EVERY_FRAME = "# Cooks the brick every frame, so no sound is lost when nothing watches the output.\ndef onFrameStart(frame):\n\top('brick').cook(force=True)\n\treturn\n"
RESET = "# The Reset button: the brick starts over.\ndef onPulse(par):\n\tif par.name == 'Reset':\n\t\top('brick').storage['refaire'] = True\n\treturn\n"

def _step(name, fn):
    try:
        return fn()
    except Exception as e:
        print(f'[after-tv] {name}: {type(e).__name__} {e}')
        return None

def _param(comp, page, name, kind, default, menu):
    label = LABELS.get(name, name)
    if kind == 'float':
        page.appendFloat(name, label=label)
    elif kind == 'int':
        page.appendInt(name, label=label)
    elif kind == 'toggle':
        page.appendToggle(name, label=label)
    elif kind == 'menu':
        page.appendMenu(name, label=label)
        p = getattr(comp.par, name)
        p.menuNames = menu
        p.menuLabels = menu
    elif kind == 'file':
        page.appendFile(name, label=label)
    elif kind == 'folder':
        page.appendFolder(name, label=label)
    else:
        page.appendStr(name, label=label)
    p = getattr(comp.par, name)
    p.default = default
    p.val = default

def _infos(comp):
    info = comp.appendCustomPage('Info')
    info.appendFolder('Tdfolder', label='touchdesigner/ folder')
    comp.par.Tdfolder.val = TD_FOLDER
    return info

def _callbacks(comp):
    cb = comp.create(textDAT, 'brick_callbacks')
    with open(CALLBACKS, encoding='utf-8') as fh:
        cb.text = fh.read()
    cb.nodeX, cb.nodeY = (0, 250)
    return cb

def brick(parent_op, name, x=0, y=0):
    comp = parent_op.create(baseCOMP, 'aftertv_' + BRICKS[name])
    comp.nodeX, comp.nodeY = (x, y)
    page = comp.appendCustomPage('After TV')
    for args in PARAMS[name]:
        _step(f'{BRICKS[name]}.{args[0]}', lambda a=args: _param(comp, page, *a))
    page.appendPulse('Reset', label='Reset')
    info = _infos(comp)
    info.appendStr('Brick', label='Brick')
    comp.par.Brick.val = BRICKS[name]
    comp.par.Brick.readOnly = True
    sound = comp.create(inCHOP, 'sound')
    control = comp.create(inCHOP, 'control')
    sound.nodeX, sound.nodeY = (-300, 100)
    control.nodeX, control.nodeY = (-300, -100)
    sound.par.connectorder = 0
    control.par.connectorder = 1
    cb = _callbacks(comp)
    s = comp.create(scriptCHOP, 'brick')
    s.par.callbacks = cb.name
    sound.outputConnectors[0].connect(s.inputConnectors[0])
    control.outputConnectors[0].connect(s.inputConnectors[1])
    out = comp.create(outCHOP, 'out1')
    out.nodeX = 300
    s.outputConnectors[0].connect(out.inputConnectors[0])
    ex = comp.create(executeDAT, 'every_frame')
    ex.text = EVERY_FRAME
    _step('every frame', lambda: (setattr(ex.par, 'framestart', True), setattr(ex.par, 'active', True)))
    ex.nodeX, ex.nodeY = (300, 250)
    pe = comp.create(parameterexecuteDAT, 'reset')
    pe.text = RESET
    _step('reset button', lambda: (setattr(pe.par, 'op', comp.path), setattr(pe.par, 'pars', 'Reset'), setattr(pe.par, 'onpulse', True)))
    pe.nodeX, pe.nodeY = (300, 400)
    t = comp.create(tableDAT, 'texts')
    t.nodeX, t.nodeY = (0, -250)
    if name == 'montage':
        c = comp.create(tableDAT, 'layers')
        c.nodeX, c.nodeY = (200, -250)
    return comp
LIBRARY_PARAMS = [('Count', 'int', 12, None), ('Mood', 'menu', 'all', ['all', 'house', 'techno']), ('Search', 'str', '', None), ('Seed', 'int', 0, None), ('Folder', 'folder', '', None), ('Montage', 'str', '', None), ('Manifest', 'file', '', None)]
LABELS.update({'Count': 'Number of loops', 'Search': 'Words to look for (tags, name, theme)', 'Seed': 'Draw (seed)', 'Folder': 'Download folder', 'Montage': 'Montage to restart (path)', 'Manifest': 'Downloaded manifest.json'})
LIBRARY_FRAME = "# Every frame: the download status in the tables (nothing freezes).\ndef onFrameStart(frame):\n\top('brick_callbacks').module.aftertv.library_image(parent())\n\treturn\n"
LIBRARY_BUTTON = "# The Download button: loops from the online library, in a background thread.\ndef onPulse(par):\n\tif par.name == 'Download':\n\t\top('brick_callbacks').module.aftertv.library_lance(parent())\n\treturn\n"

def library(parent_op, x=0, y=0):
    comp = parent_op.create(baseCOMP, 'aftertv_library')
    comp.nodeX, comp.nodeY = (x, y)
    page = comp.appendCustomPage('Library')
    for args in LIBRARY_PARAMS:
        _step(f'library.{args[0]}', lambda a=args: _param(comp, page, *a))
    page.appendPulse('Download', label='Download')
    _infos(comp)
    _callbacks(comp)
    ex = comp.create(executeDAT, 'every_frame')
    ex.text = LIBRARY_FRAME
    _step('library every frame', lambda: (setattr(ex.par, 'framestart', True), setattr(ex.par, 'active', True)))
    ex.nodeX, ex.nodeY = (300, 250)
    pe = comp.create(parameterexecuteDAT, 'download')
    pe.text = LIBRARY_BUTTON
    _step('download button', lambda: (setattr(pe.par, 'op', comp.path), setattr(pe.par, 'pars', 'Download'), setattr(pe.par, 'onpulse', True)))
    pe.nodeX, pe.nodeY = (300, 400)
    t = comp.create(tableDAT, 'loops')
    t.nodeX, t.nodeY = (0, -250)
    t.clear()
    t.appendRow(['id', 'name', 'status'])
    e = comp.create(tableDAT, 'texts')
    e.nodeX, e.nodeY = (200, -250)
    e.clear()
    e.appendRow(['status', 'ready: set it up, then Download'])
    return comp
PATHS = "# The repository's example loops (examples/ or docs/public-export/examples/), found from the\n# touchdesigner/ folder the bricks found: no path from this computer.\nimport os\ndef _examples():\n\ttry:\n\t\troot = os.path.dirname(op('aftertv_montage/brick_callbacks').module._folder())\n\texcept Exception:\n\t\treturn ''\n\tfor d in (os.path.join(root, 'examples'), os.path.join(root, 'docs', 'public-export', 'examples')):\n\t\tif os.path.exists(os.path.join(d, 'tags.json')):\n\t\t\treturn d\n\treturn ''\ndef tags():\n\td = _examples()\n\treturn os.path.join(d, 'tags.json') if d else ''\ndef loops():\n\td = _examples()\n\treturn os.path.join(d, 'loops') if d else ''\ndef first():\n\t# An example loop for empty layers (when the project opens, before the montage's first frame).\n\td = loops()\n\tf = sorted(x for x in os.listdir(d) if x.lower().endswith('.mp4')) if d and os.path.isdir(d) else []\n\treturn os.path.join(d, f[0]) if f else ''\n"

def save_tox(comp):
    os.makedirs(TOX, exist_ok=True)
    path = os.path.join(TOX, comp.name + '.tox')
    local = comp.par.Tdfolder.eval()
    comp.par.Tdfolder = ''
    try:
        comp.save(path)
    finally:
        comp.par.Tdfolder = local
    print(f'[after-tv] {path}')

def demo(parent_op, own_comp=True):
    d = parent_op.create(baseCOMP, 'aftertv_demo') if own_comp else parent_op
    page = d.appendCustomPage('After TV')
    page.appendMenu('Source', label='Sound: file or sound card')
    d.par.Source.menuNames = ['file', 'card']
    d.par.Source.menuLabels = ['File (Audio File In)', 'Sound card (Audio Device In)']
    d.par.Source.val = 'file'
    page.appendToggle('Listen', label='Hear the sound')
    d.par.Listen.val = False
    track = d.create(audiofileinCHOP, 'sound_file')
    track.nodeX, track.nodeY = (-900, 100)
    _step('example track', lambda: setattr(track.par.file, 'expr', "app.samplesFolder + '/Audio/JeremyCaulfield_www.dumb-unit.com.mp3'"))
    _step('track loops', lambda: setattr(track.par.repeat, 'val', 'on'))
    card = d.create(audiodeviceinCHOP, 'sound_card')
    card.nodeX, card.nodeY = (-900, -100)
    sound = d.create(switchCHOP, 'sound')
    sound.nodeX, sound.nodeY = (-650, 0)
    track.outputConnectors[0].connect(sound.inputConnectors[0])
    card.outputConnectors[0].connect(sound.inputConnectors[1])
    sound.par.index.expr = "0 if parent().par.Source.eval() == 'file' else 1"
    monitor = d.create(audiodeviceoutCHOP, 'monitor')
    monitor.nodeX, monitor.nodeY = (-650, -250)
    sound.outputConnectors[0].connect(monitor.inputConnectors[0])
    _step('monitor', lambda: setattr(monitor.par.active, 'expr', 'parent().par.Listen.eval()'))
    k = brick(d, 'kick', -300, 450)
    sec = brick(d, 'sections', 0, 300)
    g = brick(d, 'grille', -300, 150)
    o = brick(d, 'oreille', 0, 0)
    m = brick(d, 'montage', 300, 0)
    for b in (k, g, o, sec):
        sound.outputConnectors[0].connect(b.inputConnectors[0])
    g.outputConnectors[0].connect(o.inputConnectors[1])
    g.outputConnectors[0].connect(k.inputConnectors[1])
    g.outputConnectors[0].connect(sec.inputConnectors[1])
    o.outputConnectors[0].connect(m.inputConnectors[1])
    m.par.Ear = '../aftertv_ear'
    lib = library(d, 300, 300)
    lib.par.Montage = '../aftertv_montage'
    paths = d.create(textDAT, 'paths')
    paths.text = PATHS
    paths.nodeX, paths.nodeY = (300, -250)
    m.par.Loops.expr = "me.parent().op('aftertv_library').par.Manifest.eval() or me.parent().op('paths').module.tags()"
    m.par.Loopsfolder.expr = "'' if me.parent().op('aftertv_library').par.Manifest.eval() else me.parent().op('paths').module.loops()"
    previous = None
    for k in (1, 2, 3):
        mv = d.create(moviefileinTOP, f'layer{k}')
        mv.nodeX, mv.nodeY = (600, 300 - 200 * k)
        mv.par.file.expr = f"(lambda t: next((c.val for c in (t[{k}, 'file'], t[1, 'file']) if c is not None and c.val), '') or op('paths').module.first())(op('aftertv_montage/layers'))"
        _step(f'layer {k} cue', lambda mv=mv, k=k: (setattr(mv.par.cuepoint, 'expr', f"op('aftertv_montage/out1')['c{k}_start']"), setattr(mv.par.cuepointunit, 'val', 'fraction'), setattr(mv.par.cue, 'expr', f"op('aftertv_montage/out1')['c{k}_cut'].eval() > 0.5")))
        lv = d.create(levelTOP, f'opacity{k}')
        lv.nodeX, lv.nodeY = (800, 300 - 200 * k)
        mv.outputConnectors[0].connect(lv.inputConnectors[0])
        _step(f'layer {k} opacity', lambda lv=lv, k=k: setattr(lv.par.opacity, 'expr', f"op('aftertv_montage/out1')['c{k}_opacity']"))
        previous = lv if previous is None else _composite(d, previous, lv, k)
    image = d.create(nullTOP, 'image')
    image.nodeX, image.nodeY = (1250, -60)
    previous.outputConnectors[0].connect(image.inputConnectors[0])
    _step('preview', lambda: (setattr(image, 'nodeWidth', 384), setattr(image, 'nodeHeight', 236), setattr(image, 'viewer', True)))
    return d

def _composite(d, a, b, k):
    c = d.create(compositeTOP, f'composite{k}')
    c.nodeX, c.nodeY = (1000, 300 - 200 * k)
    b.outputConnectors[0].connect(c.inputConnectors[0])
    a.outputConnectors[0].connect(c.inputConnectors[1])
    _step(f'layer {k} blend', lambda: setattr(c.par.operand, 'expr', f"'add' if op('aftertv_montage/out1')['c{k}_add'].eval() > 0.5 else 'over'"))
    return c
README = "After TV for TouchDesigner: example project (aftertv_example.toe)\n\nIt plays as soon as it opens: a track that ships with TouchDesigner goes through\naftertv_grid (beat grid) -> aftertv_ear (break/drop, part of the track) -> aftertv_montage\n(3 layers of loops). aftertv_kick and aftertv_sections run beside them; aftertv_kick takes the\ngrid's beats too, to send predicted hits.\nThe picture is the Null TOP 'image' (F1: perform window).\n\nParameters of /project1 (After TV page):\n  Source : file (Audio File In 'sound_file') or card (Audio Device In 'sound_card')\n  Listen : hear the sound (off by default)\n\nThe loops: the repository's 8 example loops. For more, open 'aftertv_library'\n(Library page): number of loops, mood, words to look for in the tags, then Download.\nThe loops come from the online library (odcstudio.fr/after-tv/library.html) into\n./aftertv_loops, and the montage switches to them by itself.\nEmpty 'Manifest' to go back to the example loops.\n"

def example(path=None):
    p = op('/project1')
    for c in list(p.children):
        c.destroy()
    for page in list(p.customPages):
        page.destroy()
    _step('perform window', lambda: setattr(op('/perform').par.winop, 'val', '/project1/image'))
    demo(p, own_comp=False)
    t = p.create(textDAT, 'README')
    t.text = README
    t.nodeX, t.nodeY = (-900, 450)
    for c in p.children:
        if hasattr(c.par, 'Tdfolder'):
            c.par.Tdfolder = ''
    path = path or os.path.join(TD_FOLDER, 'aftertv_example.toe')
    project.save(path)
    print(f'[after-tv] {path}')
    return path

def build(root='/project1', tox=True, with_demo=True):
    parent_op = op(root)
    made = []
    for i, name in enumerate(PARAMS):
        comp = _step(f'brick {BRICKS[name]}', lambda n=name, i=i: brick(parent_op, n, 0, -200 * i))
        if comp is not None:
            made.append(comp)
            if tox:
                _step(f'save {BRICKS[name]}', lambda c=comp: save_tox(c))
    if with_demo:
        _step('demo', lambda: demo(parent_op))
    print(f'[after-tv] {len(made)} bricks built in {root}')
    return made
if 'op' in globals() and (not globals().get('NO_RUN')):
    build()
