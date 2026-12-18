EN = {
'24VDC 입력 / 0V / PE':'24VDC IN / 0V / PE','3.3V 전원 표시':'3.3V power LED','CAN 종단 ON/OFF':'CAN termination ON/OFF',
'DAC 출력 (오실로)':'DAC out (scope)','DI1~4 (24V sinking) DI1=E-STOP 상태':'DI1-4 24V sinking, DI1=E-STOP status',
'DI5~8 (24V sinking)':'DI5-8 24V sinking','DO1~4 릴레이 접점':'DO1-4 relay contacts','DO5~6 범용 / DO7,8 PCS Enable':'DO5-6 general / DO7-8 PCS enable',
'HGND-PE 본딩 (분리 옵션)':'HGND-PE bond (removable)','LaunchPad 5V 공급 (기본 OPEN, USB 개발 시)':'5V to LaunchPad (default OPEN)',
'PCC CT (333mV 출력형)':'PCC CT 333mV out','PCS#1 (충전) CAN-FD':'PCS#1 (charge) CAN-FD','PCS#1 Enable 인터록':'PCS#1 enable interlock',
'PCS#2 (방전) CAN-FD':'PCS#2 (discharge) CAN-FD','PCS#2 Enable 인터록':'PCS#2 enable interlock','SET H 옵션':'SET=H option','SET 기본 L':'SET default L',
'UVLO 상단':'UVLO top','UVLO 약 17V':'UVLO ~17V','V_LL 선택 (기본)':'V_LL select (default)','V_LN 선택 옵션':'V_LN option',
'계통 전압 입력 380V 3상 (PCC)':'Grid voltage 380V 3ph (PCC)','기동 시 OFF':'OFF at reset','리셋 시 OFF':'OFF at reset',
'부하측 CT (333mV 출력형)':'Load CT 333mV out','전류출력 CT용 burden (기본 미실장)':'Burden for current-out CT (DNP)','종단 저항':'Termination',
'타이밍 측정 테스트 헤더':'Timing test header',
'계통 전압 입력 380V 3상 R S T Earth (분리형)':'Grid 380V 3ph R S T Earth (pluggable)',
'PCC 전류센서 HTR 300-SB x3 (+15 Ir 0V -15 / Is / It)':'PCC hall sensors HTR 300-SB x3 (+15 Ir 0V -15 | Is | It)',
'부하측 전류센서 HTR 300-SB x3 (+15 Ir 0V -15 / Is / It)':'Load hall sensors HTR 300-SB x3 (+15 Ir 0V -15 | Is | It)',
'센서 분압 상단':'sensor div top','센서 분압 하단':'sensor div bottom','전류센서 ±15V 절연전원':'+-15V isolated sensor supply',
'SENS_0V-PE 본딩 (분리 옵션)':'SENS_0V-PE bond (removable)','±15V 센서전원 표시':'+-15V sensor power LED',
}
def en(s):
    if s in EN: return EN[s]
    import re
    m=re.match(r'DO(\d) 범용',s)
    if m: return f'DO{m.group(1)} general'
    return s
