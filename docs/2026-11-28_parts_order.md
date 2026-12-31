# SyncUp parts order, 2026-11-28

One order covering every bring-up stage. Matches schematic draft 0.10.

How each price and stock figure was checked is in the last column:

- **live**: read from the vendor's own page or API on 2026-11-28.
- **snippet**: from a web-search summary of the DigiKey page, undated. Confirm in the cart.
- **none**: not checked.

DigiKey, Mouser and Newark refuse automated access, so nothing from them is live.

## Modules

| Qty | Part | Vendor part | Unit price | Stock | Checked | Notes |
|---|---|---|---|---|---|---|
| 2 | Adafruit PCM5100 I2S DAC, 3.5 mm line out | Adafruit #6251 | $3.95 | In stock | live | U6. One spare. #6250 (PCM5102, $4.95, out of stock) is the same board |
| 2 | Adafruit I2S MEMS mic, ICS-43434 | Adafruit #6049 | $8.95 | In stock | live | U7. One spare. #3421 (SPH0645, $6.95, backordered) has the same header |
| 1 | Pololu 5 V step-down, APM81815 | Pololu #5267 | $6.95 | Active, count not shown | live | U5. Skip if there is a legacy spare |

## Optical and logic

| Qty | Part | Vendor part | Unit price | Stock | Checked | Notes |
|---|---|---|---|---|---|---|
| 2 | Cliff FCR684205R TOSLINK receiver | DigiKey 4654-FCR684205R-ND | $6.29 | about 1,093 | snippet | U2. One spare |
| 2 | Cliff FCR684205T TOSLINK transmitter | DigiKey, search FCR684205T | $4.36 | 441 | snippet | U4. One spare |
| 2 | TI SN74AHC125N, DIP-14 | DigiKey 296-4531-5-ND | $0.82 | 733 | snippet | U3. One spare |
| 2 | DIP-14 socket | | | | none | |
| 1 | Vishay TSOP38238 IR receiver | | | | none | U8, optional |

## Passives and diodes

| Qty | Part | Used as | Checked |
|---|---|---|---|
| 5 | 1N5817 Schottky | D1, D3 (2 used) | none |
| 2 | Bourns MF-RHT050 radial polyfuse | F1. KiCad's footprint text gives 0.5 A hold, 0.92 A trip. Rated 30 V, 40 A max per the Bourns table (read on a datasheet mirror, 2026-12-26), so it suits 12 V, 5 A | none |
| 5 | 33 pF ceramic, radial, 5 mm pitch | C5. The receiver datasheet asks for about 30 pF | none |
| 0 | 6 mm tactile switch, through-hole | SW1. On hand per the parts inventory (TS-1109, 5 pcs); not test-fitted to the footprint | none |
| 5 | 0.1 uF ceramic, radial | C1, C2, C3 | none |
| 2 | 10 uF, radial | C4 | none |
| 5 | 10k resistor, 1/4 W | R1, R2 | none |
| 5 | 4.7k resistor, 1/4 W | R3, R4 | none |
| 5 | 330 ohm resistor, 1/4 W | R5 | none |
| 5 | 47 ohm resistor, 1/4 W | R7, R9 | none |
| 5 | 68 ohm resistor, 1/4 W | R8 | none |
| 2 | 3 mm LED | D2 | none |

## Connectors and sockets (0.1 in pitch)

| Qty | Part | Used as | Checked |
|---|---|---|---|
| 2 | 1x20 female socket strip | U1 (Pico 2 W) | none |
| 1 | 1x8 female socket strip | U6 row A | none |
| 2 | 1x6 female socket strip | U6 row B, U7 | none |
| 1 | 1x4 female socket strip | U5 | none |
| 1 | 1x9 pin header | J4 | none |
| 2 | 1x40 breakaway pin header | J5 to J11, 48 pins in all | none |
| 1 | Bourns 4607X-101-103LF, 6x 10k bussed resistor pack, SIP-7 (pin 1 common), 2 % | RN1. DigiKey 4607X-101-103LF-ND. Leads (0.60 x 0.30 mm max) and pitch checked against the footprint in the Bourns datasheet. Match the pin 1 mark to the square pad | snippet (2026-12-31): about 1,200 in stock, $0.37 |
| 1 | 5.5 mm barrel Y-splitter, 1 female to 2 male | Wall wart to amp and J1 | none |
| 1 | DC barrel jack, through-hole | J1 | none |

## Cost of the lines with a known price

    2 x 3.95 + 2 x 8.95 + 6.95 + 2 x 6.29 + 2 x 4.36 + 2 x 0.82 = 55.69 USD

Excludes shipping, tax and every line marked "none".

## Open before ordering

1. **Barrel size.** 5.5 mm outer is decided. The pin size (2.1 or 2.5 mm) of the Lepy's brick sets
   the splitter and J1. Not measured.
2. **One vendor or three.** A web-search summary showed DigiKey stocking Adafruit #6251 (233 in
   stock, $3.95). Whether DigiKey also has #6049 and Pololu #5267 was not checked. If it does,
   the whole list is one cart.
3. **DAC to amp cable.** The DAC board has its own 3.5 mm jack, so J3 on the carrier may not be
   needed. Which input the amp takes, and the cable for it, is not on this list.
4. ~~**30 pF on the receiver output.**~~ Done in draft 0.8: C5, 33 pF.
5. **Small parts on hand.** Resistors, capacitors, headers and LEDs may already be in the shop.

## Where the pin facts came from

| Part | Fact | Source |
|---|---|---|
| FCR684205R | 1 Vout, 2 GND, 3 Vcc | Cliff datasheet v1.0, 2016-07-28 |
| FCR684205T | 1 GND, 2 Vcc, 3 Vin | Cliff datasheet v2.1, 2023-07-11 |
| Adafruit #6251 | Row A: VIN, GND, WSEL, DIN, BCK, Lout, G, Rout. Row B: 3V, FM, MU, MCK, FIL, DE. Rows 0.6 in apart | github.com/adafruit/Adafruit-PCM510x-I2S-DAC-PCB |
| Adafruit #6049 | 3V, GND, BCLK, DOUT, LRCLK, SEL | github.com/adafruit/Adafruit-I2S-MEMS-Microphone-Breakout-PCB |
| pico-extras I2S | Clocks on two adjacent pins, bit clock first by default. Data pin free | pico-extras `pico_audio_i2s`, commit 52fd7a7 |

None of these has been checked against a physical part.
