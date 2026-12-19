# 13 — Research Gaps & Validation Test Plan (Dolphin / GameCube & Wii)

## 1. Explicitly Unverified Areas Requiring Further Investigation

Per strict REA methodology, the following low-level implementation details were **not** exhaustively audited line-by-line in this pass and must be verified before coding `Nitro.GCWii`:

1. **Paired Singles & PowerPC FPU Precision Edge Cases (`PowerPC/Jit64/Jit_Paired.cpp`, `Jit_FloatingPoint.cpp`):** Exact handling of `FRSP` single-precision rounding inside double-precision registers, denormals/NaN payloads, `GQR` quantized load/store scaling factors, and `FPSCR` exception flags.
2. **Exact TEV Combiner & Indirect Texture Math (`VideoCommon/PixelShaderGen.cpp`, `UberShaderPixel.cpp`):** Exact 10-bit signed fixed-point wrapping/clamping in TEV stages, Z-texture depth bias (`Z24` vs. `Z16` inverted depth precision), and EFB dual-source alpha blending quirks.
3. **Full PowerPC Hashed Page Table MMU (`PowerPC/MMU.cpp`):** Exact `TLB` miss exception flow, `DSI`/`ISI` interrupt vectors, and `dcbz_l` Locked Cache DMA timing required by MMU-heavy titles (*Rogue Squadron II/III*).
4. **Macronix DSP Instruction Set & `DSPAccelerator` Timing (`Core/DSP/`):** Exact 40-bit accumulator saturation/guard-bit rules, loop-stack semantics, and ADPCM predictor-table behavior needed for `DspLle`.
5. **Wii IOS Device Edge Cases (`Core/IOS/`):** Exact Bluetooth HCI packet framing for real/emulated Wiimote passthrough, MotionPlus calibration packets, and `ES` title-launching/IOS-reload state transitions.

---

## 2. Independent Verification & Test Plan for `Nitro.GCWii`

| Test Tier | Target Suite / Benchmark | Pass Criteria |
| :--- | :--- | :--- |
| **Tier 1: PowerPC & Paired Singles** | Open-source GameCube/Wii `hwtests` (CPU, Paired Singles, `GQR`, BAT/MMU) | 100% pass across interpreter and `PowerPcJit64` (with `FastmemBackpatcher` enabled) |
| **Tier 2: GX & Hybrid UberShaders** | `hwtests` (GX TEV, EFB peek/poke, Bounding Box, Indirect Textures) + devkitPro GX demos | Pixel-matched rendering on Vulkan and D3D12; zero frame spikes > 2 ms on cold shader cache |
| **Tier 3: Dual-Core FIFO & Timing** | `CoreTiming` 486/729 MHz drift test + Dual-Core `SyncGPUReason` stress suite | Exact `TIMER_RATIO = 12` accuracy; zero deadlocks or visual corruption between Single-Core and Dual-Core modes |
| **Tier 4: DSP Audio & Wii IOS** | AX/Zelda HLE audio tests + `DspLle` custom ucode test + `WII_IPC` `/dev/fs` & Wiimote input tests | Glitch-free 32/48 kHz audio; clean Wii NAND save read/write and Wiimote IR/accelerometer mapping |
| **Tier 5: Zero-Singleton Isolation** | Launch GameCube → Exit → Launch Wii → Exit → Launch PS3/PSP in Nitro Console | Zero leaked 4 GB virtual reservations, zero orphaned GPU/DSP threads, clean `GcWiiSession` destruction |

---

## 3. Sequential Queue Status

- `[x]` **1. DuckStation (PlayStation 1)** — Completed (`duckstation_rea.zip`)
- `[x]` **2. PCSX2 (PlayStation 2)** — Completed (`pcsx2_rea.zip`)
- `[x]` **3. RPCS3 (PlayStation 3)** — Completed (`rpcs3_rea.zip`)
- `[x]` **4. PPSSPP (PlayStation Portable)** — Completed (`ppsspp_rea.zip`)
- `[x]` **5. Dolphin (GameCube / Wii)** — **Completed** (`dolphin_rea.zip`)
- `[ ]` **6. xemu (Original Xbox)** — **Next in Queue** (`https://github.com/xemu-project/xemu.git`)
- `[ ]` **7. Xenia (Xbox 360)**
- `[ ]` **8. Lichii (Nintendo Switch / TBD)**
