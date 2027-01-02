# Project plan, 2026-11-27

> **Superseded in part (2026-11-28).** The project moved to a one-box design with an I2S DAC, a built-in
> splitter, a mic and the amp inside. See `../2026-11-28_handoff.md` and `../2026-11-28_board_plan.md`.

## Goal

Delay the amplifier (Bose) feed so it lines up with the soundbar, which was
measured about 17 ms late. Adjustable from an encoder + OLED module, standalone.

## Architecture decision

Two candidates. Prototype B first; fall back to A only if B fails its gate.

**Decided 2026-11-27: B first.** Answers to the open questions are in `2026-11-27_decisions.md`.

**B. PIO-only (prototype first)**

    TOSLINK RX module -> Pico 2 W (PIO S/PDIF decode -> ring buffer -> PIO S/PDIF encode) -> TOSLINK TX module -> DAC

- Parts: Pico 2 W, TOSLINK RX module (DLR1160 class), TOSLINK TX module, OLED/encoder module. Breadboard, no PCB.
- Libraries: elehobica/pico_spdif_rx (receive), pico-extras pico_audio_spdif (transmit). pico-sdk + CMake, not Arduino-Pico.
- Clock: output runs on the Pico clock, so firmware must track the input rate
  (servo the output divider on buffer fill). pico_spdif_rx's spdif_to_i2s sample does this for I2S out.
- Risks: pico_audio_spdif is documented as untested on real hardware; RX + TX + Wi-Fi sharing PIO/DMA is unproven.

**A. Dedicated chips (fallback)**

    TOSLINK RX -> CS8416 -> Pico 2 W (I2S slave, in and out on the SAME clocks) -> CS8406 -> TOSLINK TX

- CS8416 is clock master. Its OSCLK/OLRCK feed the Pico and the CS8406; RMCK feeds CS8406 OMCK.
  One clock domain, so zero drift and the delay is an exact integer number of frames.
- Costs: PCB, fine-pitch parts, datasheet verification (DS578F3, DS580F6) still outstanding.
- Note: in this scheme the Pico needs no TX clock pins (GP14/GP15 in the pin map go away).

## Delay math

- Frame period at 48 kHz: 1/48000 = 20.83 us. 17 ms = 816 frames.
- Buffer length N = round(fs * (T_target - T_chain)), where T_chain is the box's own latency (measure it).
- Store the setting in microseconds, convert with the detected fs, so 44.1 kHz sources stay aligned.
- Precision target: +/- 0.5 ms. 1 ms of sound is 34 cm of path difference, and moving the listener's
  head 34 cm changes that difference by anywhere from 0 to about 2 ms depending on direction,
  so sample-level alignment is not acoustically meaningful. UI steps: 0.1 ms fine, 1 ms coarse.
- Memory: 100 ms max at 96 kHz stereo 32-bit = 9600 * 8 = 76.8 kB. Fits in 520 kB RAM.

## Phases and exit gates

0. **Free checks (no parts).**
   - TV optical output set to PCM stereo.
   - How the soundbar is fed (optical via splitter, or HDMI ARC), and whether the TV has a per-output audio delay.
   - Repeat the tick measurement 3 times and in each soundbar sound mode.
   - Gate: delay is stable to within about 1 ms per mode. If it is not, the box needs per-mode presets.
1. **Breadboard passthrough (B).** RX -> TX with a fixed small buffer.
   - Gate: 1 hour of music through the DAC, no dropouts or clicks, lock indicator steady.
2. **Delay + measurement.** Ring buffer with adjustable N; measure T_chain with the tick method.
   - Gate: measured soundbar-vs-amp offset under 0.5 ms, and both together sound right to Justin and Amy.
3. **UI.** Encoder sets delay, OLED shows ms / fs / lock, value stored in flash, mute on non-PCM or loss of lock.
4. **Decide the build.** If B passed: perfboard or a simple carrier PCB. If B failed on clocking: architecture A in KiCad.
5. **Optional.** Wi-Fi page for delay, digital volume, 3D-printed enclosure.

## Open questions

- Soundbar connection type (decides whether a TV setting already solves this).
- Does the DAC lock cleanly to a PIO-generated S/PDIF stream?
- OLED controller on the module: SH1106 or SSD1306.
