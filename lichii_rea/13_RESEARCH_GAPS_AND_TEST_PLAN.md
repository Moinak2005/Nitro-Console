# 13 — Research Gaps, Validation Plan & Final 8-Repo Completion Summary (Lichii / Nintendo Switch)

## 1. Explicitly Unverified Areas Requiring Further Investigation

Per strict REA methodology, the following low-level implementation details were **not** exhaustively audited line-by-line in this pass and must be verified before coding `Nitro.Switch`:

1. **Exact Maxwell SASS Instruction Encoding & Control Words (`shader_recompiler/frontend/`):** Exact 64-bit SASS opcode decoding, dual-issue/wait-barrier scheduling control words, warp shuffle (`SHFL`) semantics, and bindless `nvn_storage_descriptor.h` layout.
2. **Tegra Block-Linear (GOB) 2D/3D Tiling Math (`video_core/textures/`, `pte_kind.h`):** Exact GOB block-height/block-depth pitch formulas and mipmap tail packing across ASTC, BCn, and depth-stencil formats.
3. **MME Macro Bytecode & Turing Extensions (`video_core/macro.cpp`, `macro_turing_jit.h`):** Exact register-method emission, delay slots, and RAM-parameter fetch behavior in NVIDIA's MME macro processor.
4. **Horizon OS CMIF / `nvdrv` IOCTL Binary Contracts (`core/hle/service/`):** Exact binary struct layouts for `nvhost-ctrl`, `nvhost-as-gpu`, `nvmap`, and `AudioRenderer` revision 1–12 command lists.
5. **Switch 2 / NX2 Experimental Extensions (`NX2_NOTES.md`, `nx2_*.h`, 6-Core Support):** Lichii includes experimental NX2 work (`NUM_CPU_CORES = 6`, `gpu_split.h`, `nx2_fast_draw.h`); Nitro Console should target verified Switch 1 (Tegra X1) hardware first and treat NX2 extensions as separate future research.

---

## 2. Independent Verification & Test Plan for `Nitro.Switch`

| Test Tier | Target Suite / Benchmark | Pass Criteria |
| :--- | :--- | :--- |
| **Tier 1: ARMv8-A & Exclusive Monitor** | Open-source AArch64/NEON instruction tests + 4/6-core `LDXR`/`STXR` stress suite | 100% pass on `Nitro.Jit.HIR` (or 0BSD Dynarmic) with `AotPrecompiler` enabled |
| **Tier 2: Horizon OS SVCs & CMIF** | `libnx` homebrew test suite (`svc`, `KAddressArbiter`, `RomFS`, `HID`, `VI`) | Exact Horizon `Result` codes, zero futex deadlocks, clean 19.2 MHz `CNTPCT_EL0` pacing |
| **Tier 3: Maxwell GPU & SPIR-V Recompiler** | `deko3d` / `libnx` open-source Maxwell 3D, Compute, and ASTC/GOB demos | Pixel-accurate Vulkan rendering, verified `global_memory_to_storage_buffer_pass`, zero GLSL-compile stutter |
| **Tier 4: ADSP Audio & Opus** | `libnx` `audren` + `libopus` playback tests | Glitch-free 48 kHz audio at exact 5 ms (240-sample) cadence |
| **Tier 5: 8-Console Session Isolation** | Sequentially boot & exit Switch → PS3 → Xbox 360 → Xbox → GC/Wii → PSP → PS2 → PS1 inside Nitro Console | Zero leaked virtual address reservations (including 512 GB sparse arena), zero orphaned worker threads, clean `IConsoleCore` unload |

---

## 3. Final Sequential Queue Completion Status (8 / 8 Complete)

- `[x]` **1. DuckStation (PlayStation 1)** — Completed (`duckstation_rea.zip`)
- `[x]` **2. PCSX2 (PlayStation 2)** — Completed (`pcsx2_rea.zip`)
- `[x]` **3. RPCS3 (PlayStation 3)** — Completed (`rpcs3_rea.zip`)
- `[x]` **4. PPSSPP (PlayStation Portable)** — Completed (`ppsspp_rea.zip`)
- `[x]` **5. Dolphin (GameCube / Wii)** — Completed (`dolphin_rea.zip`)
- `[x]` **6. xemu (Original Xbox)** — Completed (`xemu_rea.zip`)
- `[x]` **7. Xenia (Xbox 360)** — Completed (`xenia_rea.zip`)
- `[x]` **8. Lichii (Nintendo Switch)** — **Completed** (`lichii_rea.zip`)

**All 8 repositories (104 technical architecture documents total) are now complete.**
