# bare flex spacer panel, gerbers only (no assembly); Dwgs.User carries the stiffener outlines
import kikit.export
from kikit.defs import Layer
import kikit.fab.jlcpcb as j
kikit.export.fullGerberPlotPlan.append(("DwgsUser", Layer.Dwgs_User, "Stiffener"))
j.exportJlcpcb("spacer-panel.kicad_pcb", "production", False, None, "", "LCSC Part,LCSC", "JLCPCB_CORRECTION", None, False, "{}", False, True)
