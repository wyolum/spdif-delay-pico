# SyncUp

SyncUp (repo and KiCad project: spdif-delay-pico) is one box that lets a Yamaha ATS-1090 soundbar and a pair of passive Bose speakers play together.
The soundbar's processing makes it about 17 ms late, so SyncUp delays the Bose path to match.

**Start here:** `docs/2026-11-28_handoff.md` (state, decisions, next step).

## What SyncUp is

    TV optical in --> receiver --+--> buffer --> transmitter --> soundbar (undelayed, bit-exact)
                                 |
                                 +--> Pico 2 W (decode, ring-buffer delay, volume) --> I2S DAC --> amp --> Bose
                                        ^   ^
                                      mic   OLED + knob          one 12 V supply for everything

- Outside: optical in, optical out, speaker terminals, 12 V jack. Front: OLED, knob, two buttons, mic.
- Two modes: **knob** (delay set by hand) and **active** (mic-driven: acquire the offset by
  cross-correlation against the known signal, then track it).
- Replaces the BlueRigger splitter and the DAC dongle, and houses the existing Lepy LP-2020A amp.

## Status (2026-12-31, draft 0.11)

Design only. Schematic draft 0.11 passes the netlist check and ERC, and the carrier board is routed.
No boards or parts ordered, no firmware, nothing bench tested.

## Layout of this repo

| Path | Contents |
|---|---|
| `docs/2026-11-28_handoff.md` | Where things stand and what to do next |
| `docs/2026-11-28_board_plan.md` | Carrier-board concept, bring-up stages, pin assignments |
| `docs/2026-12-31_one-box_schematic.pdf` | Schematic draft 0.11 |
| `docs/2026-11-28_parts_order.md` | Parts order for all stages, with how each figure was checked |
| `docs/2026-12-31_board_routed_front.png`, `_back.png` | Routed board, 124 x 66 mm, back panel edge at the top |
| `kicad/` | KiCad project. The schematic is generated: edit `gen_schematic.py`, do not hand-edit the `.kicad_sch` |
| `firmware/` | Empty. pico-sdk + CMake planned |
| `docs/archive/2026-11-27_*` | Day-one notes. Superseded where they conflict with the 11-28 files |

## Regenerating the schematic

    cd kicad
    python3 gen_footprints.py               # custom footprints into spdif_delay.pretty/
    python3 gen_schematic.py spdif-delay-pico.kicad_sch
    kicad-cli sch export netlist -o out.net spdif-delay-pico.kicad_sch
    python3 check_netlist.py out.net        # must print "netlist OK"
    python3 check_footprints.py             # must print "footprints OK"
    kicad-cli sch export pdf -o ../docs/2026-12-31_one-box_schematic.pdf spdif-delay-pico.kicad_sch

The board is generated too: placement from `gen_pcb.py`, tracks from Freerouting
(`freerouting-cli` v2.6.0 on PATH, from github.com/freerouting/freerouting/releases).
`--router grid` uses the small built-in router in `route.py` instead, with a rougher result.
It needs KiCad's own Python. The DRC step also fills the ground zones and saves the board:

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
        gen_pcb.py spdif-delay-pico.kicad_pcb
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
        stitch_ground.py spdif-delay-pico.kicad_pcb     # GND vias so the pours are not dropped
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
        tie_ground.py spdif-delay-pico.kicad_pcb        # strengthens any weak GND pad KiCad reports
    kicad-cli pcb drc --refill-zones --save-board --severity-all --schematic-parity \
        -o drc.rpt spdif-delay-pico.kicad_pcb

## Checking a schematic's connections

`kicad/expected_nets.json` lists every net and its pins. `check_netlist.py` compares a netlist
against it, from any schematic in any folder. If a connection is meant to change, edit the list too.

## License

Copyright 2026 WyoLum.

This source describes Open Hardware and is licensed under the CERN-OHL-P v2.
You may redistribute and modify this source and make products using it under
the terms of the CERN-OHL-P v2 (https://ohwr.org/cern_ohl_p_v2.txt).

This source is distributed WITHOUT ANY EXPRESS OR IMPLIED WARRANTY, INCLUDING
OF MERCHANTABILITY, SATISFACTORY QUALITY AND FITNESS FOR A PARTICULAR PURPOSE.
Please see the CERN-OHL-P v2 for applicable conditions. The full text is in
`LICENSE`.
