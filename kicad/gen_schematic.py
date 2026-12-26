#!/usr/bin/env python3
"""Generate the spdif-delay-pico one-box schematic (KiCad 7+ .kicad_sch), wired version.

Convention: signals are drawn as wires (each with a net-name label), power and
ground use global labels. Layout is a parts table plus an explicit route list,
so the drawing is reproducible: edit, re-run, re-open in KiCad.

Usage: python3 gen_schematic.py OUTPUT.kicad_sch
Fails loudly on inconsistent tables. Verify connectivity afterwards with
check_netlist.py against a kicad-cli netlist export.
"""
import sys
import uuid

G = 2.54
OX, OY = 8, 10            # sheet offset, grid units
PROJECT = "spdif-delay-pico"
ROOT_UUID = str(uuid.uuid5(uuid.NAMESPACE_DNS, PROJECT))
POWER = {"+12V", "+5V", "+3V3", "VSYS", "GND"}
# Pins that join their net through a local label instead of a drawn wire (bring-up taps).
TAP_REFS = {"J5", "J6", "J7"}
TAP_PINS = {"U1.1", "U1.2"}


def uid(*parts):
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, PROJECT + "/v02/" + "/".join(map(str, parts))))


# --------------------------------------------------------------------------
# Parts. kind "box": pins = [(num, name, net, side 'L'|'R', y)], x = centre.
#        kind "h2":  slim horizontal 2-pin at (x, y): pins (num, name, net) left, right.
#        kind "v2":  vertical 2-pin centred at (x, y): pin 1 top, pin 2 bottom.
# Coordinates are grid units before the sheet offset. net None = no-connect.
# --------------------------------------------------------------------------
PY = 30  # Pico row origin: physical pin n (left side) sits at y = PY + n
PICO_NAMES = {
    1: "GP0", 2: "GP1", 3: "GND", 4: "GP2", 5: "GP3", 6: "GP4", 7: "GP5", 8: "GND",
    9: "GP6", 10: "GP7", 11: "GP8", 12: "GP9", 13: "GND", 14: "GP10", 15: "GP11",
    16: "GP12", 17: "GP13", 18: "GND", 19: "GP14", 20: "GP15", 21: "GP16", 22: "GP17",
    23: "GND", 24: "GP18", 25: "GP19", 26: "GP20", 27: "GP21", 28: "GND", 29: "GP22",
    30: "RUN", 31: "GP26", 32: "GP27", 33: "AGND", 34: "GP28", 35: "ADC_VREF",
    36: "3V3_OUT", 37: "3V3_EN", 38: "GND", 39: "VSYS", 40: "VBUS",
}
PICO_NETS = {
    6: "I2C_SDA", 7: "I2C_SCL", 9: "ENC_A", 10: "ENC_B", 11: "ENC_SW", 12: "BTN_BAK",
    14: "BTN_CNF", 19: "SB_MUTE", 20: "SPDIF_IN",
    1: "UART_TX", 2: "UART_RX", 30: "RUN", 31: "IR_OUT",
    21: "I2S_DOUT", 22: "I2S_BCK", 24: "I2S_LRCK",
    25: "MIC_SCK", 26: "MIC_WS", 27: "MIC_SD", 32: "LED",
    36: "+3V3", 39: "VSYS",
}
for n, nm in PICO_NAMES.items():
    if nm in ("GND", "AGND"):
        PICO_NETS[n] = "GND"
pico_pins = [(str(n), PICO_NAMES[n], PICO_NETS.get(n), "L", PY + n) for n in range(1, 21)]
pico_pins += [(str(n), PICO_NAMES[n], PICO_NETS.get(n), "R", PY + 41 - n) for n in range(21, 41)]

PARTS = {
    # power row
    "J1": dict(kind="box", value="DC in 12 V (barrel)", x=22, w=8,
               pins=[("1", "+12V", "12V_IN", "R", 12), ("2", "GND", "GND", "R", 13)]),
    # Input protection: resettable fuse, then a series Schottky against a reversed supply.
    # The Pololu module has no reverse-voltage protection (its product page, checked 2026-12-12).
    "F1": dict(kind="h2", value="Polyfuse 0.5 A hold", x=35, y=12, pins=[("1", "~", "12V_IN"), ("2", "~", "12V_F")]),
    "D3": dict(kind="h2", value="1N5817", x=47, y=12, pins=[("2", "A", "12V_F"), ("1", "K", "+12V")]),
    # Pololu #5267 (APM81815, 5 V), a legacy part. Pin numbers follow the module's
    # silkscreen order EN, VIN, GND, VOUT. Check any footprint's pad order against the physical module.
    "U5": dict(kind="box", value="Pololu #5267 5 V buck (APM81815)", x=66, w=10,
               pins=[("1", "EN", None, "L", 11), ("2", "VIN", "+12V", "L", 12), ("3", "GND", "GND", "L", 13),
                     ("4", "VOUT", "+5V", "R", 12)]),
    # KiCad diode and LED footprints number the cathode 1 and the anode 2; D1 and D2 follow that.
    "D1": dict(kind="h2", value="1N5817", x=84, y=12, pins=[("2", "A", "+5V"), ("1", "K", "VSYS")]),
    "C4": dict(kind="h2", value="10 uF", x=84, y=17, pins=[("1", "~", "VSYS"), ("2", "~", "GND")]),
    # controller
    "U1": dict(kind="box", value="Raspberry Pi Pico 2 W", x=70, w=14, pins=pico_pins),
    # UI module, pins placed on the same rows as the Pico pins they go to
    "J4": dict(kind="box", value="OLED_Encoder module (SH1106)", x=40, w=12,
               pins=[("2", "SDA", "I2C_SDA", "R", PY + 6), ("3", "SCL", "I2C_SCL", "R", PY + 7),
                     ("5", "TRA", "ENC_A", "R", PY + 9), ("6", "TRB", "ENC_B", "R", PY + 10),
                     ("4", "PSH", "ENC_SW", "R", PY + 11), ("7", "BAK", "BTN_BAK", "R", PY + 12),
                     ("1", "CON", "BTN_CNF", "R", PY + 14),
                     ("8", "GND", "GND", "R", PY + 16), ("9", "VCC", "+3V3", "R", PY + 17)]),
    "R3": dict(kind="v2", value="4.7k", x=52, y=PY + 2, text="L", pins=[("1", "~", "+3V3"), ("2", "~", "I2C_SDA")]),
    "R4": dict(kind="v2", value="4.7k", x=55, y=PY + 2, text="R", pins=[("1", "~", "+3V3"), ("2", "~", "I2C_SCL")]),
    # optical in -> tee -> buffer -> optical out
    # Cliff datasheet v1.0 (2016-07-28): 1 Vout, 2 GND, 3 Vcc.
    "U2": dict(kind="box", value="TOSLINK RX (Cliff FCR684205R)", x=22, w=10,
               pins=[("1", "VOUT", "SPDIF_IN", "R", 50), ("3", "VCC", "+3V3", "R", 51), ("2", "GND", "GND", "R", 52)]),
    # Receiver datasheet asks for about 30 pF from Vout to GND; 33 pF is the nearest stock value.
    "C5": dict(kind="v2", value="33 pF", x=30, y=47, text="R", pins=[("1", "~", "GND"), ("2", "~", "SPDIF_IN")]),
    "C1": dict(kind="h2", value="0.1 uF, within 7 mm of U2", x=22, y=57, pins=[("1", "~", "+3V3"), ("2", "~", "GND")]),
    "U3": dict(kind="box", value="SN74AHC125N (DIP-14, socketed)", x=47, w=12,
               pins=[("2", "1A", "SPDIF_IN", "L", 56), ("1", "~1OE", "SB_MUTE", "L", 57),
                     ("5", "2A", "GND", "L", 59), ("4", "~2OE", "+3V3", "L", 60),
                     ("3", "1Y", "SPDIF_OUT", "R", 56), ("14", "VCC", "+3V3", "R", 57), ("7", "GND", "GND", "R", 58),
                     ("6", "2Y", None, "R", 59),
                     ("9", "3A", "GND", "R", 61), ("10", "~3OE", "+3V3", "R", 62),
                     ("12", "4A", "GND", "R", 63), ("13", "~4OE", "+3V3", "R", 64),
                     ("8", "3Y", None, "R", 65), ("11", "4Y", None, "R", 66)]),
    "R1": dict(kind="h2", value="10k", x=31, y=62, pins=[("1", "~", "GND"), ("2", "~", "SB_MUTE")]),
    "C3": dict(kind="h2", value="0.1 uF", x=47, y=71, pins=[("1", "~", "+3V3"), ("2", "~", "GND")]),
    "R2": dict(kind="h2", value="10k", x=70, y=62, pins=[("1", "~", "SPDIF_OUT"), ("2", "~", "GND")]),
    # Cliff datasheet v2.1 (2023-07-11): 1 GND, 2 Vcc, 3 Vin.
    "U4": dict(kind="box", value="TOSLINK TX (Cliff FCR684205T)", x=72, w=10,
               pins=[("3", "VIN", "SPDIF_OUT", "L", 56), ("2", "VCC", "+3V3", "R", 56), ("1", "GND", "GND", "R", 57)]),
    "C2": dict(kind="h2", value="0.1 uF", x=72, y=67, pins=[("1", "~", "+3V3"), ("2", "~", "GND")]),
    # reset: RUN to GND
    "SW1": dict(kind="h2", value="Reset", x=88, y=PY + 11, text="B", pins=[("1", "~", "RUN"), ("2", "~", "GND")]),
    # status LED
    "R5": dict(kind="h2", value="330", x=86, y=PY + 9, pins=[("1", "~", "LED"), ("2", "~", "LED_K")]),
    "D2": dict(kind="h2", value="LED", x=96, y=PY + 9, pins=[("2", "A", "LED_K"), ("1", "K", "GND")]),
    "U8": dict(kind="box", value="TSOP38238 IR receiver (optional)", x=112, w=10,
               pins=[("1", "OUT", "IR_OUT", "L", PY + 10), ("3", "VS", "+3V3", "R", PY + 10), ("2", "GND", "GND", "R", PY + 11)]),
    # bring-up headers: one for a logic analyser, one for a meter, one for serial debug
    "J6": dict(kind="box", value="Logic header 1x8", x=118, w=8,
               pins=[("1", "1", "SPDIF_IN", "L", 68), ("2", "2", "SPDIF_OUT", "L", 69), ("3", "3", "I2S_BCK", "L", 70),
                     ("4", "4", "I2S_LRCK", "L", 71), ("5", "5", "I2S_DOUT", "L", 72), ("6", "6", "MIC_SD", "L", 73),
                     ("7", "7", "SB_MUTE", "L", 74), ("8", "8", "GND", "L", 75)]),
    "J7": dict(kind="box", value="Power test 1x5", x=138, w=8,
               pins=[("1", "1", "+12V", "L", 68), ("2", "2", "+5V", "L", 69), ("3", "3", "VSYS", "L", 70),
                     ("4", "4", "+3V3", "L", 71), ("5", "5", "GND", "L", 72)]),
    "J5": dict(kind="box", value="UART debug 1x3", x=138, w=8,
               pins=[("1", "1", "UART_TX", "L", 78), ("2", "2", "UART_RX", "L", 79), ("3", "3", "GND", "L", 80)]),
    # microphone, pins on the same rows as the Pico pins
    # Adafruit #6049 (ICS-43434; #3421 SPH0645LM4H has the same header). Pin numbers are header
    # positions from Adafruit's board file: 3V, GND, BCLK, DOUT, LRCLK, SEL. SEL has a 47k pull-down on the module.
    "U7": dict(kind="box", value="Adafruit #6049 I2S mic (ICS-43434)", x=103, w=12,
               pins=[("4", "DOUT", "MIC_SD", "L", PY + 14), ("5", "LRCLK", "MIC_WS", "L", PY + 15), ("3", "BCLK", "MIC_SCK", "L", PY + 16),
                     ("1", "3V", "+3V3", "R", PY + 14), ("2", "GND", "GND", "R", PY + 15), ("6", "SEL", "GND", "R", PY + 16)]),
    # delayed path
    # Adafruit #6251 (PCM5100; #6250 PCM5102 is the same board). Pin numbers are header positions
    # from Adafruit's board file. Pins 1-8 are the 8-pin row: VIN, GND, WSEL, DIN, BCK, Lout, G, Rout.
    # Pins 9-14 are the 6-pin row, 0.6 in away: 3V, FM, MU, MCK, FIL, DE. The module straps every
    # pin of that row itself (10k: MCK, FIL, DE, FM low; MU high), so the carrier leaves them open.
    "U6": dict(kind="box", value="Adafruit #6251 I2S DAC (PCM5100)", x=101, w=12,
               pins=[("3", "WSEL", "I2S_LRCK", "L", 55), ("5", "BCK", "I2S_BCK", "L", 56), ("4", "DIN", "I2S_DOUT", "L", 57),
                     ("1", "VIN", "VSYS", "L", 59), ("2", "GND", "GND", "L", 60),
                     ("6", "Lout", "LINE_L", "R", 55), ("8", "Rout", "LINE_R", "R", 56), ("7", "G", "GND", "R", 57),
                     ("9", "3V", None, "R", 58), ("10", "FM", None, "R", 59), ("11", "MU", None, "R", 60),
                     ("12", "MCK", None, "R", 61), ("13", "FIL", None, "R", 62), ("14", "DE", None, "R", 63)]),
    # Optional 1x3 header. The DAC module's own 3.5 mm jack carries the same three signals.
    "J3": dict(kind="box", value="Line out header 1x3 (optional)", x=123, w=8,
               pins=[("1", "L", "LINE_L", "L", 55), ("2", "R", "LINE_R", "L", 56), ("3", "GND", "GND", "L", 57)]),
}

# Footprints. "spdif_delay" is the project library written by gen_footprints.py; the rest are
# KiCad 10 stock libraries. Every part must have an entry.
_R = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
_C = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
_HDR = "Connector_PinHeader_2.54mm:PinHeader_1x{:02d}_P2.54mm_Vertical"
_SKT = "Connector_PinSocket_2.54mm:PinSocket_1x{:02d}_P2.54mm_Vertical"
FOOTPRINTS = {
    "U1": "Module:RaspberryPi_Pico_Common_THT",
    "U2": "spdif_delay:Cliff_FCR684205", "U4": "spdif_delay:Cliff_FCR684205",
    "U3": "Package_DIP:DIP-14_W7.62mm_Socket",
    "U5": _SKT.format(4),
    "U6": "spdif_delay:Adafruit_PCM510x_6250_6251",
    "U7": _HDR.format(6),
    "U8": "OptoDevice:Vishay_MOLD-3Pin",
    "J1": "Connector_BarrelJack:BarrelJack_Horizontal",
    "J3": _HDR.format(3), "J4": _HDR.format(9), "J5": _HDR.format(3), "J6": _HDR.format(8), "J7": _HDR.format(5),
    "D1": "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "D2": "LED_THT:LED_D3.0mm",
    "D3": "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "F1": "Fuse:Fuse_Bourns_MF-RHT050",
    "SW1": "Button_Switch_THT:SW_PUSH_6mm", "C5": _C,
    "C1": _C, "C2": _C, "C3": _C, "C4": "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm",
    "R1": _R, "R2": _R, "R3": _R, "R4": _R, "R5": _R,
}

# Electrical pin types, so ERC can catch two outputs on one net or an input that nothing drives.
# Anything not listed is "passive": passives, headers, and supply inputs (typing those would need
# PWR_FLAG symbols after F1 and D3).
PIN_TYPES = {
    "U1.36": "power_out",                                   # 3V3_OUT
    "U1.30": "input",                                       # RUN
    "U2.1": "output",
    "U3.3": "tri_state", "U3.6": "tri_state", "U3.8": "tri_state", "U3.11": "tri_state",
    **{f"U3.{n}": "input" for n in (1, 2, 4, 5, 9, 10, 12, 13)},
    "U4.3": "input",
    "U5.4": "power_out",
    "U6.3": "input", "U6.4": "input", "U6.5": "input", "U6.6": "output", "U6.8": "output",
    "U7.3": "input", "U7.5": "input", "U7.6": "input", "U7.4": "tri_state",
    "U8.1": "output",
}
for _n, _name in PICO_NAMES.items():
    if _name.startswith("GP"):
        PIN_TYPES[f"U1.{_n}"] = "bidirectional"

# --------------------------------------------------------------------------
# Routes: net -> list of polylines. A point is (x, y) or "REF.PIN".
# JUNCTIONS: tee points. NETLABELS: (net, x, y) text on a wire.
# STUBS: power labels on a wire end: (net, x, y, angle).
# --------------------------------------------------------------------------
ROUTES = {
    "12V_IN": [["J1.1", "F1.1"]],
    "12V_F": [["F1.2", "D3.2"]],
    "+12V": [["D3.1", "U5.2"], [(55, 12), (55, 9)]],
    "RUN": [["U1.30", "SW1.1"]],
    "+5V": [["U5.4", "D1.2"], [(76, 12), (76, 9)]],
    "I2C_SDA": [["J4.2", "U1.6"], ["R3.2", (52, PY + 6)]],
    "I2C_SCL": [["J4.3", "U1.7"], ["R4.2", (55, PY + 7)]],
    "ENC_A": [["J4.5", "U1.9"]],
    "ENC_B": [["J4.6", "U1.10"]],
    "ENC_SW": [["J4.4", "U1.11"]],
    "BTN_BAK": [["J4.7", "U1.12"]],
    "BTN_CNF": [["J4.1", "U1.14"]],
    "SPDIF_IN": [["U2.1", "U1.20"], [(32, 50), (32, 56), "U3.2"], ["C5.2", (30, 50)]],
    "SB_MUTE": [["U1.19", (35, 49), (35, 62), "R1.2"], [(35, 57), "U3.1"]],
    "IR_OUT": [["U1.31", "U8.1"]],
    "SPDIF_OUT": [["U3.3", "U4.3"], [(64, 56), (64, 62), "R2.1"]],
    "LED": [["U1.32", "R5.1"]],
    "LED_K": [["R5.2", "D2.2"]],
    "MIC_SD": [["U1.27", "U7.4"]],
    "MIC_WS": [["U1.26", "U7.5"]],
    "MIC_SCK": [["U1.25", "U7.3"]],
    "I2S_LRCK": [["U1.24", (85, PY + 17), (85, 55), "U6.3"]],
    "I2S_BCK": [["U1.22", (83, PY + 19), (83, 56), "U6.5"]],
    "I2S_DOUT": [["U1.21", (81, PY + 20), (81, 57), "U6.4"]],
    "LINE_L": [["U6.6", "J3.1"]],
    "LINE_R": [["U6.8", "J3.2"]],
}
JUNCTIONS = [(55, 12), (76, 12), (30, 50), (52, PY + 6), (55, PY + 7), (32, 50), (35, 57), (64, 56)]
NETLABELS = [
    ("I2C_SDA", 47.5, PY + 6), ("I2C_SCL", 47.5, PY + 7), ("ENC_A", 48, PY + 9), ("ENC_B", 48, PY + 10),
    ("ENC_SW", 48, PY + 11), ("BTN_BAK", 48, PY + 12), ("BTN_CNF", 48, PY + 14),
    ("SB_MUTE", 48, 49), ("SPDIF_IN", 40, 50), ("SPDIF_OUT", 56, 56), ("IR_OUT", 103, PY + 10),
    ("LED", 79, PY + 9), ("MIC_SD", 80, PY + 14), ("MIC_WS", 80, PY + 15), ("MIC_SCK", 80, PY + 16),
    ("I2S_LRCK", 87, 55), ("I2S_BCK", 87, 56), ("I2S_DOUT", 87, 57),
    ("LINE_L", 110, 55), ("LINE_R", 110, 56),
    ("LED_K", 90, PY + 9),
    ("12V_IN", 27.2, 12), ("12V_F", 39.2, 12), ("RUN", 79.5, PY + 11),
]
STUBS = [("+5V", 76, 9, 90), ("+12V", 55, 9, 90)]
NOTES = [
    (14, 6, "POWER  One 12 V wall wart, split outside the box by a 5.5 mm barrel splitter: one leg to the amp, one to J1. F1 and D3 guard against a short or a reversed plug. U5 (legacy Pololu module) makes 5 V; EN floats, it self-enables. D1 lets USB stay plugged in. The DAC runs from VSYS, so it works on USB power alone."),
    (14, 26, "USER INTERFACE  Legacy module and pins. J4 pin numbers are header positions 1-9 (CON SDA SCL PSH TRA TRB BAK GND VCC)."),
    (14, 78, "OPTICAL  Light in at U2 becomes a 3.3 V logic signal. It tees: up into the Pico (decode + delay), and through U3 channel 1 to U4 (bit-exact copy to the soundbar)."),
    (14, 80, "R1 holds U3 channel 1 on, so the board passes audio with no firmware. GP14 high mutes the soundbar feed. Channels 2 to 4 are unused and tied off."),
    (88, 50, "DELAYED PATH  Pico ring buffer -> I2S -> DAC -> amp. Volume is scaled digitally in firmware."),
    (84, 26, "MIC, STATUS LED, IR  The Pico clocks the mic, so its samples line up with the audio it is sending."),
    (109, 64, "BRING-UP HEADERS  J6 for a logic analyser, J7 for a meter, J5 for serial debug."),
    (84, 82, "DRAFT 0.8, 2026-12-12. Not bench tested. U2/U4 pins are from the Cliff datasheets; U6/U7 pin numbers are header positions from Adafruit's board files."),
    (84, 84, "R3/R4: omit if the OLED module already has I2C pull-ups. All GND labels are one net; return analog ground at the DAC. U6 pins 9-14 are strapped on the module."),
]


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def fnt(extra="", size=1.27):
    return f"(effects (font (size {size} {size})){extra})"


def mm(v):
    return f"{v * G:.3f}"


def geometry():
    """Return pin end positions {ref.num: (x, y, side)} and box extents, in grid units (no offset)."""
    ends, boxes = {}, {}
    for ref, p in PARTS.items():
        k = p["kind"]
        if k == "box":
            ys = [y for *_, y in p["pins"]]
            top, bot = min(ys) - 1, max(ys) + 1
            boxes[ref] = (p["x"] - p["w"] / 2, top, p["x"] + p["w"] / 2, bot)
            for num, name, net, side, y in p["pins"]:
                x = p["x"] - p["w"] / 2 - 1 if side == "L" else p["x"] + p["w"] / 2 + 1
                ends[f"{ref}.{num}"] = (x, y, side, net)
        elif k == "h2":
            boxes[ref] = (p["x"] - 3, p["y"] - 0.5, p["x"] + 3, p["y"] + 0.5)
            (n1, _, net1), (n2, _, net2) = p["pins"]
            ends[f"{ref}.{n1}"] = (p["x"] - 4, p["y"], "L", net1)
            ends[f"{ref}.{n2}"] = (p["x"] + 4, p["y"], "R", net2)
        elif k == "v2":
            boxes[ref] = (p["x"] - 0.4, p["y"] - 1, p["x"] + 0.4, p["y"] + 1)
            (n1, _, net1), (n2, _, net2) = p["pins"]
            ends[f"{ref}.{n1}"] = (p["x"], p["y"] - 2, "T", net1)
            ends[f"{ref}.{n2}"] = (p["x"], p["y"] + 2, "B", net2)
        else:
            sys.exit(f"{ref}: unknown kind {k!r}")
    return ends, boxes


def expected_nets():
    nets = {}
    ends, _ = geometry()
    for key, (_, _, _, net) in ends.items():
        if net is not None:
            nets.setdefault(net, []).append(key)
    return nets


def build():
    ends, boxes = geometry()
    errors = []
    for ref in PARTS:
        if ref not in FOOTPRINTS:
            errors.append(f"{ref}: no footprint in FOOTPRINTS")
    for ref in FOOTPRINTS:
        if ref not in PARTS:
            errors.append(f"FOOTPRINTS names {ref}, which is not a part")
    for key in PIN_TYPES:
        if key not in ends:
            errors.append(f"PIN_TYPES names {key}, which is not a pin")
    routed = set()
    wires = []
    for net, polys in ROUTES.items():
        for poly in polys:
            pts = []
            for pt in poly:
                if isinstance(pt, str):
                    if pt not in ends:
                        errors.append(f"route {net}: unknown pin {pt}")
                        continue
                    x, y, _, pnet = ends[pt]
                    if pnet != net:
                        errors.append(f"route {net}: pin {pt} belongs to net {pnet}")
                    routed.add(pt)
                    pts.append((x, y))
                else:
                    pts.append(pt)
            for a, b in zip(pts, pts[1:]):
                if a[0] != b[0] and a[1] != b[1]:
                    errors.append(f"route {net}: diagonal segment {a} -> {b}")
                wires.append((a, b))
    for key, (x, y, side, net) in ends.items():
        is_tap = key in TAP_PINS or key.split(".")[0] in TAP_REFS
        if net is not None and net not in POWER and key not in routed and not is_tap:
            errors.append(f"signal pin {key} ({net}) has no wire")
    if errors:
        sys.exit("SCHEMATIC TABLE ERRORS:\n  " + "\n  ".join(errors))
    # KiCad only joins a tee where wire segments END at the junction, so split there.
    for jx, jy in JUNCTIONS:
        hit = False
        split = []
        for a, b in wires:
            on_h = a[1] == b[1] == jy and min(a[0], b[0]) < jx < max(a[0], b[0])
            on_v = a[0] == b[0] == jx and min(a[1], b[1]) < jy < max(a[1], b[1])
            if on_h or on_v:
                split += [(a, (jx, jy)), ((jx, jy), b)]
                hit = True
            else:
                split.append((a, b))
                hit = hit or (jx, jy) in (a, b)
        if not hit:
            sys.exit(f"SCHEMATIC TABLE ERROR: junction {(jx, jy)} is not on any wire")
        wires = split

    o = []
    o.append(f"(kicad_sch (version 20230121) (generator eeschema)\n  (uuid {ROOT_UUID})\n  (paper \"A3\")")
    o.append("  (title_block (title \"spdif-delay-pico: one-box system\") (date \"2026-12-12\") (rev \"0.8 DRAFT\")"
             " (comment 1 \"Optical in, buffered optical out, delayed line out to amp, mic, OLED/encoder\")"
             " (comment 2 \"Generated by kicad/gen_schematic.py. Not bench tested.\"))")
    o.append("  (lib_symbols")
    for ref, p in PARTS.items():
        x0, top, x1, bot = boxes[ref]
        k = p["kind"]
        o.append(f"    (symbol {q('sd:' + ref)} (pin_names (offset 0.6)) (in_bom yes) (on_board yes)")
        o.append(f"      (property \"Reference\" {q(ref[0])} (at 0 0 0) {fnt(' hide')})")
        o.append(f"      (property \"Value\" {q(p['value'])} (at 0 0 0) {fnt(' hide')})")
        o.append(f"      (property \"Footprint\" \"\" (at 0 0 0) {fnt(' hide')})")
        o.append(f"      (property \"Datasheet\" \"\" (at 0 0 0) {fnt(' hide')})")
        if k == "v2":
            o.append(f"      (symbol {q(ref + '_0_1')} (rectangle (start {mm(-0.4)} {mm(1)}) (end {mm(0.4)} {mm(-1)})"
                     " (stroke (width 0.254) (type default)) (fill (type background))))")
            o.append(f"      (symbol {q(ref + '_1_1')}")
            (n1, nm1, _), (n2, nm2, _) = p["pins"]
            o.append(f"        (pin passive line (at 0 {mm(2)} 270) (length {mm(1)}) (name {q(nm1)} {fnt()}) (number {q(n1)} {fnt(size=1.0)}))")
            o.append(f"        (pin passive line (at 0 {mm(-2)} 90) (length {mm(1)}) (name {q(nm2)} {fnt()}) (number {q(n2)} {fnt(size=1.0)}))")
            o.append("      )\n    )")
            continue
        cx = p["x"]
        # library origin = (cx, top) on the sheet; library y is up
        o.append(f"      (symbol {q(ref + '_0_1')} (rectangle (start {mm(x0 - cx)} 0) (end {mm(x1 - cx)} {mm(-(bot - top))})"
                 " (stroke (width 0.254) (type default)) (fill (type background))))")
        o.append(f"      (symbol {q(ref + '_1_1')}")
        if k == "box":
            pinlist = [(num, name, side, y) for num, name, _, side, y in p["pins"]]
        else:
            (n1, nm1, _), (n2, nm2, _) = p["pins"]
            pinlist = [(n1, nm1, "L", p["y"]), (n2, nm2, "R", p["y"])]
        for num, name, side, y in pinlist:
            px = (x0 - cx - 1) if side == "L" else (x1 - cx + 1)
            ang = 0 if side == "L" else 180
            ptype = PIN_TYPES.get(f"{ref}.{num}", "passive")
            o.append(f"        (pin {ptype} line (at {mm(px)} {mm(-(y - top))} {ang}) (length {mm(1)})"
                     f" (name {q(name)} {fnt()}) (number {q(num)} {fnt(size=1.0)}))")
        o.append("      )\n    )")
    o.append("  )")

    X = lambda v: mm(v + OX)
    Y = lambda v: mm(v + OY)
    # wires, junctions, labels
    for i, (a, b) in enumerate(wires):
        o.append(f"  (wire (pts (xy {X(a[0])} {Y(a[1])}) (xy {X(b[0])} {Y(b[1])})) (stroke (width 0) (type default)) (uuid {uid('w', i)}))")
    for i, (x, y) in enumerate(JUNCTIONS):
        o.append(f"  (junction (at {X(x)} {Y(y)}) (diameter 0) (color 0 0 0 0) (uuid {uid('j', i)}))")
    for i, (net, x, y) in enumerate(NETLABELS):
        o.append(f"  (label {q(net)} (at {X(x)} {Y(y)} 0) {fnt(' (justify left bottom)', 1.0)} (uuid {uid('nl', i)}))")

    def glabel(net, x, y, ang, tag):
        just = {0: "left", 180: "right", 90: "left", 270: "right"}[ang]
        o.append(f"  (global_label {q(net)} (shape passive) (at {X(x)} {Y(y)} {ang}) {fnt(f' (justify {just})')}"
                 f" (uuid {uid('gl', tag)}) (property \"Intersheetrefs\" \"\" (at 0 0 0) {fnt(' hide')}))")

    for i, (net, x, y, ang) in enumerate(STUBS):
        glabel(net, x, y, ang, f"stub{i}")
    for key, (x, y, side, net) in ends.items():
        if net is None:
            o.append(f"  (no_connect (at {X(x)} {Y(y)}) (uuid {uid('nc', key)}))")
        elif net in POWER and key not in routed:
            glabel(net, x, y, {"L": 180, "R": 0, "T": 90, "B": 270}[side], key)
        elif key not in routed:
            # tap: a short stub wire with the net name on it
            dx = -4 if side == "L" else 4
            o.append(f"  (wire (pts (xy {X(x)} {Y(y)}) (xy {X(x + dx)} {Y(y)})) (stroke (width 0) (type default)) (uuid {uid('tw', key)}))")
            lx = x + dx if side == "L" else x + 0.3
            o.append(f"  (label {q(net)} (at {X(lx)} {Y(y)} 0) {fnt(' (justify left bottom)', 1.0)} (uuid {uid('tl', key)}))")
    for i, (x, y, text) in enumerate(NOTES):
        o.append(f"  (text {q(text)} (at {X(x)} {Y(y)} 0) {fnt(' (justify left bottom)')} (uuid {uid('note', i)}))")

    # symbol instances
    for ref, p in PARTS.items():
        x0, top, x1, bot = boxes[ref]
        k = p["kind"]
        if k == "v2":
            sx, sy = p["x"], p["y"]
            tx = sx - 1 if p.get("text") == "L" else sx + 1
            just = " (justify right)" if p.get("text") == "L" else " (justify left)"
            rpos, vpos = (tx, sy - 0.5, just), (tx, sy + 0.6, just)
        else:
            sx, sy = p["x"], top
            if p.get("text") == "B":
                rpos, vpos = (x0, bot + 0.9, " (justify left)"), (x0, bot + 2.0, " (justify left)")
            else:
                rpos, vpos = (x0, top - 1.7, " (justify left)"), (x0, top - 0.6, " (justify left)")
        o.append(f"  (symbol (lib_id {q('sd:' + ref)}) (at {X(sx)} {Y(sy)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {uid('sym', ref)})")
        o.append(f"    (property \"Reference\" {q(ref)} (at {X(rpos[0])} {Y(rpos[1])} 0) {fnt(rpos[2])})")
        o.append(f"    (property \"Value\" {q(p['value'])} (at {X(vpos[0])} {Y(vpos[1])} 0) {fnt(vpos[2], 1.0)})")
        o.append(f"    (property \"Footprint\" {q(FOOTPRINTS[ref])} (at {X(sx)} {Y(sy)} 0) {fnt(' hide')})")
        o.append(f"    (property \"Datasheet\" \"\" (at {X(sx)} {Y(sy)} 0) {fnt(' hide')})")
        nums = [pp[0] for pp in p["pins"]]
        if len(nums) != len(set(nums)):
            sys.exit(f"{ref}: duplicate pin numbers {nums}")
        for num in nums:
            o.append(f"    (pin {q(num)} (uuid {uid('pin', ref, num)}))")
        o.append(f"    (instances (project {q(PROJECT)} (path {q('/' + ROOT_UUID)} (reference {q(ref)}) (unit 1))))")
        o.append("  )")
    o.append("  (sheet_instances (path \"/\" (page \"1\")))\n)")
    return "\n".join(o) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: gen_schematic.py OUTPUT.kicad_sch")
    text = build()
    with open(sys.argv[1], "w") as f:
        f.write(text)
    nets = expected_nets()
    print(f"wrote {sys.argv[1]}: {len(PARTS)} parts, {len(nets)} nets")
