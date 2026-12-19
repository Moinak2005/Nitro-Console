# 13 — Research Gaps & Validation Test Plan (PPSSPP / PlayStation Portable)

## 1. Explicitly Unverified Areas Requiring Further Investigation

Per strict REA methodology, the following low-level areas were **not** exhaustively audited line-by-line in this pass and must be verified before implementing `Nitro.PSP`:

1. **Exact VFPU Precision & Edge Cases (`Core/MIPS/InterpreterVFPU.cpp`, `MIPSVFPUUtils.cpp`):** Exact handling of PSP VFPU NaN/Inf propagation, `vrot`/`vsin`/`vcos` trigonometric precision, random-number generator (`vrndi`/`vrndf1`/`vrndf2`) seeding, and `vcmovt`/`vcmovf` condition codes (`VFPU_CTRL_CC`).
2. **GE Rasterization & Blend Quirks (`GPU/Common/FragmentShaderGenerator.cpp`, `GPUStateUtils.cpp`):** Exact hardware behavior of `GE_BLENDMODE_ABSDIFF`, dual-source alpha blending, 16-bit vs. 24-bit color-test bit-masking, scissor/viewport guard-band clipping, and `ReinterpretFramebuffer` pixel-format aliasing.
3. **Exact `sceKernelThread` Preemption & Callback Timing (`Core/HLE/sceKernelThread.cpp`):** Exact priority-tie round-robin behavior, interrupt-disabled deferral (`sceKernelCpuSuspendIntr`), and when `sceKernelCheckCallback` fires during wait-queue wakes.
4. **ATRAC3 / ATRAC3+ & `sceMpeg` Ring-Buffer Framing (`Core/HLE/AtracCtx2.cpp`, `Core/HLE/sceMpeg.cpp`):** Exact byte/sample framing expected by games using `sceAtracGetNextDecodePosition` and `sceMpegAvcDecode` ring buffers (especially looped BGM and multi-stream cutscenes).
5. **HDRemaster & PSP-2000+ Memory Partition Layouts (`Core/HDRemaster.cpp`, `Core/HLE/sceKernelMemory.cpp`):** Exact partition IDs (`1`–`6`) and user-memory expansion rules for Slim-only and PSP Remaster titles.

---

## 2. Independent Verification & Test Plan for `Nitro.PSP`

| Test Tier | Target Suite / Benchmark | Pass Criteria |
| :--- | :--- | :--- |
| **Tier 1: CPU & VFPU Correctness** | `pspautotests` (`cpu/alu`, `cpu/fpu`, `cpu/vfpu`, `cpu/icache`) | 100% pass across Allegrex interpreter, `Nitro.Jit.IR` interpreter, and x64 IR JIT (including all `vpfxs`/`vpfxt`/`vpfxd` combinations) |
| **Tier 2: HLE Kernel & Timing** | `pspautotests` (`threads/*`, `sysmem/*`, `io/*`, `power/*`, `rtc/*`) | Exact return codes, wait-queue ordering, and zero audio/VBlank drift across 190/222/333 MHz dynamic clock changes |
| **Tier 3: GE Graphics & VertexJit** | `pspautotests` (`gpu/*`, `display/*`) + PSPSDK 3D/spline/skinning/CLUT demos | Pixel-matched rendering on Vulkan and D3D12; verified `VertexJit` parity against reference software decoder |
| **Tier 4: Audio & Rewind** | `pspautotests` (`audio/*`, `sas/*`) + 60-second live rewind stress test | Clean 32-voice VAG/ADSR mixing with zero clicks; bit-exact state restoration after rapid rewind/resume |
| **Tier 5: Session Isolation** | Launch PSP → Exit → Launch PS1/PS2/PS3 → Relaunch PSP in Nitro Console | Zero leaked memory, zero leftover `BlockShadow` mappings, clean `IConsoleCore` unload |

---

## 3. Sequential Queue Status

- `[x]` **1. DuckStation (PlayStation 1)** — Completed (`duckstation_rea.zip`)
- `[x]` **2. PCSX2 (PlayStation 2)** — Completed (`pcsx2_rea.zip`)
- `[x]` **3. RPCS3 (PlayStation 3)** — Completed (`rpcs3_rea.zip`)
- `[x]` **4. PPSSPP (PlayStation Portable)** — **Completed** (`ppsspp_rea.zip`)
- `[ ]` **5. Dolphin (GameCube / Wii)** — **Next in Queue** (`https://github.com/dolphin-emu/dolphin.git`)
- `[ ]` **6. xemu (Original Xbox)**
- `[ ]` **7. Xenia (Xbox 360)**
- `[ ]` **8. Lichii (Nintendo Switch / TBD)**
