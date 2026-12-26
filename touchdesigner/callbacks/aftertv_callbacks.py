# Code du Script CHOP dans TouchDesigner, recopié dans le composant à sa construction : retrouve le dossier du module et recalcule la brique à chaque image.
import os
import sys

def _folder():
    candidates = [parent().par.Tdfolder.eval(), os.environ.get('AFTERTV_TD')]
    try:
        candidates += [project.folder, os.path.join(project.folder, 'touchdesigner'), os.path.join(project.folder, 'after-tv', 'touchdesigner')]
    except NameError:
        pass
    for d in candidates:
        if d and os.path.isdir(os.path.join(d, 'aftertv_td')):
            return d
    raise ImportError("After TV's touchdesigner/ folder not found: fill in the component's Tdfolder parameter (Info page)")
_d = _folder()
if _d not in sys.path:
    sys.path.insert(0, _d)
from aftertv_td import td as aftertv

def onSetupParameters(scriptOp):
    return

def onPulse(par):
    return

def onCook(scriptOp):
    aftertv.cuisson(scriptOp)
    return
