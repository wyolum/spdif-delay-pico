# Carrier board plan, 2026-11-28

Schematic: `kicad/spdif-delay-pico.kicad_sch`, draft 0.4 (PDF in this folder). Layout not started.

## Board concept

Two-layer, all through-hole carrier. Every active part is a plug-in module or a socketed chip,
so bring-up is "plug in the next thing", and a dead part is swapped without soldering.

| Ref | Part | Mounting |
|---|---|---|
| U1 | Raspberry Pi Pico 2 W | 2x 1x20 socket strips |
| U2 | TOSLINK receiver, Cliff FCR684205R | Soldered, board edge |
| U4 | TOSLINK transmitter, Cliff FCR684205T | Soldered, board edge |
| U3 | SN74AHC125N | DIP-14 socket |
| U5 | Pololu #5267 5 V buck | 1x4 socket (EN, VIN, GND, VOUT) |
| U6 | PCM5102A DAC breakout | Header socket, footprint depends on the board bought |
| U7 | I2S MEMS mic breakout | Header socket, or 6-wire lead to a front-panel mic |
| U8 | TSOP38238 IR receiver (optional) | 3-pin, or lead to the front panel |
| J4 | OLED_Encoder module | 1x9 header, cable to the front panel |
| J1 | 12 V in (one leg of an external 5.5 mm barrel splitter; the other leg feeds the amp) | Barrel jack |
| J3 | Line out to the amp | 3-pin header (or use the DAC board's own jack) |
| J5, J6, J7 | UART, logic-analyser and power test headers | 0.1 in pin headers |

## Bring-up stages

Power comes from the Pico's USB port through stage 6. The Pololu and 12 V arrive last.

| Stage | Add to the board | Test | Pass |
|---|---|---|---|
| 1 | U1 sockets + Pico, U2, C1 | Pico decodes the TV's optical signal | Lock at 48 kHz for an hour. SPDIF_IN visible on J6 pin 1 |
| 2 | U6 (DAC), cable to the amp | Passthrough audio | An hour of music with no clicks. Clocks visible on J6 pins 3-5 |
| 3 | Firmware only | Delay buffer, T_box measurement | T_box under 17 ms. Tick test under 0.5 ms. Sounds right |
| 4 | J4 + OLED module, R3/R4 if needed | Knob mode, flash storage | Delay survives a power cycle |
| 5 | U7 (mic) | Active mode: acquire, then track | Within 0.5 ms of the knob setting |
| 6 | U3 in its socket, U4, C2, C3, R1, R2, R6 | Built-in splitter, BlueRigger retired | Soundbar plays with the Pico unplugged |
| 7 | U5, D1, C4, J1 | Single 12 V supply | Rails correct on J7 with the Pico out. Then no hum at the couch |
| 8 | Enclosure | Daily use | A week without touching it |

Until stage 6 the BlueRigger keeps feeding the soundbar, so the soundbar path is never at risk.

## Design choices made for staged bring-up

- **DAC on VSYS, not +5V.** On USB power the Pololu rail is dead (D1 blocks it), so the DAC takes
  the Pico's own supply rail. It then works in stages 2 to 6 without the 12 V supply.
- **Board passes audio with no firmware.** R1 holds buffer channel 1 enabled and R6 holds channel 2
  disabled, so the soundbar feed works even with the Pico unplugged or crashed.
- **Stretch goal reserved.** Buffer channel 2 (GP13 data, GP12 enable) lets a later firmware drive
  the optical output with a Pico-generated, delayed signal. No hardware change needed.
- **Three test headers.** J6 exposes seven signals plus ground for a logic analyser, J7 the four
  rails for a meter, J5 a serial port for debug text.
- **Pololu tested alone first.** In stage 7, plug in U5 with the Pico removed and read J7 before
  anything else sees 5 V.

## Pin assignments (draft 0.4)

| GPIO | Signal | GPIO | Signal |
|---|---|---|---|
| GP0 / GP1 | UART TX / RX (debug) | GP16 | I2S data to DAC |
| GP4 / GP5 | I2C SDA / SCL (OLED) | GP17 / GP18 | I2S bit clock / word clock |
| GP6 / GP7 | Encoder A / B | GP19 / GP20 / GP21 | Mic clock / word select / data |
| GP8 | Knob press | GP26 | IR receiver |
| GP9 / GP10 | BACK / CONFIRM | GP27 | Status LED |
| GP12 | Generated-feed enable (stretch) | GP13 | Generated S/PDIF (stretch) |
| GP14 | Soundbar mute | GP15 | S/PDIF in |

## Blocked on before layout

1. Exact DAC and mic breakout boards chosen, so their header footprints are real.
2. Cliff transmitter pinout and both jacks' footprints checked against the datasheets.
3. Pololu #5267 footprint checked against a physical module (pad order EN, VIN, GND, VOUT).
4. ~~Board outline: does the amp go under, beside, or separate from this board in the enclosure?~~
   Decided 2026-11-28: the amp stays in its own case and this project's enclosure sits on top of it.
   Amp case depth, front to back: 92.1 mm by caliper (2026-11-28), not counting knobs or rear terminals.
   Amp case height: 40 mm (Justin, 2026-11-28).
   Panels (2026-11-28): both TOSLINK jacks, the DAC's 3.5 mm jack and the 12 V jack face the back.
   OLED and knob on the front. The mic goes on the front panel on a lead from a 1x6 header (U7).
   Amp case width: not measured directly. Scaled from a top-down photo using the 92.1 mm depth
   as the reference, about 163 mm (1035 px wide / 585 px deep x 92.1 mm). Treat as +/- 5 mm.
   One 12 V wall wart feeds the amp and this board through an external 5.5 mm barrel splitter, so J2 is gone (draft 0.6).
