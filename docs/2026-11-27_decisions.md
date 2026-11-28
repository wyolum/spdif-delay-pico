# Decisions and answered questions, 2026-11-27

> **Superseded in part (2026-11-28).** The project moved to a one-box design with an I2S DAC, a built-in
> splitter, a mic and the amp inside. See `2026-11-28_handoff.md` and `2026-11-28_board_plan.md`.

| Item | Answer | Source |
|---|---|---|
| Architecture | B, PIO-only breadboard first. A (Cirrus chips) is the fallback | Justin, 2026-11-27 |
| TV optical format | PCM (set in Oct 2026 to fix Prime / Apple TV silence) | Earlier chat |
| Soundbar | Yamaha ATS-1090, fed by optical. No delay or lip-sync setting in its manual | Earlier chat |
| Splitter | BlueRigger 1x2, active (powered) | Justin |
| DAC | Unbranded optical-to-3.5 mm dongle. Lock to PIO S/PDIF untested | Justin |
| TV-side fix | Not possible. One optical output, so a TV delay shifts both legs | Earlier chat |
| OLED module | Same part as Thallium: SH1106, 0x3C, 3.3 V, Adafruit_SH110X on Arduino | Justin + Thallium |
| Parts on hand | Pico 2 W and OLED modules, plenty | Justin |
| Delay stability | Assumed stable at about 17 ms. Not re-measured. Sound modes may differ; add presets if so | Open, non-blocking |

## Design requirements carried forward

- Delay presets: the soundbar's lag may differ per sound mode, so firmware stores several named
  delay values in flash (not one), selectable from the knob. Measurement per mode is deferred.

## Still to verify on the bench

1. DAC dongle locks to the Pico's S/PDIF output.
2. pico_audio_spdif works on real hardware (its own notes say untested).
3. RX + TX + OLED (and later Wi-Fi) coexist on PIO/DMA without glitches.
4. Tick test repeatability, and per sound mode.
