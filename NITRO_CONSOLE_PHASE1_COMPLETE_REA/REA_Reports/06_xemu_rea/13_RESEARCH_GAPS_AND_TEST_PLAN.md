# 13 — Research Gaps & Validation Test Plan (xemu / Original Xbox)

## 1. Explicitly Unverified Areas Requiring Further Investigation

Per strict REA methodology, the following low-level implementation details were **not** exhaustively audited line-by-line in this pass and must be verified before coding `Nitro.Xbox`:

1. **Exact NV2A Kelvin 3D Method Register Quirks (`hw/xbox/nv2a/pgraph/pgraph.c`, `methods.h.inc`):** Exact handling of NV2A clipping/viewport guard bands, `Z24S8` vs. `Z16` float/fixed depth precision, shadow-map depth-compare modes, and `PFB` tile pitch/alignment rules.
2. **NV2A Register Combiner & VSH Edge Cases (`pgraph/glsl/psh.c`, `vsh-prog.c`):** Exact clamping/biasing (`_bx2`, `_bias`) across 8 combiner stages, `LIT`/`LOG`/`EXP` precision in 128-bit VSH microcode, and clip-plane / fog-coordinate conventions.
3. **MCPX APU Voice Processor & DSP56300 Timing (`hw/xbox/mcpx/apu/vp/vp.c`, `dsp/dsp_dma.c`):** Exact Xbox ADPCM predictor step tables, HRTF impulse-response coefficients, and DSP56300 DMA ring-buffer handshaking with `GP`/`EP` scratch memory.
4. **SMBus Video Encoder & SMC Handshake Sequences (`smbus_xbox_smc.c`, `smbus_cx25871.c`):** Exact SMBus register sequences checked by retail Xbox BIOSes during cold boot (tray state, AV-pack ID, SMC challenge/watchdog).
5. **WHPX Real-Mode / Protected-Mode Transition Quirks:** Exact segment-descriptor initialization at `0xFFFFFFF0` reset under Windows `WHvSetVirtualProcessorRegisters` (especially big-real-mode flat segments used by the 512 B MCPX Boot ROM).

---

## 2. Independent Verification & Test Plan for `Nitro.Xbox`

| Test Tier | Target Suite / Benchmark | Pass Criteria |
| :--- | :--- | :--- |
| **Tier 1: WHPX & Chipset Boot** | Open-source **Cromwell** BIOS + `nxdk` hardware test suite | Cold-boot from `0xFFFFFFF0` through PCI/SMBus/IDE/PIC/PIT/RTC initialization with zero unexpected WHPX exits |
| **Tier 2: NV2A `PFIFO` & Shaders** | `nv2a-trace` / `nxdk` 3D & Register Combiner test `.xbe`s | Pixel-accurate rendering of VSH programmable shaders, 8-stage Register Combiners, morton-swizzled textures, and `QUADS` on Vulkan/D3D12 |
| **Tier 3: MCPX APU & DSP56300** | `nxdk` DirectSound / ADPCM / DSP56300 microcode tests | Clean 48 kHz stereo/5.1 output; verified DSP56300 JIT parity against reference DSP56300 interpreter |
| **Tier 4: Storage & Peripherals** | FATX read/write stress test + `.xiso` streaming + USB `XID` gamepad test | Zero FATX corruption across reboots; full analog face button/trigger & rumble fidelity |
| **Tier 5: Session Isolation** | Launch Original Xbox → Exit → Launch PS3/GCWii/PSP → Relaunch Original Xbox | Clean `WHvDeletePartition`, zero leaked 64 MB UMA buffers, zero orphaned NV2A/APU threads |

---

## 3. Sequential Queue Status

- `[x]` **1. DuckStation (PlayStation 1)** — Completed (`duckstation_rea.zip`)
- `[x]` **2. PCSX2 (PlayStation 2)** — Completed (`pcsx2_rea.zip`)
- `[x]` **3. RPCS3 (PlayStation 3)** — Completed (`rpcs3_rea.zip`)
- `[x]` **4. PPSSPP (PlayStation Portable)** — Completed (`ppsspp_rea.zip`)
- `[x]` **5. Dolphin (GameCube / Wii)** — Completed (`dolphin_rea.zip`)
- `[x]` **6. xemu (Original Xbox)** — **Completed** (`xemu_rea.zip`)
- `[ ]` **7. Xenia (Xbox 360)** — **Next in Queue** (`https://github.com/xenia-project/xenia.git`)
- `[ ]` **8. Lichii (Nintendo Switch / TBD)**
