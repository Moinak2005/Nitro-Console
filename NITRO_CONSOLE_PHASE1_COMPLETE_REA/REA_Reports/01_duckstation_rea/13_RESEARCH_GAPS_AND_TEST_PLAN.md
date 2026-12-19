# 13 — Research Gaps, Hardware Edge Cases & Validation Test Plan

**Research Subject:** DuckStation (`db9e9802afde5bc69f81d604e4974e4b25055d81`)  
**Scope:** Confirmed findings vs. areas requiring deeper verification, observed hardware compatibility quirks, validation test plan for Nitro Console's `Nitro.PS1` core, and next-emulator research queue.

---

## 1. Research Gaps Requiring Deeper Source-Level Verification

While this REA verified all top-level architectures, data structures, registers, timing constants, execution flows, and licensing across DuckStation's `src/core/` and `src/util/`, the following low-level implementation details were not exhaustively line-traced and should be verified against official PS1 hardware documentation (`psx-spx`) and test ROMs prior to coding each Nitro Console module:

1. **Exact GTE Fixed-Point Saturation & `FLAG` Bit Edge Cases (`src/core/gte.cpp`):** Exact intermediate bit-widths (44-bit MAC0–MAC3 overflow detection, `lm` flag clamping, `UNR` division table lookup, and `sf` shift rounding) must be verified against PS1 hardware tests (`psxtest_gte`).
2. **Exact SPU ADSR Envelope & Reverb Tap Equations (`src/core/spu.cpp`):** Exact exponential/linear step rates for Attack/Decay/Sustain/Release, pitch modulation clamping, noise LFSR polynomial, and 22.05 kHz reverb FIR filter coefficients require verification against hardware recordings.
3. **CD-ROM Command State Transitions & Error Codes (`src/core/cdrom.cpp`):** Exact `INT1`/`INT2`/`INT3`/`INT5` sequencing for edge-case commands (`GetlocP`, `SeekP`, `ReadTOC`, `Setfilter`, `Test` sub-functions, and LibCrypt SubQ magic-word protection).
4. **GPU Hardware Rasterization Edge Rules (`src/core/gpu_sw_rasterizer.inl` & `gpu_hw.cpp`):** Exact top-left fill convention, line drawing algorithm (Bresenham vs. DDA), UV texcoord wrapping/clamping with `GP0(E2h)` Texture Window masks, and interlaced 480i field-skipping behavior (`GPUSTATReg::SkipDrawingToActiveField`).
5. **DMA Chopping & Priority Arbitration (`src/core/dma.cpp`):** Exact interleaving when multiple DMA channels are simultaneously active with chopping enabled (`CHCR.chopping_enable`) and differing `DPCR` priorities.
6. **Per-Game Compatibility Traits (`src/core/game_database.cpp` & `data/resources/gamedb.yaml`):** Surveying the full game database to identify which PS1 titles require strict I-Cache timing, disabled fastmem, exact CD-ROM read speed, or specific GPU readback rules.

---

## 2. Confirmed Hardware Compatibility Quirks Discovered in Source Code

During source inspection, several real-world game compatibility constraints were directly confirmed in DuckStation's source comments:
- **SPU DMA Transfer Pacing (`src/core/spu.cpp:80-85`):** `TRANSFER_TICKS_PER_HALFWORD = 32` (24 transfer slots per 768-cycle sample). *Disney's Hercules* starts a second SPU capture-buffer read without waiting for the first; if the first transfer completes instantaneously, lip-sync breaks.
- **Timer 0 Late-IRQ Compensation (`src/core/timers.h:36-39`):** Because JIT basic blocks overshoot exact cycle boundaries slightly, `Timers::CompensateForLateIRQ()` holds Timer 0 up to 255 ticks so games reading Timer 0 inside an HBlank ISR see the expected scanline position.
- **Timer Target-Reset Hold (`src/core/timers.cpp:30-32`):** On Sysclk, a timer reads as `target` on the matching cycle and then holds at `0` for `TARGET_RESET_DELAY = 2` ticks.
- **PGXP MVMVA Matrix Selectivity (`src/core/cpu_pgxp.h:53-60`):** Only light/color matrices (`matrix == 1 || matrix == 2`) should be tracked with PGXP precision; tracking the rotation matrix breaks games that rely on integer truncation in `libgte` (`Racingroovy VS` sky positioning, *The Land Before Time* text).
- **PGXP Bitwise Depth Averaging (`src/core/cpu_pgxp.h:25-27`):** Averaging packed Z depths during bitwise halfword packing is required for screen-space subdivision in *Ape Escape*.

---

## 3. Nitro Console (`Nitro.PS1`) Validation & Compatibility Test Plan

Before advancing `Nitro.PS1` to production, Nitro Console should build a headless C++ test runner (analogous to DuckStation's `src/core-tests/` and `src/duckstation-regtest/`) executing the following verification suites:

| Test Tier | Test Suite / Method | Verification Target | Pass Criteria |
| :--- | :--- | :--- | :--- |
| **Tier 1: Unit Tests** | Clean-room C++ unit tests (GoogleTest) | MIPS-I ALU/branch/load-delay, COP0 exceptions, GTE saturation/UNR, Bus mirroring, `EventScheduler` ordering, `StateSerializer` round-trip | 100% deterministic pass on every commit. |
| **Tier 2: CPU & GTE Hardware Tests** | `psxtest_cpu`, `psxtest_gte`, `psxtest_cpx`, `Amidog` CPU/GTE tests | Exact instruction semantics, load/branch delay slots, overflow exceptions, GTE `FLAG` register bits | Interpreter and x64 JIT produce **identical** register/memory traces and 100% test pass. |
| **Tier 3: GPU & Timing Tests** | `psxtest_gpu`, `psx-tests` (VRAM, timers, DMA, SPU, CD-ROM, MDEC) | Exact 16-bit VRAM pixel output, mask bit, dithering, semi-transparency, timer gating, IRQ timing | `Ps1SwRenderer` matches hardware reference checksums; `Ps1HwRenderer` at 1× scale matches `Ps1SwRenderer` within defined tolerance. |
| **Tier 4: BIOS & Commercial Smoke Suite** | Legitimate retail BIOS cold boot + representative commercial titles (2D sprites, 3D GTE, FMV/MDEC, XA/CD-DA audio, dual-disc swap, memory card save/load, *Disney's Hercules* SPU timing) | End-to-end boot, audio/video sync, save states, JIT vs. interpreter equivalence, zero memory leaks on session destroy | Zero crashes, deterministic frame hashes, clean shutdown returning all host RAM/VRAM to Nitro Console. |

---

## 4. Next Research Queue (Sequential Execution per Section 11)

With **PlayStation 1 (DuckStation)** REA complete, the recommended sequential order for the remaining repositories in Nitro Console's research program is:
1. **PCSX2** (`https://github.com/PCSX2/pcsx2.git`) — PlayStation 2 (builds directly on MIPS/DMA/GS concepts while introducing dual VUs, 128-bit EE, IOP co-processor, and modern GS hardware rendering).
2. **PPSSPP** (`https://github.com/hrydgard/ppsspp.git`) — PlayStation Portable (MIPS Allegrex + VFPU + GE + HLE OS kernel).
3. **Dolphin** (`https://github.com/dolphin-emu/dolphin.git`) — GameCube / Wii (PowerPC Gekko/Broadway + Flipper/Hollywood TEV GPU + DSP).
4. **xemu** (`https://github.com/xemu-project/xemu.git`) — Original Xbox (x86 + NV2A GPU + MCPX audio).
5. **Xenia** (`https://github.com/xenia-project/xenia.git`) — Xbox 360 (Tri-core PowerPC Xenon + Xenos unified-shader GPU).
6. **RPCS3** (`https://github.com/RPCS3/rpcs3.git`) — PlayStation 3 (Cell PPU + 6 SPUs + RSX GPU + HLE Lv2 kernel).
7. **Lichii** (`https://github.com/zortos293/Lichii.git`) — Target architecture to be verified on clone (likely Nintendo Switch / ARM64 + Maxwell GPU + Horizon OS HLE).
