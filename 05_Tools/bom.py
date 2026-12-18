# -*- coding: utf-8 -*-
"""BOM CSV from design.py (same format as PMS_Rev0_BOM.csv)"""
import csv, re, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import design as D
out = sys.argv[1]
ORDER = ['C', 'D', 'F', 'FB', 'H', 'J', 'JP', 'K', 'L', 'Q', 'R', 'TH', 'U', 'X', 'Y']
def key(ref):
    m = re.match(r'([A-Z]+)(\d+)', ref); return (m.group(1), int(m.group(2)))
groups = {}
for p in D.PARTS:
    if p['ref'].startswith('#'): continue
    k = (p['dnp'], key(p['ref'])[0], p['value'], p['mpn'], p['fp'])
    groups.setdefault(k, []).append(p['ref'])
rows = []
for k, refs in groups.items():
    refs.sort(key=key)
    rows.append((k, refs))
rows.sort(key=lambda r: (r[0][0], ORDER.index(r[0][1]) if r[0][1] in ORDER else 99, key(r[1][0])[1]))
with open(out, 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f)
    w.writerow(['Qty', 'Reference', 'Value', 'MPN / Spec', 'Footprint', 'Note'])
    w.writerow([1, 'LP1 (supplied separately)', 'LAUNCHXL-F28P65X', 'TI LAUNCHXL-F28P65X', 'BoosterPack site1+2', 'Not assembled on carrier'])
    for (dnp, pre, val, mpn, fp), refs in rows:
        w.writerow([len(refs), ', '.join(refs), val, mpn, fp.split(':')[-1], 'DNP' if dnp else ''])
    w.writerow([6, 'off-board', 'HTR 300-SB', 'LEM HTR 300-SB 분할코어 홀 전류센서 (PCC 3 + 부하 3)', '-', '보드 미실장, 케이블 외경 ≤21 mm 확인'])
print('rows', len(rows) + 2)
