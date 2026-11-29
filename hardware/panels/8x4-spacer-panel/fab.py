# kikit fab jlcpcb for the panel: every board has its own ref prefix (KW_, KB1_, KH1_ ...), see layout.py.
# The BOM gets one copy of the board's schematic parts per prefix found on the panel.
import sys, os, re, copy
sys.path.insert(0, os.path.dirname(__file__))
import pcbnew
import kikit.fab.jlcpcb as j
import kikit.export
from kikit.defs import Layer

# flex stiffener outlines live on Dwgs.User, JLC needs them in the gerbers
kikit.export.fullGerberPlotPlan.append(("DwgsUser", Layer.Dwgs_User, "Stiffener"))
from kikit.eeschema_v6 import extractComponents

PCB = "8x4-spacer-panel.kicad_pcb"
SCH = {"KW": "src/keyword/keyword.kicad_sch", "KB": "src/keybit/keybit.kicad_sch", "KH": "src/keybit-hall.kicad_sch"}

def components(_):
    prefixes = {re.match(r"(K[WBH]\d*_)", f.GetReference()).group(1)
                for f in pcbnew.LoadBoard(PCB).GetFootprints() if re.match(r"K[WBH]\d*_", f.GetReference())}
    out = []
    for pre in sorted(prefixes):
        for c in extractComponents(SCH[pre[:2]]):
            if not c.properties["Reference"].startswith("#"):
                c = copy.deepcopy(c)
                c.properties["Reference"] = pre + c.properties["Reference"]
                out.append(c)
    return out

j.extractComponents = components
j.exportJlcpcb(PCB, "production", True, SCH["KB"],
               "", "LCSC Part,LCSC", "JLCPCB_CORRECTION", None, False, "{}", False, True)
