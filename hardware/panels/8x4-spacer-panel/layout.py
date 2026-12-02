# KiKit layout plugin: 8 x 4, the 8x3 order plus a top row of spacers, 4x 1u, 4x 0.5u (230.0 mm board area, JLC rails make it 240).
# Keyword sits at the left end of the bottom row so its USB-C faces out.
from kikit.plugin import LayoutPlugin, TabsPlugin
from kikit.units import mm
from pcbnew import VECTOR2I
from kikit.panelize import Origin
from shapely.geometry import LineString, box

H, P, KW = "src/keybit-hall.kicad_pcb", "src/keybit/keybit.kicad_pcb", "src/keyword/keyword.kicad_pcb"
N_COLS, N_ROWS, N_SPACERS, N_HALL = 8, 3, 0, 2   # spacer row on top + 21 plain + 2 hall + 1 keyword
S = "src/spacer/spacer-1u.kicad_pcb"
S75, S50 = "src/spacer/spacer-0.75u.kicad_pcb", "src/spacer/spacer-0.5u.kicad_pcb"
SPACER_ROW = [S] * 4 + [S50] * 4   # one per column, centred on it so each gets a tab to the keybit below (0.75u left out until it is on the 19.05 pitch)
CELL_W = {S75: 5.1375 * mm, S50: 9.525 * mm}   # how much narrower than a 25.05 mm cell (0.5u is on the 19.05 pitch, 0.75u still on 20.55)
# top row(s) start with the spacers, bottom row = keyword (USB-C at the bottom edge) + hall, rest plain
_cells = [S] * N_SPACERS + [P] * (N_COLS * (N_ROWS - 1) - N_SPACERS)
ROWS = [SPACER_ROW] + [_cells[i:i + N_COLS] for i in range(0, len(_cells), N_COLS)] + [[KW] + [H] * N_HALL + [P] * (N_COLS - 1 - N_HALL)]
# every board gets its own ref prefix (KW_, KB1_, KB2_, KH1_ ...) so JLC sees unique designators; fab.py maps them back
PREFIX = {KW: "KW", P: "KB", H: "KH", S: "SPA", S75: "SPB", S50: "SPC"}  # spacers have no parts
TAB_W = 1 * mm
MIN_CLEAR = 0.08 * mm   # tab edge to edge-pad edge (keybit centre tab has 0.19)

class Layout(LayoutPlugin):
    def buildLayout(self, panel, inputFile, sourceArea):
        net = lambda n, o: self.netPattern.format(n=n, orig=o)
        count = {}
        y, first = 0, True
        for row in ROWS:
            x, h = 0, 0
            for f in row:
                count[f] = count.get(f, 0) + 1
                pre = PREFIX[f] + ("" if f == KW else str(count[f])) + "_"
                # 3 mm tolerance keeps the keyword USB-C (overhangs south edge by ~2 mm)
                bb = panel.appendBoard(f, VECTOR2I(int(x + CELL_W.get(f, 0) / 2), int(y)), origin=Origin.TopLeft,
                                       tolerance=3 * mm, netRenamer=net,
                                       refRenamer=lambda n, o, pre=pre: pre + o,
                                       bakeRef=False,  # refs stay hidden like on the boards (baking printed every ref on the silk)
                                       inheritDrc=first and f in (H, P))  # .kicad_dru files are identical
                first = first and f not in (H, P)
                x += bb.GetWidth() + int(CELL_W.get(f, 0)) + self.hspace
                h = max(h, bb.GetHeight())
            y += h + self.vspace
        return panel.substrates

class Tabs(TabsPlugin):
    # One 1 mm tab per pair of neighbouring flaps, placed where it clears the edge pads of both
    # boards the most (between pads, like the keybit centre tab); ties go to the board centre.
    def buildTabs(self, panel):
        subs = panel.substrates
        pads = [p.GetPosition() for p in panel.board.GetPads()]
        tabs = []
        for a in subs:
            for b in subs:
                ax0, ay0, ax1, ay1 = a.bounds(); bx0, by0, bx1, by1 = b.bounds()
                if 0 < by0 - ay1 < 6 * mm and min(ax1, bx1) > max(ax0, bx0):    # b below a
                    t = self._place(a, b, max(ax0, bx0), min(ax1, bx1), ay1, by0, (ax0 + ax1) / 2, pads, True)
                elif 0 < bx0 - ax1 < 6 * mm and min(ay1, by1) > max(ay0, by0):  # b right of a
                    t = self._place(a, b, max(ay0, by0), min(ay1, by1), ax1, bx0, (ay0 + ay1) / 2, pads, False)
                else:
                    continue
                if t is not None:
                    tabs.append(t)
        panel.boardSubstrate.union(tabs)
        return []

    @staticmethod
    def _place(a, b, lo, hi, e0, e1, centre, pads, vert):
        P = (lambda u, v: (u, v)) if vert else (lambda u, v: (v, u))
        eps = 0.01 * mm
        near = [(p.x if vert else p.y) for p in pads
                if abs((p.y if vert else p.x) - e0) < 2 * mm or abs((p.y if vert else p.x) - e1) < 2 * mm]
        near = [c for c in near if lo - 2 * mm < c < hi + 2 * mm]
        best = None
        for i in range(int(lo), int(hi), int(0.01 * mm)):
            # tab edge plus 0.3 mm must sit on straight flap edge of both boards
            ea = LineString([P(i - TAB_W / 2 - 0.3 * mm, e0 - eps), P(i + TAB_W / 2 + 0.3 * mm, e0 - eps)])
            eb = LineString([P(i - TAB_W / 2 - 0.3 * mm, e1 + eps), P(i + TAB_W / 2 + 0.3 * mm, e1 + eps)])
            if not (ea.within(a.substrates) and eb.within(b.substrates)):
                continue
            clr = min([abs(i - c) - 0.5 * mm - TAB_W / 2 for c in near] or [9 * mm])  # edge pads are 1 mm
            key = (round(clr / 1e4), -abs(i - centre))
            if clr >= MIN_CLEAR and (best is None or key > best[0]):
                best = (key, i)
        if best is None:
            return None
        i = best[1]
        return box(*P(i - TAB_W / 2, e0 - eps), *P(i + TAB_W / 2, e1 + eps)) if vert else \
               box(e0 - eps, i - TAB_W / 2, e1 + eps, i + TAB_W / 2)
