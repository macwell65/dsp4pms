# -*- coding: utf-8 -*-
"""Generate KiCad 7 hierarchical schematic (label-based) from design.py"""
import os, sys, uuid, math, copy
sys.path.insert(0, os.path.dirname(__file__))
from sexp import parse, dump, find, find1, Str
from libs import get_symbol, pins as sym_pins
import design as D
from desc_en import en

OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/pms/kicad'
PROJ = 'DualESS_PMS'
os.makedirs(OUT, exist_ok=True)
U = lambda: str(uuid.uuid4())
ROOT_UUID = U()

# ---------------- custom symbol AMC131M03 ----------------
AMC_PINS = [  # num, name, type, side
    (1, 'DCDC_OUT', 'power_out', 'L'), (2, 'DCDC_HGND', 'power_in', 'L'), (3, 'HLDO_IN', 'power_in', 'L'),
    (4, 'HLDO_OUT', 'power_out', 'L'), (5, 'HGND', 'power_in', 'L'), (6, 'AIN2P/GPO', 'input', 'L'),
    (7, 'AIN12N', 'input', 'L'), (8, 'AIN1P', 'input', 'L'), (9, 'AIN0P', 'input', 'L'), (10, 'AIN0N', 'input', 'L'),
    (11, '~{SYNC}/~{RESET}', 'input', 'R'), (12, 'DOUT', 'tri_state', 'R'), (13, 'DVDD', 'power_in', 'R'),
    (14, 'DCDC_CAP', 'passive', 'R'), (15, 'DGND', 'power_in', 'R'), (16, '~{DRDY}', 'output', 'R'),
    (17, 'CLKIN', 'input', 'R'), (18, 'SCLK', 'input', 'R'), (19, '~{CS}', 'input', 'R'), (20, 'DIN', 'input', 'R')]

def amc_symbol():
    pins = []
    for num, name, typ, side in AMC_PINS:
        i = (num - 1) % 10
        y = 11.43 - i * 2.54
        x, ang = (-15.24, 0) if side == 'L' else (15.24, 180)
        pins.append(f'(pin {typ} line (at {x} {y} {ang}) (length 3.81) (name "{name}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))')
    s = f'''(symbol "AMC131M03" (in_bom yes) (on_board yes)
 (property "Reference" "U" (at -11.43 15.24 0) (effects (font (size 1.27 1.27)) (justify left)))
 (property "Value" "AMC131M03" (at -11.43 -15.24 0) (effects (font (size 1.27 1.27)) (justify left)))
 (property "Footprint" "Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
 (property "Datasheet" "https://www.ti.com/lit/pdf/SBAS994" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
 (property "Description" "3ch 24bit reinforced isolated delta-sigma ADC, integrated DC/DC" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
 (symbol "AMC131M03_0_1" (rectangle (start -11.43 13.97) (end 11.43 -13.97) (stroke (width 0.254) (type default)) (fill (type background)))
   (polyline (pts (xy 0 13.97) (xy 0 -13.97)) (stroke (width 0.254) (type dash)) (fill (type none))))
 (symbol "AMC131M03_1_1" {' '.join(pins)}))'''
    return parse(s)[0]

def ten6_symbol():
    L = [(22, '+VIN', 'power_in', 5.08), (23, '+VIN', 'passive', 2.54), (2, '-VIN', 'power_in', -2.54), (3, '-VIN', 'passive', -5.08)]
    Rr = [(14, '+VOUT', 'power_out', 5.08), (9, 'COM', 'power_out', 2.54), (16, 'COM', 'passive', 0), (11, '-VOUT', 'power_out', -5.08)]
    pins = []
    for num, name, typ, y in L:
        pins.append(f'(pin {typ} line (at -12.7 {y} 0) (length 3.81) (name "{name}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))')
    for num, name, typ, y in Rr:
        pins.append(f'(pin {typ} line (at 12.7 {y} 180) (length 3.81) (name "{name}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))')
    s = f'''(symbol "TEN6_DUAL" (in_bom yes) (on_board yes)
 (property "Reference" "U" (at -8.89 8.89 0) (effects (font (size 1.27 1.27)) (justify left)))
 (property "Value" "TEN 6-2423WIN" (at -8.89 -8.89 0) (effects (font (size 1.27 1.27)) (justify left)))
 (property "Footprint" "Package_DIP:DIP-24_W15.24mm" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
 (property "Datasheet" "https://www.tracopower.com/ten6win-datasheet" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
 (property "Description" "TRACO 6W isolated DC/DC DIP24, dual output" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
 (symbol "TEN6_DUAL_0_1" (rectangle (start -8.89 7.62) (end 8.89 -7.62) (stroke (width 0.254) (type default)) (fill (type background)))
   (polyline (pts (xy 0 7.62) (xy 0 -7.62)) (stroke (width 0.254) (type dash)) (fill (type none))))
 (symbol "TEN6_DUAL_1_1" {' '.join(pins)}))'''
    return parse(s)[0]

CUSTOM = {'PMS:AMC131M03': amc_symbol(), 'PMS:TEN6_DUAL': ten6_symbol()}
with open(f'{OUT}/PMS.kicad_sym', 'w') as f:
    f.write('(kicad_symbol_lib (version 20220914) (generator pms_gen)\n' + ''.join(dump(v, 1) for v in CUSTOM.values()) + ')\n')

_symcache = {}
def symdef(libid):
    if libid not in _symcache:
        _symcache[libid] = CUSTOM[libid] if libid in CUSTOM else get_symbol(libid)
    return _symcache[libid]

def bbox(sym):
    xs, ys = [], []
    for sub in find(sym, 'symbol'):
        for g in sub[2:]:
            if not isinstance(g, list): continue
            if g[0] == 'pin':
                at = find1(g, 'at'); xs.append(float(at[1])); ys.append(float(at[2]))
            for k in ('start', 'end', 'center'):
                e = find1(g, k)
                if e: xs.append(float(e[1])); ys.append(float(e[2]))
            pts = find1(g, 'pts')
            if pts:
                for xy in find(pts, 'xy'): xs.append(float(xy[1])); ys.append(float(xy[2]))
    if not xs: return (-2.54, -2.54, 2.54, 2.54)
    return (min(xs), min(ys), max(xs), max(ys))

def snap(v, g=2.54):
    return round(v / g) * g

# which nets are on multiple sheets
net_sheets = {}
for p in D.PARTS:
    for n in p['pins'].values():
        if n != 'NC': net_sheets.setdefault(n, set()).add(p['sheet'])
GLOBAL = {n for n, s in net_sheets.items() if len(s) > 1}

def fmt(v):
    return f'{v:.2f}'.rstrip('0').rstrip('.') if abs(v - round(v)) > 1e-9 else str(int(round(v)))

def lib_symbol_entry(libid):
    s = copy.deepcopy(symdef(libid))
    s[1] = Str(libid)
    return s

def make_sheet(sheet, sheet_uuid, block_uuid, page):
    parts = [p for p in D.PARTS if p['sheet'] == sheet]
    items = []
    used_libs = set()
    # layout: order by cluster, place in rows
    clusters = []
    for p in parts:
        c = p['cluster'] or 'misc'
        if c not in clusters: clusters.append(c)
    x0, y0 = 30.48, 30.48
    cx, cy, rowh = x0, y0, 0
    MAXW = 540
    placements = []
    for c in clusters:
        cps = [p for p in parts if (p['cluster'] or 'misc') == c]
        # cluster box layout: big parts first
        cps.sort(key=lambda p: -len(sym_pins(symdef(p['lib']))))
        bx, by, bh, cw = 0, 0, 0, 0
        local = []
        for p in cps:
            mnx, mny, mxx, mxy = bbox(symdef(p['lib']))
            w = (mxx - mnx) + 38.1  # room for labels both sides
            h = (mxy - mny) + 15.24
            if bx + w > 190 and bx > 0:
                bx = 0; by += bh; bh = 0
            local.append((p, bx - mnx + 19.05, by + mxy + 7.62))
            bx += w; bh = max(bh, h); cw = max(cw, bx)
        ch = by + bh
        if cx + cw > MAXW and cx > x0:
            cx = x0; cy += rowh + 12.7; rowh = 0
        for p, lx, ly in local:
            placements.append((p, snap(cx + lx), snap(cy + ly)))
        # cluster title
        items.append(f'(text "[{c}]" (at {fmt(cx)} {fmt(cy - 2.54)} 0) (effects (font (size 2.54 2.54) bold) (justify left bottom)) (uuid {U()}))')
        cx += cw + 12.7; rowh = max(rowh, ch)
    H = cy + rowh + 30
    paper = 'A1' if H <= 560 else ('A0' if H <= 800 else 'User')
    W = 841 if paper == 'A1' else 1189
    pwr_n = 0
    for p, sx, sy in placements:
        sym = symdef(p['lib']); used_libs.add(p['lib'])
        P = sym_pins(sym)
        ref = p['ref']
        is_flag = p['lib'] == 'power:PWR_FLAG'
        props = []
        mnx, mny, mxx, mxy = bbox(sym)
        props.append(f'(property "Reference" "{ref}" (at {fmt(sx)} {fmt(sy - mxy - 2.54)} 0) (effects (font (size 1.27 1.27)){" hide" if is_flag else ""}))')
        props.append(f'(property "Value" "{p["value"]}" (at {fmt(sx)} {fmt(sy - mny + 2.54)} 0) (effects (font (size 1.27 1.27))))')
        props.append(f'(property "Footprint" "{p["fp"]}" (at {fmt(sx)} {fmt(sy)} 0) (effects (font (size 1.27 1.27)) hide))')
        props.append(f'(property "Datasheet" "~" (at {fmt(sx)} {fmt(sy)} 0) (effects (font (size 1.27 1.27)) hide))')
        if p['mpn']:
            props.append(f'(property "MPN" "{p["mpn"]}" (at {fmt(sx)} {fmt(sy)} 0) (effects (font (size 1.27 1.27)) hide))')
        if p['desc']:
            props.append(f'(property "Note" "{en(p["desc"])}" (at {fmt(sx)} {fmt(sy - mny + 5.08)} 0) (effects (font (size 1.27 1.27)) (justify left)))')
        pinlines = ' '.join(f'(pin "{q["num"]}" (uuid {U()}))' for q in P)
        dnp = 'yes' if p['dnp'] else 'no'
        items.append(f'(symbol (lib_id "{p["lib"]}") (at {fmt(sx)} {fmt(sy)} 0) (unit 1) (in_bom {"no" if is_flag else "yes"}) (on_board {"no" if is_flag else "yes"}) (dnp {dnp}) (uuid {U()}) '
                     + ' '.join(props) + ' ' + pinlines +
                     f' (instances (project "{PROJ}" (path "/{ROOT_UUID}/{block_uuid}" (reference "{ref}") (unit 1)))))')
        seen_pos = set()
        for q in P:
            px, py = sx + q['x'], sy - q['y']
            key = (round(px, 2), round(py, 2))
            if q['hide']:
                continue  # stacked hidden pins share location with visible pin
            if key in seen_pos: continue
            seen_pos.add(key)
            net = p['pins'].get(q['num'])
            a = math.radians(q['ang'] + 180)
            dx, dy = round(math.cos(a)), -round(math.sin(a))
            if net is None:
                if q['type'] == 'no_connect': continue
                raise SystemExit(f'Unassigned pin {ref}.{q["num"]} ({q["name"]})')
            if net == 'NC':
                items.append(f'(no_connect (at {fmt(px)} {fmt(py)}) (uuid {U()}))')
                continue
            if is_flag:
                ex, ey = px, py
            else:
                ex, ey = px + dx * 2.54, py + dy * 2.54
                items.append(f'(wire (pts (xy {fmt(px)} {fmt(py)}) (xy {fmt(ex)} {fmt(ey)})) (stroke (width 0) (type default)) (uuid {U()}))')
            ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[(dx, dy)]
            if net in D.POWER_NETS and not is_flag:
                pl = D.POWER_NETS[net]; used_libs.add(pl); pwr_n += 1
                if net == 'GND':
                    rot = {270: 0, 0: 90, 90: 180, 180: 270}[ang]
                else:
                    rot = {90: 0, 180: 90, 270: 180, 0: 270}[ang]
                pref = f'#PWR{sheet[:2]}{pwr_n:04d}'
                items.append(f'(symbol (lib_id "{pl}") (at {fmt(ex)} {fmt(ey)} {rot}) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {U()}) '
                             f'(property "Reference" "{pref}" (at {fmt(ex)} {fmt(ey)} 0) (effects (font (size 1.27 1.27)) hide)) '
                             f'(property "Value" "{net}" (at {fmt(ex)} {fmt(ey + (3.81 if net == "GND" else -3.81))} 0) (effects (font (size 1.0 1.0)))) '
                             f'(property "Footprint" "" (at {fmt(ex)} {fmt(ey)} 0) (effects (font (size 1.27 1.27)) hide)) '
                             f'(property "Datasheet" "" (at {fmt(ex)} {fmt(ey)} 0) (effects (font (size 1.27 1.27)) hide)) '
                             f'(pin "1" (uuid {U()})) (instances (project "{PROJ}" (path "/{ROOT_UUID}/{block_uuid}" (reference "{pref}") (unit 1)))))')
                continue
            just = 'left' if ang in (0, 90) else 'right'
            if net in GLOBAL or is_flag:
                items.append(f'(global_label "{net}" (shape passive) (at {fmt(ex)} {fmt(ey)} {ang}) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify {just})) (uuid {U()}) '
                             f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {fmt(ex)} {fmt(ey)} 0) (effects (font (size 1.27 1.27)) hide)))')
            else:
                items.append(f'(label "{net}" (at {fmt(ex)} {fmt(ey)} {ang}) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid {U()}))')
    libs = '\n'.join(dump(lib_symbol_entry(l), 1) for l in sorted(used_libs))
    title = f'(title_block (title "DualESS PMS Carrier Rev0 - {sheet}") (date "2026-12-15") (rev "0") (company "Synergy / EWP DualESS") (comment 1 "Generated from design.py"))'
    paperline = f'(paper "{paper}")' if paper != 'User' else f'(paper "User" {fmt(W)} {fmt(H)})'
    txt = f'(kicad_sch (version 20230121) (generator eeschema) (uuid {sheet_uuid}) {paperline} {title}\n(lib_symbols\n{libs})\n' + '\n'.join(items) + \
          f'\n(sheet_instances (path "/" (page "{page}"))))\n'
    return txt

root_items = []
sheet_files = {}
for i, sh in enumerate(D.SHEETS):
    fn = f'{sh.lower()}.kicad_sch'
    su, bu = U(), U()
    sheet_files[sh] = (fn, su, bu)
    txt = make_sheet(sh, su, bu, str(i + 2))
    open(f'{OUT}/{fn}', 'w').write(txt)
    x, y = 25.4 + (i % 3) * 76.2, 38.1 + (i // 3) * 50.8
    root_items.append(f'(sheet (at {x} {y}) (size 63.5 38.1) (fields_autoplaced) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) (uuid {bu}) '
                      f'(property "Sheetname" "{sh}" (at {x} {y - 0.7} 0) (effects (font (size 1.5 1.5)) (justify left bottom))) '
                      f'(property "Sheetfile" "{fn}" (at {x} {y + 38.7} 0) (effects (font (size 1.27 1.27)) (justify left top))) '
                      f'(instances (project "{PROJ}" (path "/{ROOT_UUID}" (page "{i + 2}")))))')
notes = [
    'DualESS PMS Carrier Board Rev0',
    'MCU: TI LAUNCHXL-F28P65X (TMS320F28P650DK9) on BoosterPack site1+2 (J101-J104)',
    'LaunchPad settings: S4=UP(BP, GPIO4/5 to header), J16 shunt only if JP1 used (5V from carrier)',
    'Metering: 3x AMC131M03 @8.192MHz, CH0=V_LL diff (6x200k / 2.4k), CH1=I_PCC CT, CH2=I_LOAD CT, HGND=PE',
    'Comms: 3x ISOW1044 (MCANA PCS#1, MCANB PCS#2, CANA BMS), W5500 Modbus TCP',
    'Interlock: PCS_EN = GPIO AND WDOK (MAX6369) -> ULN2803 -> K7/K8',
]
for j, t in enumerate(notes):
    root_items.append(f'(text "{t}" (at 25.4 {150 + j * 6} 0) (effects (font (size 2 2)) (justify left bottom)) (uuid {U()}))')
root = f'(kicad_sch (version 20230121) (generator eeschema) (uuid {ROOT_UUID}) (paper "A3") (title_block (title "DualESS PMS Carrier Rev0") (date "2026-12-15") (rev "0") (company "Synergy / EWP DualESS"))\n(lib_symbols)\n' + \
       '\n'.join(root_items) + f'\n(sheet_instances (path "/" (page "1"))))\n'
open(f'{OUT}/{PROJ}.kicad_sch', 'w').write(root)
open(f'{OUT}/sym-lib-table', 'w').write('(sym_lib_table\n  (lib (name "PMS")(type "KiCad")(uri "${KIPRJMOD}/PMS.kicad_sym")(options "")(descr "PMS custom"))\n)\n')
open(f'{OUT}/{PROJ}.kicad_pro', 'w').write('{"meta":{"filename":"%s.kicad_pro","version":1},"sheets":[],"boards":[]}\n' % PROJ)
print('ok', OUT, 'global nets', len(GLOBAL))
