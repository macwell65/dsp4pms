# -*- coding: utf-8 -*-
"""DualESS PMS Carrier Board Rev0 - single source of truth (netlist + BOM data).
MCU: TI LAUNCHXL-F28P65X plugged onto BoosterPack sites 1 & 2.
"""
PARTS = []
SHEETS = ['POWER', 'MCU_IF', 'METER', 'COMM', 'IO']
_cnt = {}

def part(prefix, lib, value, fp, pins, sheet, mpn='', dnp=False, desc='', ref=None, cluster=None):
    if ref is None:
        _cnt[prefix] = _cnt.get(prefix, 0) + 1
        ref = f"{prefix}{_cnt[prefix]}"
    PARTS.append(dict(ref=ref, lib=lib, value=value, fp=fp, pins={str(k): v for k, v in pins.items()},
                      sheet=sheet, mpn=mpn, dnp=dnp, desc=desc, cluster=cluster))
    return ref

FP_R0603 = 'Resistor_SMD:R_0603_1608Metric'
FP_R1206 = 'Resistor_SMD:R_1206_3216Metric'
FP_R2512 = 'Resistor_SMD:R_2512_6332Metric'
FP_C0402 = 'Capacitor_SMD:C_0402_1005Metric'
FP_C0603 = 'Capacitor_SMD:C_0603_1608Metric'
FP_C0805 = 'Capacitor_SMD:C_0805_2012Metric'
FP_C1206 = 'Capacitor_SMD:C_1206_3216Metric'
FP_C1210 = 'Capacitor_SMD:C_1210_3225Metric'
FP_C1812 = 'Capacitor_SMD:C_1812_4532Metric'
FP_FB0603 = 'Inductor_SMD:L_0603_1608Metric'
FP_FB0402 = 'Inductor_SMD:L_0402_1005Metric'
FP_LED = 'LED_SMD:LED_0603_1608Metric'

def R(a, b, val, sheet, fp=FP_R0603, mpn='', dnp=False, cluster=None, desc='', ref=None):
    return part('R', 'Device:R', val, fp, {1: a, 2: b}, sheet, mpn or f'RES {val} {fp.split(":")[1].split("_")[1]} 1%', dnp, desc, ref=ref, cluster=cluster)

def C(a, b, val, sheet, fp=FP_C0603, mpn='', dnp=False, cluster=None, desc='', ref=None):
    return part('C', 'Device:C', val, fp, {1: a, 2: b}, sheet, mpn or f'CAP {val} {fp.split(":")[1].split("_")[1]}', dnp, desc, ref=ref, cluster=cluster)

def FB(a, b, sheet, val='BLM18PG221SN1', fp=FP_FB0603, cluster=None, ref=None):
    return part('FB', 'Device:FerriteBead_Small', val, fp, {1: a, 2: b}, sheet, 'Murata ' + val, ref=ref, cluster=cluster)

def LED(anode_net, cathode_net, sheet, color='GRN', cluster=None, desc='', ref=None):
    return part('D', 'Device:LED', f'LED_{color}', FP_LED, {1: cathode_net, 2: anode_net}, sheet,
                f'LED 0603 {color}', cluster=cluster, desc=desc, ref=ref)

def TB(nets, sheet, pitch='5.08', desc='', cluster=None):
    n = len(nets)
    if pitch == '5.08':
        fp = f'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-{n}-5.08_1x{n:02d}_P5.08mm_Horizontal'
        mpn = f'Phoenix MKDS 1,5/{n}-5,08'
    else:
        fp = f'TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-{n}-5.0-H_1x{n:02d}_P5.00mm_Horizontal'
        mpn = f'Phoenix PT 1,5/{n}-5,0-H'
    return part('J', f'Connector:Screw_Terminal_01x{n:02d}', f'TB{n}', fp,
                {i + 1: v for i, v in enumerate(nets)}, sheet, mpn, desc=desc, cluster=cluster)

# =====================================================================
# POWER  (24 VDC in -> 5 V / 3.3 V bucks)
# =====================================================================
S = 'POWER'
TB(['+24V_IN', 'GND', 'PE'], S, desc='24VDC 입력 / 0V / PE', cluster='PWR_IN')
part('F', 'Device:Fuse', '2A PTC', 'Fuse:Fuse_1812_4532Metric', {1: '+24V_IN', 2: '+24V_F'}, S,
     'Littelfuse 1812L200/33DR', cluster='PWR_IN')
part('D', 'Device:D_Schottky', 'SS54', 'Diode_SMD:D_SMC', {1: '+24V', 2: '+24V_F'}, S,
     'SS54 5A 40V Schottky (역접속 보호)', cluster='PWR_IN')
part('D', 'Device:D_TVS', 'SMBJ33A', 'Diode_SMD:D_SMB', {1: '+24V_F', 2: 'GND'}, S, 'Littelfuse SMBJ33A', cluster='PWR_IN')
part('C', 'Device:C_Polarized', '47uF/50V', 'Capacitor_SMD:CP_Elec_8x10', {1: '+24V', 2: 'GND'}, S,
     'Panasonic EEE-FK1H470P', cluster='PWR_IN')
C('+24V', 'GND', '4.7uF/50V', S, FP_C1210, cluster='PWR_IN')
# GND to PE: RC bond
C('GND', 'PE', '4.7nF/2kV', S, FP_C1812, 'CAP 4.7nF 2kV X7R 1812', cluster='PWR_IN')
R('GND', 'PE', '1M', S, FP_R1206, cluster='PWR_IN')

def buck(out, rfbb, L, cl):
    part('U', 'Regulator_Switching:LMR33630ADDA', 'LMR33630ADDA',
         'Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias',
         {1: 'GND', 2: '+24V', 3: f'EN_{cl}', 4: 'NC', 5: f'FB_{cl}', 6: f'VCC_{cl}', 7: f'BOOT_{cl}',
          8: f'SW_{cl}', 9: 'GND'}, S, 'TI LMR33630ADDAR', cluster=cl)
    C('+24V', 'GND', '4.7uF/50V', S, FP_C1210, cluster=cl)
    C('+24V', 'GND', '100nF/50V', S, FP_C0603, cluster=cl)
    R('+24V', f'EN_{cl}', '100k', S, cluster=cl, desc='UVLO 상단')
    R(f'EN_{cl}', 'GND', '7.5k', S, cluster=cl, desc='UVLO 약 17V')
    C(f'VCC_{cl}', 'GND', '1uF', S, cluster=cl)
    C(f'BOOT_{cl}', f'SW_{cl}', '100nF', S, cluster=cl)
    part('L', 'Device:L', L, 'Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm', {1: f'SW_{cl}', 2: out}, S,
         {'10uH': 'Bourns SRP7028A-100M', '6.8uH': 'Bourns SRP7028A-6R8M'}[L], cluster=cl)
    R(out, f'FB_{cl}', '100k', S, cluster=cl)
    R(f'FB_{cl}', 'GND', rfbb, S, cluster=cl)
    C(out, 'GND', '22uF/16V', S, FP_C1210, cluster=cl)
    C(out, 'GND', '22uF/16V', S, FP_C1210, cluster=cl)
    C(out, 'GND', '100nF', S, cluster=cl)

buck('+5V', '24.9k', '10uH', 'BUCK5')
buck('+3V3', '43.2k', '6.8uH', 'BUCK33')
R('+3V3', 'LED_PWR_A', '1k', S, cluster='BUCK33')
LED('LED_PWR_A', 'GND', S, 'GRN', cluster='BUCK33', desc='3.3V 전원 표시')
# --- +-15V isolated supply for hall current sensors (TRACO TEN 6-2423WIN) ---
cl = 'SPWR'
FB('+24V', '+24V_SNS', S, cluster=cl, ref='FB14')
C('+24V_SNS', 'GND', '10uF/50V', S, FP_C1210, 'CAP 10uF/50V X7R 1210', cluster=cl, ref='C104')
C('+24V_SNS', 'GND', '100nF/50V', S, cluster=cl, ref='C105')
part('U', 'PMS:TEN6_DUAL', 'TEN 6-2423WIN', 'Package_DIP:DIP-24_W15.24mm',
     {22: '+24V_SNS', 23: '+24V_SNS', 2: 'GND', 3: 'GND', 14: '+15V_S', 9: 'SENS_0V', 16: 'SENS_0V', 11: '-15V_S'}, S,
     'TRACO TEN 6-2423WIN (9-36Vin, ±15V ±200mA, 1.5kVDC, DIP24 31.8x20.3)', desc='전류센서 ±15V 절연전원', cluster=cl, ref='U21')
C('+15V_S', 'SENS_0V', '10uF/25V', S, FP_C1210, 'CAP 10uF/25V X7R 1210', cluster=cl, ref='C106')
C('+15V_S', 'SENS_0V', '100nF/50V', S, cluster=cl, ref='C107')
C('SENS_0V', '-15V_S', '10uF/25V', S, FP_C1210, 'CAP 10uF/25V X7R 1210', cluster=cl, ref='C108')
C('SENS_0V', '-15V_S', '100nF/50V', S, cluster=cl, ref='C109')
R('SENS_0V', 'PE', '0R', S, FP_R1206, cluster=cl, desc='SENS_0V-PE 본딩 (분리 옵션)', ref='R151')
R('+15V_S', 'LED15_A', '4.7k', S, cluster=cl, ref='R152')
LED('LED15_A', 'SENS_0V', S, 'GRN', cluster=cl, desc='±15V 센서전원 표시', ref='D11')
for n in ['+24V', '+5V', '+3V3', 'GND', 'PE', 'SENS_0V']:
    part('#FLG', 'power:PWR_FLAG', 'PWR_FLAG', '', {1: n}, S)
# Mounting holes (PE bonded)
for i in range(4):
    part('H', 'Mechanical:MountingHole_Pad', 'M3', 'MountingHole:MountingHole_3.2mm_M3_Pad_Via', {1: 'PE'}, S,
         'M3 mounting hole', cluster='MECH')

# =====================================================================
# MCU_IF  (LaunchPad BoosterPack sites, watchdog interlock, test)
# =====================================================================
S = 'MCU_IF'
BP = {  # BoosterPack pin -> net  (LAUNCHXL-F28P65X, C2000Ware board json)
    1: 'NC', 2: 'NC', 3: 'NC', 4: 'NC', 5: 'NC', 6: 'NC',
    7: 'AMC_SCLK',      # GPIO18 SPIA_CLK
    8: 'AMC_CS2',       # GPIO72
    9: 'I2C_SCL',       # GPIO105 I2CA_SCL
    10: 'I2C_SDA',      # GPIO104 I2CA_SDA
    11: 'AMC_DRDY',     # GPIO133 (XINT)
    12: 'NC',           # GPIO23_BP
    13: 'PCS1_EN_REQ',  # GPIO12 (LED4 on LaunchPad)
    14: 'AMC_DOUT',     # GPIO17 SPIA_POCI
    15: 'AMC_DIN',      # GPIO16 SPIA_PICO
    16: 'NC',           # XRSn
    17: 'NC',           # GPIO21_BP
    18: 'AMC_CS3',      # GPIO84
    19: 'AMC_CS1',      # GPIO57 SPIA_PTE
    20: 'GND', 21: 'LP_5V', 22: 'GND',
    23: 'NC', 24: 'V24_MON', 25: 'V5_MON', 26: 'TEMP_MON', 27: 'NC', 28: 'NC', 29: 'NC',
    30: 'DACA',         # ADCINA0/DAC_OUT
    31: 'CAN1_RXD',     # GPIO5 MCANA_RX  (S4=BP)
    32: 'CAN1_TXD',     # GPIO4 MCANA_TX
    33: 'WDOK_SENSE',   # GPIO15
    34: 'DI8',          # GPIO14
    35: 'TRIG_OUT',     # GPIO11
    36: 'WDI',          # GPIO10
    37: 'CAN2_RXD',     # GPIO7 MCANB_RX
    38: 'CAN2_TXD',     # GPIO6 MCANB_TX
    39: 'AMC_SYNC',     # GPIO9
    40: 'SPARE_G8',     # GPIO8
    41: 'NC', 42: 'NC', 43: 'NC', 44: 'NC', 45: 'NC', 46: 'NC',
    47: 'ETH_SCLK',     # GPIO93 SPID_CLK
    48: 'ETH_RST',      # GPIO82
    49: 'NC', 50: 'NC',
    51: 'ETH_INT',      # GPIO25
    52: 'NC',
    53: 'PCS2_EN_REQ',  # GPIO13 (LED5)
    54: 'ETH_MISO',     # GPIO92 SPID_POCI
    55: 'ETH_MOSI',     # GPIO91 SPID_PICO
    56: 'NC', 57: 'NC', 58: 'NC',
    59: 'ETH_CS',       # GPIO94 SPID_PTE
    60: 'GND', 61: 'NC', 62: 'GND',
    63: 'NC', 64: 'NC', 65: 'NC', 66: 'NC', 67: 'NC', 68: 'NC', 69: 'NC',
    70: 'DACB',         # ADCINB1/DAC_OUT
    71: 'CAN3_RXD',     # GPIO36 CANA_RX
    72: 'CAN3_TXD',     # GPIO37 CANA_TX
    73: 'DI5',          # GPIO41
    74: 'IO_INT',       # GPIO32
    75: 'DI6',          # GPIO75
    76: 'DI7',          # GPIO99
    77: 'DI2',          # GPIO1
    78: 'DI1',          # GPIO0
    79: 'DI4',          # GPIO3
    80: 'DI3',          # GPIO2
}
BP_GPIO = {7: 'GPIO18', 8: 'GPIO72', 9: 'GPIO105', 10: 'GPIO104', 11: 'GPIO133', 13: 'GPIO12', 14: 'GPIO17',
           15: 'GPIO16', 18: 'GPIO84', 19: 'GPIO57', 24: 'ADCINA4', 25: 'ADCINB4', 26: 'ADCINC4', 30: 'ADCINA0/DACA',
           31: 'GPIO5', 32: 'GPIO4', 33: 'GPIO15', 34: 'GPIO14', 35: 'GPIO11', 36: 'GPIO10', 37: 'GPIO7', 38: 'GPIO6',
           39: 'GPIO9', 40: 'GPIO8', 47: 'GPIO93', 48: 'GPIO82', 51: 'GPIO25', 53: 'GPIO13', 54: 'GPIO92',
           55: 'GPIO91', 59: 'GPIO94', 70: 'ADCINB1/DACB', 71: 'GPIO36', 72: 'GPIO37', 73: 'GPIO41', 74: 'GPIO32',
           75: 'GPIO75', 76: 'GPIO99', 77: 'GPIO1', 78: 'GPIO0', 79: 'GPIO3', 80: 'GPIO2'}
BP_FUNC = {7: 'SPIA_CLK', 14: 'SPIA_POCI', 15: 'SPIA_PICO', 19: 'SPIA_PTE(GPIO CS)', 9: 'I2CA_SCL', 10: 'I2CA_SDA',
           31: 'MCANA_RX', 32: 'MCANA_TX', 37: 'MCANB_RX', 38: 'MCANB_TX', 71: 'CANA_RX', 72: 'CANA_TX',
           47: 'SPID_CLK', 54: 'SPID_POCI', 55: 'SPID_PICO', 59: 'SPID_PTE(GPIO CS)', 30: 'DAC A', 70: 'DAC B',
           11: 'XINT (DRDY)', 24: 'ADC', 25: 'ADC', 26: 'ADC'}

def bp_block(base, inner_first, ref):
    """inner_first=False: block J1/J3 style (odd=outer col pins base+1..10, even=inner col base+21..30)
       inner_first=True : block J4/J2 style (odd=inner col base+40..31, even=outer col base+20..11)"""
    pins = {}
    for k in range(1, 11):
        if not inner_first:
            a, b = base + k, base + 20 + k
        else:
            a, b = base + 41 - k, base + 21 - k
        pins[2 * k - 1] = BP[a]
        pins[2 * k] = BP[b]
    return part('J', 'Connector_Generic:Conn_02x10_Odd_Even', 'LP_BP', 'Connector_PinHeader_2.54mm:PinHeader_2x10_P2.54mm_Vertical',
                pins, S, 'Samtec TSW-110-xx-G-D (하면 실장, 스택높이 확인)', ref=ref,
                desc=f'LaunchPad BoosterPack {"J4/J2" if inner_first else "J1/J3"} site{1 if base == 0 else 2}', cluster='LP')

bp_block(0, False, 'J101')   # site1 J1/J3
bp_block(0, True, 'J102')    # site1 J4/J2
bp_block(40, False, 'J103')  # site2 J5/J7
bp_block(40, True, 'J104')   # site2 J8/J6
# 5V feed to LaunchPad (optional, jumper)
part('D', 'Device:D_Schottky', 'BAT60A', 'Diode_SMD:D_SOD-323', {1: 'LP_5V_J', 2: '+5V'}, S, 'Infineon BAT60A', cluster='LPPWR')
part('JP', 'Connector_Generic:Conn_01x02', 'JMP', 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',
     {1: 'LP_5V_J', 2: 'LP_5V'}, S, '2.54mm 1x2 + shunt', desc='LaunchPad 5V 공급 (기본 OPEN, USB 개발 시)', cluster='LPPWR')
# I2C pull-ups
R('+3V3', 'I2C_SCL', '4.7k', S, cluster='LPPWR')
R('+3V3', 'I2C_SDA', '4.7k', S, cluster='LPPWR')
# Watchdog + interlock
part('U', 'Power_Supervisor:MAX6369', 'MAX6369KA', 'Package_TO_SOT_SMD:SOT-23-8',
     {1: 'WDI', 2: 'GND', 4: 'WD_SET0', 5: 'WD_SET1', 6: 'WD_SET2', 7: 'WDOK', 8: '+3V3'}, S,
     'Analog Devices MAX6369KA+T', cluster='WD')
C('+3V3', 'GND', '100nF', S, cluster='WD')
R('+3V3', 'WDOK', '10k', S, cluster='WD')
R('WDOK', 'WDOK_SENSE', '1k', S, cluster='WD')
for s in ['WD_SET0', 'WD_SET1', 'WD_SET2']:
    R(s, 'GND', '10k', S, cluster='WD', desc='SET 기본 L')
    R('+3V3', s, '0R', S, dnp=True, cluster='WD', desc='SET H 옵션')
for ch in (1, 2):
    part('U', '74xGxx:74LVC1G08', '74LVC1G08', 'Package_TO_SOT_SMD:SOT-23-5',
         {1: f'PCS{ch}_EN_REQ', 2: 'WDOK', 3: 'GND', 4: f'PCS{ch}_EN_DRV', 5: '+3V3'}, S,
         'TI SN74LVC1G08DBVR', cluster='WD')
    C('+3V3', 'GND', '100nF', S, cluster='WD')
    R(f'PCS{ch}_EN_REQ', 'GND', '100k', S, cluster='WD', desc='리셋 시 OFF')
# DAC buffers (timing / latency measurement)
for nm in ('DACA', 'DACB'):
    part('U', 'Amplifier_Operational:TLV9061xDBV', 'TLV9061', 'Package_TO_SOT_SMD:SOT-23-5',
         {1: f'{nm}_BUF', 2: 'GND', 3: nm, 4: f'{nm}_BUF', 5: '+3V3'}, S, 'TI TLV9061IDBVR', cluster='DAC')
    C('+3V3', 'GND', '100nF', S, cluster='DAC')
    R(f'{nm}_BUF', f'{nm}_OUT', '100R', S, cluster='DAC')
part('J', 'Connector_Generic:Conn_01x03', 'DAC', 'Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',
     {1: 'DACA_OUT', 2: 'DACB_OUT', 3: 'GND'}, S, '2.54mm 1x3', desc='DAC 출력 (오실로)', cluster='DAC')
part('J', 'Connector_Generic:Conn_01x06', 'TP', 'Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical',
     {1: 'TRIG_OUT', 2: 'AMC_DRDY', 3: 'AMC_DRDY2', 4: 'AMC_DRDY3', 5: 'SPARE_G8', 6: 'GND'}, S, '2.54mm 1x6',
     desc='타이밍 측정 테스트 헤더', cluster='DAC')
# Analog monitors
R('+24V', 'V24_MON', '100k', S, cluster='MON')
R('V24_MON', 'GND', '10k', S, cluster='MON')
C('V24_MON', 'GND', '100nF', S, cluster='MON')
R('+5V', 'V5_MON', '10k', S, cluster='MON')
R('V5_MON', 'GND', '10k', S, cluster='MON')
C('V5_MON', 'GND', '100nF', S, cluster='MON')
R('+3V3', 'TEMP_MON', '10k', S, cluster='MON')
part('TH', 'Device:Thermistor_NTC', '10k NTC', FP_R0603, {1: 'TEMP_MON', 2: 'GND'}, S,
     'Murata NCP18XH103F03RB', cluster='MON')
C('TEMP_MON', 'GND', '100nF', S, cluster='MON')

# =====================================================================
# METER (3 x AMC131M03, PCC V_LL diff + I_PCC + I_LOAD per phase)
# =====================================================================
S = 'METER'
# --- Grid voltage: pluggable 4P (R, S, T, Earth) 7.62 mm ---
part('J', 'Connector_Generic:Conn_01x04', 'VAC_RSTE', 'Connector_Phoenix_GMSTB:PhoenixContact_GMSTBA_2,5_4-G-7,62_1x04_P7.62mm_Horizontal',
     {1: 'R', 2: 'S', 3: 'T', 4: 'PE'}, S,
     'Phoenix GMSTBA 2,5/4-G-7,62 + plug GMSTB 2,5/4-ST-7,62 (1767025), 630V III/2',
     desc='계통 전압 입력 380V 3상 R S T Earth (분리형)', cluster='MAINS')
for ln in ['R', 'S', 'T']:
    part('F', 'Device:Fuse', '0.5A/500VAC', 'Fuse:Fuseholder_Clip-5x20mm_Littelfuse_100_Inline_P20.50x4.60mm_D1.30mm_Horizontal',
         {1: ln, 2: f'{ln}_F'}, S, '5x20mm 0.5A ≥500VAC 세라믹 퓨즈 + 클립 (MPN 확정 필요)', cluster='MAINS')
# --- Hall current sensors (LEM HTR 300-SB): pluggable 12P 5.08 mm, order +15 I 0V -15 per phase ---
PH = {1: 'R', 2: 'S', 3: 'T'}
def sensor_tb(g, desc):
    nets = []
    for k in (1, 2, 3):
        nets += ['+15V_S', f'I{g}_{PH[k]}', 'SENS_0V', '-15V_S']
    part('J', 'Connector_Generic:Conn_01x12', {'P': 'CT_PCC', 'L': 'CT_LOAD'}[g], 'Connector_Phoenix_MSTB:PhoenixContact_MSTBA_2,5_12-G-5,08_1x12_P5.08mm_Horizontal',
         {i + 1: v for i, v in enumerate(nets)}, S,
         'Phoenix MSTBA 2,5/12-G-5,08 + plug MSTB 2,5/12-ST-5,08 + 코딩 CR-MSTB',
         desc=desc, cluster='CTIN')
    b = 110 if g == 'P' else 112
    C('+15V_S', 'SENS_0V', '100nF/50V', S, cluster='CTIN', ref=f'C{b}')
    C('SENS_0V', '-15V_S', '100nF/50V', S, cluster='CTIN', ref=f'C{b + 1}')
sensor_tb('P', 'PCC 전류센서 HTR 300-SB x3 (+15 Ir 0V -15 / Is / It)')
sensor_tb('L', '부하측 전류센서 HTR 300-SB x3 (+15 Ir 0V -15 / Is / It)')
part('X', 'Oscillator:ASE-xxxMHz', '8.192MHz', 'Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm',
     {1: '+3V3', 2: 'GND', 3: 'AMC_CLK_SRC', 4: '+3V3'}, S, 'Abracon ASE-8.192MHZ-LC-T', cluster='OSC')
C('+3V3', 'GND', '100nF', S, cluster='OSC')
VX = {1: 'R_F', 2: 'S_F', 3: 'T_F'}
VY = {1: 'S_F', 2: 'T_F', 3: 'R_F'}
for k in (1, 2, 3):
    cl = f'AMC{k}'
    drdy = 'AMC_DRDY' if k == 1 else f'AMC_DRDY{k}'
    part('U', 'PMS:AMC131M03', 'AMC131M03', 'Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm',
         {1: f'AMC{k}_DCDCOUT', 2: f'AMC{k}_DCDCHGND', 3: f'AMC{k}_HLDOIN', 4: f'AMC{k}_HLDO', 5: f'HGND{k}',
          6: f'AMC{k}_AIN2P', 7: f'HGND{k}', 8: f'AMC{k}_AIN1P', 9: f'AMC{k}_AIN0P', 10: f'AMC{k}_AIN0N',
          11: 'AMC_SYNC', 12: 'AMC_DOUT', 13: '+3V3', 14: f'AMC{k}_DCDCCAP', 15: 'GND', 16: drdy,
          17: f'AMC_CLK{k}', 18: 'AMC_SCLK', 19: f'AMC_CS{k}', 20: 'AMC_DIN'}, S,
         'TI AMC131M03DFMR', cluster=cl)
    # low side
    C('+3V3', 'GND', '1nF', S, FP_C0402, cluster=cl)
    C('+3V3', 'GND', '1uF', S, cluster=cl)
    C(f'AMC{k}_DCDCCAP', 'GND', '100nF', S, FP_C0402, cluster=cl)
    R('AMC_CLK_SRC', f'AMC_CLK{k}', '33R', S, cluster=cl)
    # high side supply
    C(f'AMC{k}_DCDCOUT', f'AMC{k}_DCDCHGND', '1uF', S, cluster=cl)
    C(f'AMC{k}_DCDCOUT', f'AMC{k}_DCDCHGND', '1nF', S, FP_C0402, cluster=cl)
    FB(f'AMC{k}_DCDCOUT', f'AMC{k}_HLDOIN', S, cluster=cl)
    FB(f'AMC{k}_DCDCHGND', f'HGND{k}', S, cluster=cl)
    C(f'AMC{k}_HLDO', f'HGND{k}', '1nF', S, FP_C0402, cluster=cl)
    C(f'AMC{k}_HLDO', f'HGND{k}', '100nF', S, cluster=cl)
    R(f'HGND{k}', 'PE', '0R', S, FP_R1206, cluster=cl, desc='HGND-PE 본딩 (분리 옵션)')
    # CH0: differential L-L voltage divider 6x200k per leg, 2.4k bottom
    vcl = f'VDIV{k}'
    prev = VX[k]
    for i in range(6):
        nxt = f'AMC{k}_VP' if i == 5 else f'AMC{k}_VPd{i + 1}'
        R(prev, nxt, '200k', S, FP_R1206, 'RES 200k 1206 0.1% 25ppm (Vishay TNPW1206200KBEEA)', cluster=vcl)
        prev = nxt
    prev = VY[k]  # L-L only (no neutral terminal)
    for i in range(6):
        nxt = f'AMC{k}_VN' if i == 5 else f'AMC{k}_VNd{i + 1}'
        R(prev, nxt, '200k', S, FP_R1206, 'RES 200k 1206 0.1% 25ppm (Vishay TNPW1206200KBEEA)', cluster=vcl)
        prev = nxt
    R(f'AMC{k}_VP', f'HGND{k}', '2.4k', S, mpn='RES 2.4k 0603 0.1% 25ppm', cluster=cl)
    R(f'AMC{k}_VN', f'HGND{k}', '2.4k', S, mpn='RES 2.4k 0603 0.1% 25ppm', cluster=cl)
    R(f'AMC{k}_VP', f'AMC{k}_AIN0P', '49.9R', S, cluster=cl)
    R(f'AMC{k}_VN', f'AMC{k}_AIN0N', '49.9R', S, cluster=cl)
    C(f'AMC{k}_AIN0P', f'AMC{k}_AIN0N', '4.7nF', S, mpn='CAP 4.7nF C0G 0603', cluster=cl)
    # CH1: PCC hall sensor, CH2: LOAD hall sensor (ref = HGND via AIN12N)
    # divider 30.1k / 10.5k (||RIN 250k -> 0.251), 4V@300A -> 1.00V ; RC 49.9R + 3.3nF -> fc ~6.3kHz
    for g, pin in (('P', 'AIN1P'), ('L', 'AIN2P')):
        dv = f'AMC{k}_I{g}DIV'
        R(f'I{g}_{PH[k]}', dv, '30.1k', S, mpn='RES 30.1k 0603 0.1% 25ppm', cluster=cl, desc='센서 분압 상단')
        R(dv, f'HGND{k}', '10.5k', S, mpn='RES 10.5k 0603 0.1% 25ppm', cluster=cl, desc='센서 분압 하단')
        R(dv, f'AMC{k}_{pin}', '49.9R', S, cluster=cl)
        C(f'AMC{k}_{pin}', f'HGND{k}', '3.3nF', S, mpn='CAP 3.3nF C0G 0603', cluster=cl)

_cnt['R'] += 6  # Rev0a: V_LN option (2 x 0R per phase) removed; keep later R refs identical to Rev0

# =====================================================================
# COMM (3 x isolated CAN-FD, W5500 Ethernet)
# =====================================================================
S = 'COMM'
CANDESC = {1: 'PCS#1 (충전) CAN-FD', 2: 'PCS#2 (방전) CAN-FD', 3: 'BMS CAN'}
for k in (1, 2, 3):
    cl = f'CAN{k}'
    part('U', 'Interface_CAN_LIN:ISOW1044', 'ISOW1044', 'Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm',
         {1: '+3V3', 2: 'GND', 3: f'CAN{k}_TXD', 4: 'GND', 5: f'CAN{k}_RXD', 6: 'GND', 8: f'CAN{k}_EN',
          9: '+5V', 10: 'GND', 11: f'CAN{k}_GND2', 12: f'CAN{k}_VISO', 13: f'CAN{k}_VISO', 14: 'NC',
          15: f'CAN{k}_GISO', 18: f'CAN{k}_L', 19: f'CAN{k}_H', 20: f'CAN{k}_VISOIN'}, S,
         'TI ISOW1044DFMR', cluster=cl)
    C('+5V', 'GND', '10nF', S, FP_C0402, cluster=cl)
    C('+5V', 'GND', '10uF', S, FP_C0805, cluster=cl)
    C('+3V3', 'GND', '100nF', S, cluster=cl)
    R('+3V3', f'CAN{k}_EN', '10k', S, cluster=cl)
    C(f'CAN{k}_VISO', f'CAN{k}_GND2', '10nF', S, FP_C0402, cluster=cl)
    C(f'CAN{k}_VISO', f'CAN{k}_GND2', '10uF', S, FP_C0805, cluster=cl)
    FB(f'CAN{k}_VISO', f'CAN{k}_VISOIN', S, 'BLM15EX331SN1', FP_FB0402, cluster=cl)
    FB(f'CAN{k}_GND2', f'CAN{k}_GISO', S, 'BLM15EX331SN1', FP_FB0402, cluster=cl)
    C(f'CAN{k}_VISOIN', f'CAN{k}_GISO', '100nF', S, cluster=cl)
    part('D', 'Power_Protection:NUP2105L', 'NUP2105L', 'Package_TO_SOT_SMD:SOT-23',
         {1: f'CAN{k}_H', 2: f'CAN{k}_L', 3: f'CAN{k}_GISO'}, S, 'onsemi NUP2105LT1G', cluster=cl)
    R(f'CAN{k}_H', f'CAN{k}_TJ', '120R', S, FP_R1206, cluster=cl, desc='종단 저항')
    part('JP', 'Connector_Generic:Conn_01x02', 'TERM', 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',
         {1: f'CAN{k}_TJ', 2: f'CAN{k}_L'}, S, '2.54mm 1x2 + shunt', desc='CAN 종단 ON/OFF', cluster=cl)
    TB([f'CAN{k}_H', f'CAN{k}_L', f'CAN{k}_GISO'], S, desc=CANDESC[k], cluster=cl)
# W5500
cl = 'ETH'
part('U', 'Interface_Ethernet:W5500', 'W5500', 'Package_QFP:LQFP-48_7x7mm_P0.5mm',
     {1: 'ETH_TXN', 2: 'ETH_TXP', 3: 'GND', 4: '+3V3A', 5: 'ETH_RXN', 6: 'ETH_RXP',
      10: 'ETH_EXRES', 18: 'NC', 20: 'ETH_TOCAP', 22: 'ETH_1V2O', 23: 'GND', 24: 'NC', 25: 'ETH_LINKLED',
      26: 'NC', 27: 'ETH_ACTLED', 28: '+3V3', 29: 'GND', 30: 'ETH_XI', 31: 'ETH_XO', 32: 'ETH_CS',
      33: 'ETH_SCLK', 34: 'ETH_MISO', 35: 'ETH_MOSI', 36: 'ETH_INT', 37: 'ETH_RST', 38: 'GND', 39: 'GND',
      40: 'GND', 41: 'GND', 42: 'GND', 43: '+3V3', 44: '+3V3', 45: '+3V3'}, S, 'WIZnet W5500', cluster=cl)
FB('+3V3', '+3V3A', S, cluster=cl)
for i in range(4):
    C('+3V3A', 'GND', '100nF', S, cluster=cl)
C('+3V3A', 'GND', '10uF', S, FP_C0805, cluster=cl)
C('+3V3', 'GND', '100nF', S, cluster=cl)
R('ETH_EXRES', 'GND', '12.4k', S, cluster=cl)
C('ETH_TOCAP', 'GND', '4.7uF', S, cluster=cl)
C('ETH_1V2O', 'GND', '10nF', S, cluster=cl)
part('Y', 'Device:Crystal_GND24', '25MHz', 'Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm',
     {1: 'ETH_XI', 2: 'GND', 3: 'ETH_XO', 4: 'GND'}, S, 'Abracon ABM8-25.000MHZ-B2-T', cluster=cl)
C('ETH_XI', 'GND', '18pF', S, mpn='CAP 18pF C0G 0603', cluster=cl)
C('ETH_XO', 'GND', '18pF', S, mpn='CAP 18pF C0G 0603', cluster=cl)
R('+3V3', 'ETH_RST', '10k', S, cluster=cl)
R('+3V3', 'ETH_INT', '10k', S, cluster=cl)
R('ETH_TXP', '+3V3A', '49.9R', S, cluster=cl)
R('ETH_TXN', '+3V3A', '49.9R', S, cluster=cl)
R('ETH_RXP', 'GND', '49.9R', S, cluster=cl)
R('ETH_RXN', 'GND', '49.9R', S, cluster=cl)
C('ETH_RXP', 'ETH_RDP', '6.8nF', S, cluster=cl)
C('ETH_RXN', 'ETH_RDN', '6.8nF', S, cluster=cl)
R('+3V3A', 'ETH_TCT', '10R', S, cluster=cl)
C('ETH_TCT', 'GND', '100nF', S, cluster=cl)
C('ETH_RCT', 'GND', '100nF', S, cluster=cl)
R('+3V3', 'ETH_LED_Y', '330R', S, cluster=cl)
R('+3V3', 'ETH_LED_G', '330R', S, cluster=cl)
part('J', 'Connector:RJ45_Hanrun_HR911105A_Horizontal', 'HR911105A', 'Connector_RJ:RJ45_Hanrun_HR911105A_Horizontal',
     {1: 'ETH_TXP', 2: 'ETH_TXN', 3: 'ETH_RDP', 4: 'ETH_TCT', 5: 'ETH_RCT', 6: 'ETH_RDN',
      8: 'ETH_SHIELD', 9: 'ETH_LED_Y', 10: 'ETH_ACTLED', 11: 'ETH_LED_G', 12: 'ETH_LINKLED', 'SH': 'ETH_SHIELD'}, S,
     'HanRun HR911105A', desc='Modbus TCP / EMS', cluster=cl)
C('ETH_SHIELD', 'GND', '4.7nF/2kV', S, FP_C1812, 'CAP 4.7nF 2kV X7R 1812', cluster=cl)
R('ETH_SHIELD', 'GND', '1M', S, FP_R1206, cluster=cl)

# =====================================================================
# IO (8 x isolated DI, 8 x relay DO incl. 2 interlock)
# =====================================================================
S = 'IO'
for g in range(4):
    cl = f'DI{g // 2 + 1}'
    a, b = 2 * g + 1, 2 * g + 2
    part('U', 'Isolator:ISO1212', 'ISO1212', 'Package_SO:SSOP-16_3.9x4.9mm_P0.635mm',
         {1: 'GND', 2: '+3V3', 3: '+3V3', 4: f'DI{a}', 5: f'DI{b}', 9: 'DI_COM', 10: f'DIN{b}_IN',
          11: f'DIN{b}_S', 12: 'NC', 13: 'NC', 14: 'DI_COM', 15: f'DIN{a}_IN', 16: f'DIN{a}_S'}, S,
         'TI ISO1212DBQR', cluster=cl)
    C('+3V3', 'GND', '100nF', S, cluster=cl)
    for ch in (a, b):
        R(f'DIN{ch}', f'DIN{ch}_S', '1k', S, 'Resistor_SMD:R_MELF_MMB-0207', 'RES 1k MELF 0207 0.25W', cluster=cl,
          desc='RTHR (Type3)')
        R(f'DIN{ch}_S', f'DIN{ch}_IN', '562R', S, cluster=cl, desc='RSENSE')
        C(f'DIN{ch}_S', 'DI_COM', '10nF/100V', S, mpn='CAP 10nF 100V X7R 0603', cluster=cl)
TB(['DIN1', 'DIN2', 'DIN3', 'DIN4', 'DI_COM'], S, desc='DI1~4 (24V sinking) DI1=E-STOP 상태', cluster='DI1')
TB(['DIN5', 'DIN6', 'DIN7', 'DIN8', 'DI_COM'], S, desc='DI5~8 (24V sinking)', cluster='DI2')
cl = 'EXP'
part('U', 'Interface_Expansion:TCA9535PWR', 'TCA9535', 'Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm',
     {1: 'IO_INT', 2: 'GND', 3: 'GND', 4: 'RLY_DRV1', 5: 'RLY_DRV2', 6: 'RLY_DRV3', 7: 'RLY_DRV4', 8: 'RLY_DRV5',
      9: 'RLY_DRV6', 10: 'LED_RUN_K', 11: 'LED_FLT_K', 12: 'GND', 13: 'NC', 14: 'NC', 15: 'NC', 16: 'NC',
      17: 'NC', 18: 'NC', 19: 'NC', 20: 'NC', 21: 'GND', 22: 'I2C_SCL', 23: 'I2C_SDA', 24: '+3V3'}, S,
     'TI TCA9535PWR (I2C 0x20)', cluster=cl)
C('+3V3', 'GND', '100nF', S, cluster=cl)
R('+3V3', 'IO_INT', '10k', S, cluster=cl)
for i in range(1, 7):
    R(f'RLY_DRV{i}', 'GND', '100k', S, cluster=cl, desc='기동 시 OFF')
R('+3V3', 'LED_RUN_A', '1k', S, cluster=cl)
LED('LED_RUN_A', 'LED_RUN_K', S, 'GRN', cluster=cl, desc='RUN')
R('+3V3', 'LED_FLT_A', '1k', S, cluster=cl)
LED('LED_FLT_A', 'LED_FLT_K', S, 'RED', cluster=cl, desc='FAULT')
R('+3V3', 'LED_WD_A', '1k', S, cluster=cl)
part('Q', 'Device:Q_NMOS_GSD', '2N7002', 'Package_TO_SOT_SMD:SOT-23', {1: 'WDOK', 2: 'GND', 3: 'LED_WD_K'}, S,
     'Nexperia 2N7002', cluster=cl)
LED('LED_WD_A', 'LED_WD_K', S, 'YEL', cluster=cl, desc='WD OK')
cl = 'RLY'
part('U', 'Transistor_Array:ULN2803A', 'ULN2803A', 'Package_SO:SOIC-18W_7.5x11.6mm_P1.27mm',
     {1: 'RLY_DRV1', 2: 'RLY_DRV2', 3: 'RLY_DRV3', 4: 'RLY_DRV4', 5: 'RLY_DRV5', 6: 'RLY_DRV6',
      7: 'PCS1_EN_DRV', 8: 'PCS2_EN_DRV', 9: 'GND', 10: '+24V',
      18: 'K1_C', 17: 'K2_C', 16: 'K3_C', 15: 'K4_C', 14: 'K5_C', 13: 'K6_C', 12: 'K7_C', 11: 'K8_C'}, S,
     'TI ULN2803ADWR', cluster=cl)
C('+24V', 'GND', '100nF/50V', S, cluster=cl)
RLYDESC = {7: 'PCS#1 Enable 인터록', 8: 'PCS#2 Enable 인터록'}
for i in range(1, 9):
    part('K', 'Relay:G5Q-1A', 'G5Q-1A 24VDC', 'Relay_THT:Relay_SPST_Omron-G5Q-1A',
         {1: '+24V', 5: f'K{i}_C', 2: f'DO{i}_A', 3: f'DO{i}_B'}, S, 'Omron G5Q-1A DC24',
         desc=RLYDESC.get(i, f'DO{i} 범용'), cluster=f'K{i}')
TB(['DO1_A', 'DO1_B', 'DO2_A', 'DO2_B', 'DO3_A', 'DO3_B', 'DO4_A', 'DO4_B'], S, desc='DO1~4 릴레이 접점', cluster='K2')
TB(['DO5_A', 'DO5_B', 'DO6_A', 'DO6_B', 'DO7_A', 'DO7_B', 'DO8_A', 'DO8_B'], S, desc='DO5~6 범용 / DO7,8 PCS Enable', cluster='K6')


for n in ['+3V3A','DI_COM','ETH_SHIELD'] + [f'CAN{k}_{s}' for k in (1,2,3) for s in ('GISO','VISOIN')] + [f'AMC{k}_{s}' for k in (1,2,3) for s in ('DCDCHGND','HLDOIN')] + [f'HGND{k}' for k in (1,2,3)]:
    part('#FLG', 'power:PWR_FLAG', 'PWR_FLAG', '', {1: n}, 'COMM' if n.startswith(('CAN','+3V3A','ETH')) else ('IO' if n=='DI_COM' else 'METER'))

# ---------------------------------------------------------------------
POWER_NETS = {'GND': 'power:GND', '+3V3': 'power:+3V3', '+5V': 'power:+5V', '+24V': 'power:+24V'}

def nets():
    d = {}
    for p in PARTS:
        if p['lib'] == 'power:PWR_FLAG':
            continue
        for pin, n in p['pins'].items():
            if n == 'NC':
                continue
            d.setdefault(n, []).append((p['ref'], pin))
    return d

if __name__ == '__main__':
    N = nets()
    print('parts', len([p for p in PARTS if not p['ref'].startswith('#')]), 'nets', len(N))
    singles = [n for n, v in N.items() if len(v) < 2]
    print('single-pin nets:', singles)
