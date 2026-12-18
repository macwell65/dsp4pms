# -*- coding: utf-8 -*-
"""Build DualESS PMS PCB Rev0a: 2 layers, 230 x 150 mm (KiCad 7 pcbnew API, system python3)."""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(__file__))
import pcbnew
from pcbnew import FromMM as M, VECTOR2I
from sexp import parse, find, find1
import design as D

OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/pms/kicad'
PROJ = 'DualESS_PMS'
FPDIR = '/usr/share/kicad/footprints'
BW, BH = 230.0, 150.0
LP_SITE2_DX = 68.58     # !!! site1->site2 distance (2.70in) : VERIFY on real LAUNCHXL-F28P65X before fab
LP_BLOCKB_DY = -43.18   # J4 column 1.7in from J1 (BoosterPack std)

# ---- netlist from KiCad export (authoritative pad nets incl. hidden pins)
t = parse(open('/tmp/pms.net').read())[0]
padnet = {}
for n in find(find1(t, 'nets'), 'net'):
    name = find1(n, 'name')[1]
    if name.startswith('unconnected'): continue
    for x in find(n, 'node'):
        padnet[(find1(x, 'ref')[1], find1(x, 'pin')[1])] = name
def short(n):
    return n.split('/')[-1]

board = pcbnew.BOARD()
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.SetBoardThickness(M(1.6))

nets = {}
def getnet(name):
    if name not in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name] = ni
    return nets[name]

# ---- clusters with domain split
def nets_of(p):
    return {v for v in p['pins'].values() if v != 'NC'}
def domain_cluster(p):
    c = p['cluster'] or 'MISC'
    ns = nets_of(p)
    m = re.match(r'CAN(\d)$', c)
    if m and p['lib'] != 'Interface_CAN_LIN:ISOW1044':
        k = m.group(1)
        iso = {f'CAN{k}_{s}' for s in ('VISO', 'VISOIN', 'GND2', 'GISO', 'H', 'L', 'TJ')}
        if ns & iso: return c + '_ISO'
    m = re.match(r'AMC(\d)$', c)
    if m and p['lib'] != 'PMS:AMC131M03':
        k = m.group(1)
        if any(n.startswith((f'AMC{k}_', f'HGND{k}', 'IP_', 'IL_')) and n not in (f'AMC{k}_DCDCCAP', f'AMC_CLK{k}') for n in ns) \
                and not ns & {'+3V3', 'GND', 'AMC_CLK_SRC'}:
            if 'DNP burden' in p['value'] or (p['value'] == '0R' and any(n.startswith(('IP_', 'IL_')) for n in ns)):
                return 'CTIN'
            return c + '_HV'
    m = re.match(r'DI(\d)$', c)
    if m and p['lib'] != 'Isolator:ISO1212' and not p['lib'].startswith('Connector:Screw'):
        if any(n.startswith('DIN') or n == 'DI_COM' for n in ns): return c + '_FIELD'
    return c


# ---- load footprints
placed = {}
fps = {}
for p in D.PARTS:
    if p['ref'].startswith('#'): continue
    lib, name = p['fp'].split(':')
    fp = pcbnew.FootprintLoad(f'{FPDIR}/{lib}.pretty', name)
    if fp is None: raise SystemExit('footprint missing ' + p['fp'])
    fp.SetReference(p['ref']); fp.SetValue(p['value'])
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    if p['dnp']:
        try: fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM)
        except Exception: pass
    board.Add(fp)
    for pad in fp.Pads():
        n = p['pins'].get(pad.GetNumber()) or padnet.get((p['ref'], pad.GetNumber()))  # design.py names first
        if n == 'NC': n = None
        if n: pad.SetNet(getnet(short(n)))
    fps[p['ref']] = (fp, p)

def put(fp, x, y, rot=0):
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(VECTOR2I(M(x), M(y)))
    # align courtyard/bbox origin offset: keep footprint origin at (x,y)

def bb(fp):
    b = fp.GetBoundingBox(False, False)
    return pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight())


# ======================= Rev0a placement: 230 x 150 mm, 2 layers =======================
# Zones: HV metering top-left (x<80.5, y<93) | sensor supply + CT terminals bottom-left |
#        power / CAN / ETH along top | LaunchPad centre | DI right edge | relays + DO bottom-right
R = {
    'AMC1_HV': (62.5, 16, 12, 22), 'AMC2_HV': (62.5, 41, 12, 22), 'AMC3_HV': (62.5, 66, 12, 22),
    'AMC1': (87.5, 18, 15, 17), 'AMC2': (87.5, 43, 15, 17), 'AMC3': (87.5, 68, 15, 17), 'OSC': (87.5, 87, 15, 7),
    'PWR_IN': (104, 14, 34, 14), 'BUCK5': (104, 29, 17, 28), 'BUCK33': (121.5, 29, 17, 28),
    'CAN1_ISO': (140, 14, 17, 14), 'CAN2_ISO': (158, 14, 17, 14), 'CAN3_ISO': (176, 14, 17, 14),
    'CAN1': (140, 43, 17, 14), 'CAN2': (158, 43, 17, 14), 'CAN3': (176, 43, 17, 14),
    'ETH': (194.5, 30, 35, 26),
    'SPWR': (36, 97, 42, 22), 'CTIN': (3, 122, 75, 12), 'DAC': (82, 98, 21, 30),
    'WD': (106.5, 67, 30, 15), 'EXP': (138, 67, 32, 15), 'MON': (106.5, 84, 20, 12), 'LPPWR': (128, 84, 16, 10),
    'RLY': (146, 84, 26, 12), 'DI1': (178, 67, 20, 14), 'DI2': (178, 83, 20, 14), 'MISC': (106.5, 97, 40, 3),
    'DI1_FIELD': (207, 57, 11.5, 27), 'DI2_FIELD': (207, 86, 11.5, 27),
}

def put_bb(fp, x, y, rot=0):
    """place so that the footprint bounding box top-left lands on (x, y)"""
    put(fp, 0, 0, rot)
    bx, by, bw, bh_ = bb(fp)
    put(fp, x - bx, y - by, rot)
    return bw, bh_

BB = {  # ref -> (bbox x, bbox y, rot)
    # top edge terminals, wire entry up (rot 180)
    'J4': (10, 1, 180), 'J1': (106, 1, 180), 'J7': (140, 1, 180), 'J8': (158, 1, 180), 'J9': (176, 1, 180),
    'J10': (207.4, 9, 90),                              # RJ45, opening to right edge
    # bottom edge terminals, plug/wire entry down (rot 0)
    'J5': (7.6, 136.3, 0), 'J6': (72.4, 136.3, 0), 'J13': (137.2, 138.9, 0), 'J14': (179.7, 138.9, 0),
    # right edge DI terminals (rot 90 -> entry to the right)
    'J11': (219, 57, 90), 'J12': (219, 86, 90),
    'U21': (3, 98, 90),                                 # +-15V DC/DC DIP24
}
CENTER = {  # ref -> (x, y, rot) footprint origin
    'H1': (4, 4, 0), 'H2': (226, 4, 0), 'H3': (4, 146, 0), 'H4': (226, 146, 0),
    'U8': (80.5, 27, 0), 'U9': (80.5, 52, 0), 'U10': (80.5, 77, 0),          # HV pins left, centre line = HV boundary
    'U11': (148.2, 35.5, 90), 'U12': (166.2, 35.5, 90), 'U13': (184.2, 35.5, 90),  # bus side up
    'U15': (203, 64, 180), 'U16': (203, 76, 180), 'U17': (203, 92, 180), 'U18': (203, 104, 180),  # field side right
}
for ref, (x, y, r) in CENTER.items():
    put(fps[ref][0], x, y, r); placed[ref] = 1
for ref, (x, y, r) in BB.items():
    put_bb(fps[ref][0], x, y, r); placed[ref] = 1
# U14 W5500 inside ETH region via packer.  LaunchPad headers: site1 bbox left x=104, row A bbox top y=101
fp101 = fps['J101'][0]
put(fp101, 0, 0, 90); bx, by, bw, bh_ = bb(fp101)
LP_X0, LP_Y0 = 104 - bx, 101 - by
for ref, (dx, dy) in {'J101': (0, 0), 'J102': (0, LP_BLOCKB_DY), 'J103': (LP_SITE2_DX, 0), 'J104': (LP_SITE2_DX, LP_BLOCKB_DY)}.items():
    put(fps[ref][0], LP_X0 + dx, LP_Y0 + dy, 90); placed[ref] = 1
# fuses: R/S/T stacked, 10 mm pitch (>= 2.5 mm creepage between phases)
for i, ref in enumerate(sorted([r for r, (f, p) in fps.items() if p['lib'] == 'Device:Fuse' and p['cluster'] == 'MAINS'], key=lambda r: int(r[1:]))):
    put_bb(fps[ref][0], 3, 18 + 10 * i, 0); placed[ref] = 1
# relays: one row of 8, rotated 90 (11.6 x 21.7), above DO terminals
rl = sorted([r for r, (f, p) in fps.items() if p['lib'] == 'Relay:G5Q-1A'], key=lambda r: int(r[1:]))
for i, ref in enumerate(rl):
    put_bb(fps[ref][0], 120 + i * 12.3, 112, 90); placed[ref] = 1
# HV dividers: per phase two straight chains (VX leg row, VY leg row) 8 mm apart, 1206 end to end
def chain(start, k):
    seq, net = [], start
    vdiv = [r for r, (f, p) in fps.items() if p['cluster'] == f'VDIV{k}']
    while True:
        nxt = [r for r in vdiv if r not in seq and net in fps[r][1]['pins'].values()]
        if not nxt: return seq
        r = nxt[0]; seq.append(r)
        pv = fps[r][1]['pins']; net = pv['2'] if pv['1'] == net else pv['1']
for k in (1, 2, 3):
    y0 = 17 + 25 * (k - 1)
    for row, start in enumerate((D.VX[k], D.VY[k])):
        for i, ref in enumerate(chain(start, k)):
            put_bb(fps[ref][0], 29.5 + 5.4 * i, y0 + 1 + 8 * row, 0); placed[ref] = 1

# shelf packer for the rest
from collections import defaultdict
groups = defaultdict(list)
for ref, (fp, p) in fps.items():
    if ref in placed: continue
    groups[domain_cluster(p)].append(ref)
warn = []
for g, refs in groups.items():
    if g not in R:
        warn.append(f'no region for {g}: {refs}'); reg = R['MISC']
    else:
        reg = R[g]
    x0, y0, w, h = reg
    refs.sort(key=lambda r: (-bb(fps[r][0])[2] * bb(fps[r][0])[3], r))
    cx, cy, rowh = x0, y0, 0
    for r in refs:
        fp = fps[r][0]
        put(fp, 0, 0, 0)
        bx, by, bw, bh_ = bb(fp)
        if cx + bw > x0 + w + 0.01 and cx > x0:
            cx = x0; cy += rowh + 0.6; rowh = 0
        put(fp, cx - bx, cy - by, 0)
        cx += bw + 0.6; rowh = max(rowh, bh_)
    if cy + rowh > y0 + h + 0.5:
        warn.append(f'region overflow {g}: used {cy + rowh - y0:.1f} of {h}')

# ---- board outline
def seg(x1, y1, x2, y2, layer=pcbnew.Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(VECTOR2I(M(x1), M(y1))); s.SetEnd(VECTOR2I(M(x2), M(y2)))
    s.SetLayer(layer); s.SetWidth(M(w)); board.Add(s)
for a, b in [((0, 0), (BW, 0)), ((BW, 0), (BW, BH)), ((BW, BH), (0, BH)), ((0, BH), (0, 0))]:
    seg(*a, *b)
# HV boundary on silk (AMC centre line x=80.5, below phase 3 y=93)
for a, b in [((0, 93), (80.5, 93)), ((80.5, 93), (80.5, 15))]:
    seg(*a, *b, layer=pcbnew.F_SilkS, w=0.3)
def text(s, x, y, size=1.5, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(VECTOR2I(M(x), M(y)))
    t.SetTextSize(VECTOR2I(M(size), M(size))); t.SetTextThickness(M(size * 0.15)); t.SetLayer(layer); board.Add(t)
text('DualESS PMS Carrier Rev0a  2026-12-16', 160, 109.5, 1.2)
text('!! HIGH VOLTAGE 380VAC !!', 40, 91, 1.6)
text('CT_PCC (PCC sensors)', 40, 126.5, 1.2)
text('CT_LOAD (load sensors)', 104, 126.5, 1.2)
# per-pin silk labels on the measurement terminals
def pin_labels(ref, labels, dy, size=1.0):
    fp = fps[ref][0]
    for pad in fp.Pads():
        n = pad.GetNumber()
        if not n.isdigit(): continue
        p = pad.GetPosition()
        text(labels[int(n) - 1], pcbnew.ToMM(p.x), pcbnew.ToMM(p.y) + dy, size)
pin_labels('J4', ['R', 'S', 'T', 'E'], 4.4, 1.2)
CTL = ['+15', 'Ir', '0V', '-15', '+15', 'Is', '0V', '-15', '+15', 'It', '0V', '-15']
pin_labels('J5', CTL, -4.6, 0.9)
pin_labels('J6', CTL, -4.6, 0.9)


# ---- zones (2 layers): GND pour on both layers except isolated / HV / contact areas
def rect_poly(x0, y0, x1, y1):
    pts = pcbnew.VECTOR_VECTOR2I()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        pts.append(VECTOR2I(M(x), M(y)))
    return pts
def add_zone(netname, layer, x0, y0, x1, y1, prio=0):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(getnet(netname))
    z.AddPolygon(rect_poly(x0, y0, x1, y1))
    z.SetLocalClearance(M(0.3)); z.SetMinThickness(M(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(M(0.4)); z.SetThermalReliefSpokeWidth(M(0.5))
    z.SetAssignedPriority(prio)
    board.Add(z); return z
def keepout(x0, y0, x1, y1, layers=(pcbnew.F_Cu, pcbnew.B_Cu)):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for l in layers: ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    z.AddPolygon(rect_poly(x0, y0, x1, y1))
    board.Add(z)
add_zone('GND', pcbnew.B_Cu, 0.5, 0.5, BW - 0.5, BH - 0.5)
add_zone('GND', pcbnew.F_Cu, 0.5, 0.5, BW - 0.5, BH - 0.5)
add_zone('PE', pcbnew.B_Cu, 0.5, 94, 80, 134, prio=1)     # sensor domain reference (SENS_0V / HGND bonded to PE)
KEEPOUTS = [
    (0, 0, 80.5, 93),        # HV metering + AMC high side
    (0, 93, 80.5, BH),       # sensor supply / CT terminals (PE domain): no GND pour
    (80.5, 134, 137, BH),    # CT_LOAD terminal strip
    (138, 0, 194, 35.5),     # CAN isolated sides (ISOW centre y=35.5)
    (206.5, 55, BW, 114),    # DI field side
    (118, 110, BW, BH),      # relays + DO contacts (250 VAC)
]
for k in KEEPOUTS: keepout(*k)

pcbfile = f'{OUT}/{PROJ}.kicad_pcb'
board.Save(pcbfile)

# ---- project file with net classes
classes = [
    {"name": "Default", "clearance": 0.2, "track_width": 0.25, "via_diameter": 0.6, "via_drill": 0.3,
     "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_gap": 0.25, "diff_pair_width": 0.2,
     "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"},
    {"name": "POWER", "clearance": 0.25, "track_width": 0.8, "via_diameter": 0.8, "via_drill": 0.4},
    {"name": "HV", "clearance": 1.2, "track_width": 0.5, "via_diameter": 1.0, "via_drill": 0.5},
    {"name": "CONTACT", "clearance": 2.0, "track_width": 1.5, "via_diameter": 1.2, "via_drill": 0.6},
    {"name": "ISO", "clearance": 0.25, "track_width": 0.3, "via_diameter": 0.6, "via_drill": 0.3},
]
for c in classes[1:]:
    for k, v in classes[0].items():
        c.setdefault(k, v)
patterns = []
for pat in ['R', 'S', 'T', 'R_F', 'S_F', 'T_F', 'AMC?_VPd*', 'AMC?_VNd*']:
    patterns.append({"netclass": "HV", "pattern": pat})
for pat in ['DO*_A', 'DO*_B']:
    patterns.append({"netclass": "CONTACT", "pattern": pat})
for pat in ['+24V*', '+5V', '+3V3', 'GND', 'PE', 'SW_*', 'LP_5V*', 'K?_C', '+15V_S', '-15V_S', 'SENS_0V']:
    patterns.append({"netclass": "POWER", "pattern": pat})
for pat in ['CAN?_*H', 'CAN?_L', 'CAN?_GISO', 'CAN?_VISO*', 'CAN?_GND2', 'CAN?_TJ']:
    patterns.append({"netclass": "ISO", "pattern": pat})
pro = {
    "board": {"design_settings": {"defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2},
                                   "rules": {"min_clearance": 0.15, "min_track_width": 0.15, "min_via_diameter": 0.5,
                                             "min_through_hole_diameter": 0.3, "min_hole_to_hole": 0.25,
                                             "min_copper_edge_clearance": 0.4, "min_hole_clearance": 0.25},
                                   "track_widths": [0.25, 0.4, 0.8, 1.5], "via_dimensions": [{"diameter": 0.6, "drill": 0.3}, {"diameter": 0.8, "drill": 0.4}]}},
    "meta": {"filename": f"{PROJ}.kicad_pro", "version": 1},
    "net_settings": {"classes": classes, "meta": {"version": 3}, "netclass_patterns": patterns},
    "sheets": [], "boards": []
}
json.dump(pro, open(f'{OUT}/{PROJ}.kicad_pro', 'w'), indent=1)
print('saved', pcbfile, 'footprints', len(fps), 'nets', len(nets))
for w in warn: print('WARN', w)
