"""Les tests n'écrivent jamais dans le vrai dossier de sauvegarde du joueur."""

import os
import tempfile

os.environ.setdefault("ALGOVIS_SAVE_DIR", tempfile.mkdtemp(prefix="algovis-test-"))
os.environ.setdefault("ALGOVIS_NO_SOUND", "1")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
