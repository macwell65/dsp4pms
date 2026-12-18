# -*- coding: utf-8 -*-
"""Build DualESS PMS PCB (KiCad 7 pcbnew API, system python3)."""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(__file__))
import pcbnew
from pcbnew import FromMM as M, VECTOR2I
from sexp import parse, find, find1
import design as D

OUT = '/home/claude/pms/kicad'
PROJ = 'DualESS_PMS'
FPDIR = '/usr/share/kicad/footprints'
BW, BH = 280.0, 170.0
LP_X0, LP_Y0 = 125.0, 150.0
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
board.SetCopperLayerCount(4)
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

# region: (x0, y0, w, h)
R = {
    'MAINS': (3, 16, 38, 60), 'VDIV1': (42, 3, 32, 30), 'VDIV2': (42, 35, 32, 30), 'VDIV3': (42, 67, 32, 30),
    'AMC1_HV': (75, 4, 16, 28), 'AMC2_HV': (75, 36, 16, 28), 'AMC3_HV': (75, 68, 16, 28),
    'AMC1': (103, 5, 22, 26), 'AMC2': (103, 37, 22, 26), 'AMC3': (103, 69, 22, 26),
    'OSC': (103, 97, 22, 10), 'CTIN': (3, 112, 60, 42),
    'PWR_IN': (128, 12, 30, 34), 'BUCK5': (159, 4, 18, 42), 'BUCK33': (178, 4, 18, 42),
    'CAN1_ISO': (198, 14, 25, 13), 'CAN2_ISO': (224, 14, 25, 13), 'CAN3_ISO': (250, 14, 26, 13),
    'CAN1': (198, 36, 25, 9), 'CAN2': (224, 36, 25, 9), 'CAN3': (250, 36, 26, 9),
    'ETH': (220, 48, 38, 28), 'RLY': (183, 87.5, 34, 15),
    'DI1_FIELD': (66, 133, 28, 22), 'DI2_FIELD': (95, 133, 28, 22), 'DI1': (66, 112, 28, 8), 'DI2': (95, 112, 28, 8),
    'EXP': (151, 89, 28, 16), 'WD': (151, 112, 40, 30), 'LPPWR': (151, 144, 40, 8),
    'DAC': (151, 48, 30, 38), 'MON': (183, 48, 30, 37), 'MISC': (128, 88, 20, 14),
}
FIXED = {  # ref -> (x, y, rot)
    'H1': (4, 4, 0), 'H2': (BW - 4, 4, 0), 'H3': (4, BH - 4, 0), 'H4': (255, BH - 4, 0),
    'U8': (97, 16, 0), 'U9': (97, 48, 0), 'U10': (97, 80, 0),
    'U11': (211, 30, 90), 'U12': (237, 30, 90), 'U13': (263, 30, 90),
    'U14': (234, 62, 0),
    'U15': (72, 121, 270), 'U16': (85, 121, 270), 'U17': (101, 121, 270), 'U18': (114, 121, 270),
    'J101': (LP_X0, LP_Y0, 90), 'J102': (LP_X0, LP_Y0 + LP_BLOCKB_DY, 90),
    'J103': (LP_X0 + LP_SITE2_DX, LP_Y0, 90), 'J104': (LP_X0 + LP_SITE2_DX, LP_Y0 + LP_BLOCKB_DY, 90),
}
# terminals / big parts by role
TERM_POS = {}
relay_i = 0
def term_place(p):
    d = p['desc']
    if d.startswith('24VDC'): return (130, 6.5, 0)
    if d.startswith('계통 전압'): return (14, 7.5, 0)
    if d.startswith('PCC CT'): return (11, 162, 0)
    if d.startswith('부하측 CT'): return (44, 162, 0)
    if d.startswith('DI1~4'): return (78, 162, 0)
    if d.startswith('DI5~8'): return (106, 162, 0)
    if d.startswith('DO1~4'): return (272, 82, 270)
    if d.startswith('DO5~6'): return (272, 125, 270)
    m = re.search(r'(PCS#1|PCS#2|BMS)', d)
    if m:
        k = {'PCS#1': 0, 'PCS#2': 1, 'BMS': 2}[m.group(1)]
        return (202 + 26 * k, 6.5, 0)
    return None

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
        n = padnet.get((p['ref'], pad.GetNumber()))
        if n: pad.SetNet(getnet(short(n)))
    fps[p['ref']] = (fp, p)

def put(fp, x, y, rot=0):
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(VECTOR2I(M(x), M(y)))
    # align courtyard/bbox origin offset: keep footprint origin at (x,y)

def bb(fp):
    b = fp.GetBoundingBox(False, False)
    return pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight())

# fixed + terminals + relays
relays = []
for ref, (fp, p) in fps.items():
    if ref in FIXED:
        put(fp, *FIXED[ref]); placed[ref] = 1; continue
    if p['lib'].startswith('Connector:Screw_Terminal'):
        pos = term_place(p)
        if pos: put(fp, *pos); placed[ref] = 1; continue
    if p['lib'] == 'Relay:G5Q-1A':
        relays.append(ref)
    if p['lib'] == 'Connector:RJ45_Hanrun_HR911105A_Horizontal':
        put(fp, 262, 56, 90); placed[ref] = 1
for i, ref in enumerate(sorted(relays, key=lambda r: int(r[1:]))):
    col, row = i // 4, i % 4
    put(fps[ref][0], 222 + col * 24, 88 + row * 20, 0); placed[ref] = 1
# 4 fuse holders in MAINS region, vertical stack
fuse_y = 20
for ref, (fp, p) in fps.items():
    if p['lib'] == 'Device:Fuse' and p['cluster'] == 'MAINS':
        put(fp, 8, fuse_y, 0); placed[ref] = 1; fuse_y += 13

# shelf packer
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
        if bw > bh_ * 1.6 and bw > w * 0.6:   # rotate long parts if they don't fit
            pass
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
# HV boundary marking on silk
for a, b in [((0, 110), (96, 110)), ((96, 110), (96, 0))]:
    seg(*a, *b, layer=pcbnew.F_SilkS, w=0.3)

def text(s, x, y, size=1.5, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(VECTOR2I(M(x), M(y)))
    t.SetTextSize(VECTOR2I(M(size), M(size))); t.SetTextThickness(M(size * 0.15)); t.SetLayer(layer); board.Add(t)
text('DualESS PMS Carrier Rev0  2026-12-15', 150, 168, 1.6)
text('!! HIGH VOLTAGE 380VAC !!', 40, 107, 1.8)
text('LaunchPad F28P65X site1', LP_X0 + 11, LP_Y0 - 6, 1.2)
text('LaunchPad site2 (VERIFY OFFSET)', LP_X0 + LP_SITE2_DX + 11, LP_Y0 - 6, 1.2)

# ---- zones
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
def keepout(x0, y0, x1, y1, layers=(pcbnew.In1_Cu, pcbnew.In2_Cu)):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for l in layers: ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    z.AddPolygon(rect_poly(x0, y0, x1, y1))
    board.Add(z)
add_zone('GND', pcbnew.In1_Cu, 0.5, 0.5, BW - 0.5, BH - 0.5)
add_zone('+3V3', pcbnew.In2_Cu, 0.5, 0.5, BW - 0.5, BH - 0.5)
KEEPOUTS = [
    (0, 0, 97, 110),        # HV metering + AMC high side
    (0, 110, 64, BH),       # CT inputs (PE domain)
    (196, 0, BW, 30.5),     # CAN isolated sides (U11-13 center y=30)
    (65, 121, 124, BH),     # DI field side (ISO1212 center y=121)
    (218, 78, BW, BH),      # relays + DO terminals (230VAC contacts): no inner planes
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
for pat in ['R', 'S', 'T', 'R_F', 'S_F', 'T_F', 'AMC?_VPd*', 'AMC?_VNd*', 'AMC?_VYS']:
    patterns.append({"netclass": "HV", "pattern": pat})
for pat in ['DO*_A', 'DO*_B']:
    patterns.append({"netclass": "CONTACT", "pattern": pat})
for pat in ['+24V*', '+5V', '+3V3', 'GND', 'PE', 'SW_*', 'LP_5V*', 'K?_C']:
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
