# Claude Code handoff prompt, 2026-11-28

> Kept for history. The "State" and "Do these first" sections describe 2026-11-28, before the board was
> laid out. For the current state read `2026-11-28_handoff.md`.

You are picking up the spdif-delay-pico project in `~/code/spdif-delay-pico`
(GitHub: wyolum/spdif-delay-pico, public, branch main). It was designed over two days in a
chat session that could not run this Mac's tools. You can. You have no memory of that session;
everything you need is in the repo.

## Read first, in this order

1. `README.md`
2. `docs/2026-11-28_handoff.md` (measurement, decisions, open questions, risks, unverified items, parts list)
3. `docs/2026-11-28_board_plan.md` (carrier-board concept, bring-up stages, pin assignments)
4. `docs/2026-12-31_one-box_schematic.pdf` (schematic draft 0.11)

The `docs/archive/2026-11-27_*` files are day-one notes for an abandoned two-box design. Where they
conflict with the 11-28 files, the 11-28 files win.

## What the project is

SyncUp is one box that lets a Yamaha ATS-1090 soundbar and passive Bose speakers play together from a TV's
optical output. The soundbar is about 17 ms late, so SyncUp delays the Bose path: optical in,
bit-exact optical copy out to the soundbar, and a Pico 2 W that decodes S/PDIF, delays it in a
ring buffer, and plays it through an I2S DAC into the existing Lepy LP-2020A amp. A mic enables an
"active" mode (acquire the offset by cross-correlation against the known signal, then track);
"knob" mode sets the delay by hand. The box's own
latency has a 5 ms target (set 2026-12-26) and must stay under about 17 ms.

## State

Design only. No parts ordered, no firmware, nothing bench tested, no PCB layout.
One commit on main (f98d310).

## Do these first, in order. Stop and report after each.

1. **Confirm you are on the Mac.** Run `kicad-cli --version`. Expect 10.x. If the command is
   missing or reports something else, say so and stop.
2. **Run KiCad 10's own checks on the schematic.** It was generated and validated only with
   KiCad 7.0.11 (netlist export). Run the electrical rules check
   (`kicad-cli sch erc kicad/spdif-delay-pico.kicad_sch`) and report every violation.
   Do not fix anything yet. Expect noise from the generic box symbols (all pins are passive,
   power nets are global labels with no power flags); separate that from real errors.
3. **Add a license.** The repo is public with none. Ask Justin which license WyoLum uses for
   open hardware before adding one. Do not pick one yourself.
4. **Resolve the unverified hardware facts** listed in the handoff note:
   - Choose exact DAC (PCM5102A) and I2S MEMS mic breakout boards from a named vendor with a
     published pinout. Propose options; Justin decides.
   - Get the Cliff FCR684205R and FCR684205T datasheets. The receiver is 1 VOUT, 2 GND, 3 VCC.
     The transmitter's pin numbers on the schematic are a guess.
   - Check the I2S pin order that pico-extras `pico_audio_i2s` expects against GP16 (data),
     GP17 (bit clock), GP18 (word clock).
   - Check live stock and prices for the parts list. None were checked.
5. **Update the schematic** with the verified pin numbers, then produce the single parts order
   (Justin wants parts for all stages bought at once).
6. **Assign footprints and lay out the carrier board** per the board plan. Two-layer, all
   through-hole, every active part socketed. Run ERC and DRC in KiCad 10 before any board order.
   The Pololu #5267 footprint must be checked against a physical module (pad order EN, VIN, GND,
   VOUT). Still open: where the amp sits relative to the board in the enclosure. Ask.
7. **Firmware stage 1** in `firmware/`: pico-sdk + CMake project for the Pico 2 W using
   elehobica/pico_spdif_rx. Lock to the TV's S/PDIF on GP15 and report lock state and sample rate
   over UART (GP0/GP1). This library was read about, never run. Treat its behavior as unproven.

## Rules for the schematic

- The schematic is generated. Edit `kicad/gen_schematic.py`, never the `.kicad_sch` by hand.
- After every change, from `kicad/`:

      python3 gen_schematic.py spdif-delay-pico.kicad_sch
      kicad-cli sch export netlist -o out.net spdif-delay-pico.kicad_sch
      python3 check_netlist.py out.net        # must print "netlist OK"
      kicad-cli sch export pdf -o ../docs/<date>_one-box_schematic.pdf spdif-delay-pico.kicad_sch

- `check_netlist.py` was written against KiCad 7's netlist format. If KiCad 10's export differs,
  fix the checker; do not skip the check.
- KiCad 10 will convert the file format on first save. That is expected. Keep the generator as
  the source of truth and regenerate rather than editing the converted file.
- Signals are drawn as wires with net labels; power and ground use global labels. Justin is a
  visual learner and reads the PDF, so keep the drawing legible: no label-only connections for
  signals, no overlapping text.

## Decisions already made. Do not reopen without a reason.

One box with the amp inside; Pico 2 W decoding S/PDIF in PIO (no Cirrus receiver chips); the
legacy OLED_Encoder module on GP4 to GP10; Pololu #5267 for 5 V; built-in splitter using an
SN74AHC125N (channel 1 passes the TV's signal; the other channels are spare, on J10);
DAC powered from VSYS so it runs on USB power; a carrier PCB brought up in the stages listed in
the board plan; BlueRigger splitter used only until the built-in one is proven.

## Still undecided. Ask, do not assume.

Wi-Fi in version 1 (recommendation: no). IR receiver for following the soundbar's volume remote
(optional footprint is on the schematic). Active mode on demand or always tracking.

## Stretch goal, dropped 2026-12-12

Delay on the optical (soundbar) feed was a stretch goal. Justin dropped it. The hardware hook
(buffer channel 2 on GP12 and GP13) was removed in schematic draft 0.8.

## How Justin works

- Concise, architecture first. No em-dashes, no filler. Include the math when it matters.
- Push back directly when something is wrong.
- One small step at a time. Report and wait before moving on.
- Code must never fail silently: fail loudly naming what is missing, and summarize anything skipped.
- New document filenames start with the date: `yyyy-mm-dd_name.ext`.
- Python environments use conda (miniforge).
- Dot plots, not bar charts.
- Zero-based, half-open ranges `[a, b)` in math and code.
- Commit or push only when he asks.
- Never state a part's pinout, price, stock, or a library's behavior as fact unless you checked
  it in this session. The previous session's unverified claims are listed in the handoff note
  precisely because several early ones turned out wrong.

## Do not publish

The repo is public. Keep out: anything from other project repositories (refer to reused parts
only as "legacy"), and any personal paths or contact details.
