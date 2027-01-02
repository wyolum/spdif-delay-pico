# SyncUp carrier board plan, 2026-11-28

Schematic: `kicad/spdif-delay-pico.kicad_sch`, draft 0.11 (PDF in this folder). Board routed, not yet reviewed or ordered.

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
| U6 | Adafruit #6251 I2S DAC (PCM5100) | Header sockets |
| U7 | Adafruit #6049 I2S mic (ICS-43434) | 1x6 header, 6-wire lead to the front panel |
| U8 | TSOP38238 IR receiver (optional) | 3-pin, or lead to the front panel |
| J4 | OLED_Encoder module | 1x9 header, cable to the front panel |
| J1 | 12 V in (one leg of an external 5.5 mm barrel splitter; the other leg feeds the amp) | Barrel jack |
| J3 | Line out to the amp | 3-pin header (or use the DAC board's own jack) |
| J5, J6, J7 | UART, logic-analyser and power test headers. J7 also carries the Pololu's EN pin | 0.1 in pin headers |
| J8, J9 | Spare Pico pins: GP2, GP3, GP11, GP12, GP13 (J8); VBUS, 3V3_EN, ADC_VREF, GP28, GP22 (J9). Each has 3V3 and GND | 1x7 pin headers |
| J10 | Spare buffer channels 2 to 4 of U3, plus GND | 1x10 pin header |
| J11 | The DAC module's six option pins, plus GND | 1x7 pin header |
| RN1 | Bourns 4607X-101-103LF, 6x 10k bussed resistor pack: holds the spare buffers off and their inputs high | Soldered, SIP-7 |
| F1, D3 | Polyfuse (0.5 A hold) and series 1N5817 on the 12 V input | Soldered |
| C5 | 33 pF from the receiver output to ground | Soldered, next to U2 |
| R7, R8, R9 | 47, 68 and 47 ohm series resistors on the optical out, mic clock and DAC bit clock | Soldered, each next to the pin that drives it |
| SW1 | Reset button, RUN to ground | Soldered, 6 mm tactile |

## Bring-up stages

Power comes from the Pico's USB port through stage 6. The Pololu and 12 V arrive last.

| Stage | Add to the board | Test | Pass |
|---|---|---|---|
| 1 | U1 sockets + Pico, U2, C1, C5, SW1, J5, J6, J7, R5, D2 | Pico decodes the TV's optical signal | Lock at 48 kHz for an hour. SPDIF_IN visible on J6 pin 1 |
| 2 | U6 (DAC), R9, cable to the amp | Passthrough audio | An hour of music with no clicks. I2S signals visible on J6 pins 3-5 |
| 3 | Firmware only | Delay buffer, T_box measurement | T_box at or under 5 ms (target; about 17 ms is the hard limit). Tick test under 0.5 ms. Sounds right |
| 4 | J4 + OLED module, R3/R4 if needed, U8 if IR is chosen | Knob mode, flash storage | Delay survives a power cycle |
| 5 | U7 (mic), R8 | Active mode: acquire, then track | Within 0.5 ms of the knob setting |
| 6 | U3 in its socket, U4, C2, C3, R1, R2, R7 | Built-in splitter, BlueRigger retired | Soundbar plays with the Pico powered and no firmware loaded |
| 7 | U5, D1, C4, J1, F1, D3 | Single 12 V supply | With the Pico out, +12V (a diode drop below the supply) and +5V correct on J7 and VSYS a diode drop below +5V (+3V3 reads 0 V, the Pico makes it). Pico in, +3V3 correct. Then no hum at the couch |
| 8 | Enclosure | Daily use | A week without touching it |

Until stage 6 the BlueRigger keeps feeding the soundbar, so the soundbar path is never at risk.

The built-in splitter needs the Pico in its socket and powered: U2, U3 and U4 take +3V3 from the
Pico's 3V3_OUT. The soundbar feed survives a firmware crash, not an unplugged Pico. Decided
2026-12-12 (Justin): this is acceptable, no separate 3.3 V regulator.

## Design choices made for staged bring-up

- **DAC on VSYS, not +5V.** On USB power the Pololu rail is dead (D1 blocks it), so the DAC takes
  the Pico's own supply rail. It then works in stages 2 to 6 without the 12 V supply.
- **Board passes audio with no firmware.** R1 holds buffer channel 1 enabled, so the
  soundbar feed works with blank or crashed firmware. The Pico must still be
  plugged in and powered, because it supplies +3V3 to the optical parts.
- **Stretch goal dropped (Justin, 2026-12-12).** No delay on the optical feed. Buffer channels 2
  to 4 are spare, R6 is removed, and GP12 and GP13 are free (draft 0.8).
- **Every unused pin is broken out (draft 0.10).** J8 to J11, plus EN on J7. All of it is 3.3 V logic except
  VBUS (5 V). A spare buffer channel turns on when its OE pin is pulled low. Every header pin is named on both sides of the board.
- **Regulator flat, parts up (draft 0.11).** U5 has a full-size module outline, and nothing is placed under it:
  F1 and D3 were there and are now beside it. Standing it on a right-angle header was considered and
  dropped (Justin, 2026-12-31): the board would not get smaller and the box would have to be taller.
- **Input protection (draft 0.8, from the 2026-12-09 review).** F1 limits a short on the board and D3
  blocks a reversed plug. The Pololu module has no reverse-voltage protection of its own (its
  product page, checked 2026-12-12). 1N5817 is rated 20 V reverse, so it suits a 12 V supply only.
- **Series resistors (draft 0.9).** R7, R8 and R9 stop ringing on the three lines that need it. The values
  come from a simulation of the board's tracks and have not been measured. The mic clock needs it most,
  because the lead to the front panel adds length: keep that lead short. In firmware, leave the Pico's
  pins at the default 4 mA, slow edges. At 12 mA with no resistor, the simulated mic clock rang enough
  to count twice.
- **Three test headers.** J6 exposes seven signals plus ground for a logic analyser, J7 the four
  rails for a meter, J5 a serial port for debug text.
- **Pololu tested alone first.** In stage 7, plug in U5 with the Pico removed and read J7 before
  anything else sees 5 V.

## Pin assignments (draft 0.11)

| GPIO | Signal | GPIO | Signal |
|---|---|---|---|
| GP0 / GP1 | UART TX / RX (debug) | GP16 | I2S data to DAC |
| GP4 / GP5 | I2C SDA / SCL (OLED) | GP17 / GP18 | I2S bit clock / word clock |
| GP6 / GP7 | Encoder A / B | GP19 / GP20 / GP21 | Mic clock / word select / data |
| GP8 | Knob press | GP26 | IR receiver |
| GP9 / GP10 | BACK / CONFIRM | GP27 | Status LED |
| GP2 / GP3 / GP11 / GP12 / GP13 | Free, on J8 | GP22 / GP28 | Free, on J9 |
| GP14 | Soundbar mute | GP15 | S/PDIF in |

## Blocked on before layout

1. ~~Exact DAC and mic breakout boards chosen.~~ Done: Adafruit #6251 and #6049.
2. ~~Cliff transmitter pinout checked against the datasheet.~~ Done: 1 GND, 2 Vcc, 3 Vin (v2.1).
   Still open: both jack footprints checked against physical parts with a 1:1 print.
3. Pololu #5267 footprint checked against a physical module (pad order EN, VIN, GND, VOUT).
4. ~~Board outline: does the amp go under, beside, or separate from this board in the enclosure?~~
   Decided 2026-11-28: the amp stays in its own case and the SyncUp enclosure sits on top of it.
   Amp case depth, front to back: 92.1 mm by caliper (2026-11-28), not counting knobs or rear terminals.
   Amp case height: 40 mm (Justin, 2026-11-28).
   Panels (2026-11-28): both TOSLINK jacks, the DAC's 3.5 mm jack and the 12 V jack face the back.
   OLED and knob on the front. The mic goes on the front panel on a lead from a 1x6 header (U7).
   Amp case width: not measured directly. Scaled from a top-down photo using the 92.1 mm depth
   as the reference, about 163 mm (1035 px wide / 585 px deep x 92.1 mm). Treat as +/- 5 mm.
   One 12 V wall wart feeds the amp and this board through an external 5.5 mm barrel splitter, so J2 is gone (draft 0.6).
