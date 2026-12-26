import argparse
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("flow", type=Path)
parser.add_argument("gds", type=Path)
parser.add_argument("report", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.flow / "util"))
import klayout_drc

rules = klayout_drc.load_deck(str(args.flow / "platforms/nangate45/drc/FreePDK45_drc.py"))
if not all((rules.FEOL, rules.BEOL, rules.OFFGRID, rules.ANTENNA)):
    raise ValueError("The complete FreePDK45 rule deck is required")
deck = klayout_drc.Deck(str(args.gds), str(args.report), rules.DESCRIPTION,
                        mode=rules.MODE, threads=rules.THREADS)
# Keep the large common well polygon intact. The default 16-vertex
# fracture introduces shared edges at holes. wells.py checks the same
# geometry three ways, including a flat reference without a hierarchy.
deck.dss.max_vertex_count = 4096
deck.dss.max_area_ratio = 0
rules.drc(deck)
deck.write()
print("KLAYOUT_MARKERS", deck.rdb.num_items(), flush=True)
if deck.rdb.num_items():
    raise SystemExit(1)
