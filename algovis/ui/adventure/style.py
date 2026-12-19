"""Identité visuelle du mode Aventure : même famille que le laboratoire, plus lumineuse et plus « jeu »."""

ADVENTURE_QSS = """
QLabel#advTitle { font-size: 30px; font-weight: 800; letter-spacing: 1px; }
QLabel#advH2 { font-size: 20px; font-weight: 700; }
QLabel#advH3 { font-size: 14px; font-weight: 700; }
QLabel#kicker { color: #22d3ee; font-size: 11px; font-weight: 800; letter-spacing: 2px; }
QLabel#body { color: #c4c9db; font-size: 13px; }
QLabel#lesson { color: #e8ebf4; font-size: 13px; background: #1b2140; border: 1px solid #3a3f78;
                border-radius: 10px; padding: 10px 12px; }
QLabel#good { color: #34d399; font-weight: 700; }
QLabel#bad { color: #fb4d6d; font-weight: 700; }
QFrame#panel { background: #131626; border: 1px solid #2b3148; border-radius: 14px; }
QFrame#panel QLabel, QFrame#panel QWidget#row { background: transparent; }
QFrame#overlay { background: rgba(10, 12, 22, 238); border: 1px solid #3a3f78; border-radius: 18px; }
QFrame#overlay QLabel, QFrame#overlay QWidget#row { background: transparent; }
QPushButton#cta { background: #22d3ee; border: none; color: #06202a; font-weight: 800;
                  padding: 10px 22px; border-radius: 10px; min-width: 110px; }
QPushButton#cta:hover { background: #67e8f9; }
QPushButton#cta:disabled { background: #2b3148; color: #8c94ab; }
QPushButton#ghost { background: transparent; border: 1px solid #2b3148; border-radius: 10px; padding: 9px 16px; }
QPushButton#ghost:hover { border-color: #7c5cff; }
QPushButton#choice { text-align: left; padding: 12px 16px; border-radius: 12px; background: #1b2033;
                     border: 1px solid #2b3148; font-size: 14px; font-weight: 600; }
QPushButton#choice:hover { border-color: #22d3ee; }
QPushButton#choice[state="good"] { border: 1px solid #34d399; background: #123a30; }
QPushButton#choice[state="bad"] { border: 1px solid #fb4d6d; background: #3b1624; color: #f3a5b5; }
QPushButton#mode { background: transparent; border: none; border-bottom: 2px solid transparent; color: #8c94ab;
                   padding: 10px 18px; font-weight: 700; border-radius: 0; }
QPushButton#mode:checked { color: #e8ebf4; border-bottom: 2px solid #7c5cff; }
QPushButton#mode:hover { color: #e8ebf4; }
QScrollArea { border: none; background: transparent; }
"""
