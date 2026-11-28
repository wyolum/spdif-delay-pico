# spdif-delay-pico

One box that lets a Yamaha ATS-1090 soundbar and a pair of passive Bose speakers play together.
The soundbar's processing makes it about 17 ms late, so the box delays the Bose path to match.

**Start here:** `docs/2026-11-28_handoff.md` (state, decisions, next step).

## What the box is

    TV optical in --> receiver --+--> buffer --> transmitter --> soundbar (undelayed, bit-exact)
                                 |
                                 +--> Pico 2 W (decode, ring-buffer delay, volume) --> I2S DAC --> amp --> Bose
                                        ^   ^
                                      mic   OLED + knob          one 12 V supply for everything

- Outside: optical in, optical out, speaker terminals, 12 V jack. Front: OLED, knob, two buttons, mic.
- Two modes: **knob** (delay set by hand) and **active** (mic-driven: acquire the offset by
  cross-correlation against the known signal, then track it).
- Replaces the BlueRigger splitter and the DAC dongle, and houses the existing Lepy LP-2020A amp.

## Status (2026-11-28)

Design only. Schematic draft 0.4 passes a netlist check. No parts ordered, no firmware,
nothing bench tested, no PCB layout.

## Layout of this repo

| Path | Contents |
|---|---|
| `docs/2026-11-28_handoff.md` | Where things stand and what to do next |
| `docs/2026-11-28_board_plan.md` | Carrier-board concept, bring-up stages, pin assignments |
| `docs/2026-11-28_one-box_schematic.pdf` | Schematic draft 0.4 |
| `kicad/` | KiCad project. The schematic is generated: edit `gen_schematic.py`, do not hand-edit the `.kicad_sch` |
| `firmware/` | Empty. pico-sdk + CMake planned |
| `docs/2026-11-27_*` | Day-one notes. Superseded where they conflict with the 11-28 files |

## Regenerating the schematic

    cd kicad
    python3 gen_schematic.py spdif-delay-pico.kicad_sch
    kicad-cli sch export netlist -o out.net spdif-delay-pico.kicad_sch
    python3 check_netlist.py out.net        # must print "netlist OK"
    kicad-cli sch export pdf -o ../docs/2026-11-28_one-box_schematic.pdf spdif-delay-pico.kicad_sch
