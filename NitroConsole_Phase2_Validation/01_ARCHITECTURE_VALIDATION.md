# 01 — Phase 2 Architecture Validation Report (Nitro Console)

**Scope:** Formal engineering validation of Phase 1 (104 REA reports across 8 repositories + initial Master Technical Blueprint) prior to implementation.
**Rule:** Every claim is strictly separated into: **(1) Verified Repository Fact**, **(2) Adaptable Architectural Pattern**, or **(3) Untested Nitro Engineering Proposal**, tagged with one of five mandatory feasibility classifications:
- `VERIFIED` — Directly supported by inspected source code or authoritative hardware documentation.
- `ADAPTABLE` — Architectural pattern can be independently adapted into `NitroCore` or a console profile.
- `NEW_IMPLEMENTATION` — Must be designed and implemented specifically for Nitro Console.
- `UNPROVEN` — Requires dedicated experiments, benchmarks, or hardware testing before commitment.
- `NOT_RECOMMENDED` — Technically unsuitable, overly rigid, or unjustified for Nitro Console.

---

## 1. Repository-Level Validation Audit (8 / 8 Commits Confirmed)

| # | Repository | Verified Commit | Phase 1 Assessment | Required Phase 2 Correction |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **DuckStation** (PS1) | `db9e9802afde5bc69f81d604e4974e4b25055d81` | Architecture broadly sound | Retain as clean-room PS1 reference; keep software renderer fallback explicit |
| 2 | **PCSX2** (PS2) | `65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b` | Architecture broadly sound | Separate GS software/accuracy fallback and EE/VU0/VU1 non-IEEE-754 quirks from shared core |
| 3 | **RPCS3** (PS3) | `ffbb3493f8d33e1fbabec40182d5292a3cdc69ef` | Architecture broadly sound | Decouple PPU and 6× SPU execution pipelines; do not conflate LLVM AOT with shared HIR |
| 4 | **PPSSPP** (PSP) | `50d1ddced94712bf6d2819c9be2a027bdb86a6c2` | Architecture broadly sound | Distinguish zero-BIOS boot from optional firmware assets (e.g., fonts/codecs) |
| 5 | **Dolphin** (GC/Wii) | `2a1bcd932f370a4f315ea4599426a4bc6c4a5661` | Some claims overstated | Do not assume Hybrid UberShaders or BAT dual-view arenas fit every console unchanged |
| 6 | **xemu** (Original Xbox) | `fdffc507c77e8bb41431798aef0e628ce23bfa1f` | **Important correction required** | Correct `WHPX` vs. `MSHV` conflation; evaluate x86 interpreter vs. JIT vs. virtualization objectively |
| 7 | **Xenia** (Xbox 360) | `95a5c3ee250f80c3b9d139658649d9ffb6db3eec` | Technical details need refinement | Treat direct binary DXBC/SPIR-V and ROV EDRAM as capability-gated strategies, not universal defaults |
| 8 | **Lichii** (Switch / NX2) | `2dada099e81b03c0686a6c0da1da1135a43d3d1b` | **Switch 1 / Switch 2 separation required** | Split `Nitro.Switch` (Tegra X1, cores 0–3) from experimental `Nitro.Switch2` (cores 0–5, TU104/GA10x MME) |

---

## 2. Six Mandatory Phase 1 Corrections (A–F)

### Correction A — xemu: WHPX Build-Path and Nitro Feasibility (`UNPROVEN`)
- **Phase 1 Error:** Repeatedly presented Windows Hypervisor Platform (`WHPX`) as xemu's validated primary Windows backend delivering near-native Xbox performance with minimal overhead.
- **Verified Source Reality:** The pinned xemu commit has a conditional QEMU WHPX implementation under `target/i386/whpx/` (`whpx-all.c`, `whpx-accel-ops.c`, and its Meson rules). `accel/meson.build` also includes `mshv`, but that file is not the complete location for architecture-specific accelerator backends. WHPX is enabled only when the Windows x86-64 configuration and required headers are available. This proves upstream implementation presence, not Nitro compatibility or performance.
- **Phase 2 Resolution:** Keep WHPX as a real candidate, not a presumed solution. Require a formal comparison of x86 Interpreter, x86 Dynamic Recompiler, WHPX, and MSHV against Xbox's Ring-0 execution model, MMIO/PIO trap frequency, UMA dirty-page tracking, reset-vector behavior, host prerequisites, deterministic debugging, and measured frame time.

### Correction B — Lichii: Switch 1 vs. Switch 2 Hardware Separation (`VERIFIED` Correction)
- **Phase 1 Error:** Treated Lichii's 6-core CPU setup and `macro_turing_jit.h` as part of standard Nintendo Switch 1 (Tegra X1) emulation.
- **Verified Source Reality:**
  - `src/core/hardware_properties.h` sets `NUM_CPU_CORES = 6` for the emulated setup and comments that Switch 1 applications use cores `0..3` while Switch 2 applications may request `0..5`. Do not describe the global constant as a four-core build.
  - `src/video_core/macro_turing_jit.h` explicitly documents: *"x86-64 code for the TU104/GA10x MME"* (Switch 2 / Turing-Ampere architecture, **not** Switch 1 Tegra X1 Maxwell).
- **Phase 2 Resolution:** Split strictly into:
  - **`Nitro.Switch`** — Original Tegra X1 hardware (4 Cortex-A57 cores `0..3`, Maxwell GM20B GPU, 4 GB LPDDR4).
  - **`Nitro.Switch2`** — Separate future experimental profile (excluded from initial implementation milestones).

### Correction C — Universal 128-Byte `ReservationTable` Too Restrictive (`NOT_RECOMMENDED` as Single Rigid Structure)
- **Phase 1 Error:** Proposed one fixed 128-byte `ReservationTable` across PS3 Cell, Xbox 360 Xenon, GameCube/Wii Gekko/Broadway, and Switch ARMv8-A.
- **Technical Reality:** Reservation granule size, spurious failure rules, cross-core invalidation, and `LDXR`/`STXR` exclusive-monitor semantics differ materially between Cell MFC (`GETLLAR`/`PUTLLC` + `SPU_EVENT_LR`), PowerPC (`lwarx`/`stwcx.`), and ARMv8-A (`LDXR`/`STXR`/`CLREX`).
- **Phase 2 Resolution:** Replace with a **configurable `Nitro.Sync::ExclusiveMonitorFramework`** (`NEW_IMPLEMENTATION`) where each architecture specifies its own granule size (4B–128B), invalidation policy, event callbacks, and fallback atomic strategy.

### Correction D — Universal CPU/JIT Pipeline Over-Unified (`NOT_RECOMMENDED` as Single Pipeline)
- **Phase 1 Error:** Implied a shared IR or shared PowerPC frontend could cover disparate processors with minimal changes, and blurred LLVM AOT with HIR in PS3.
- **Phase 2 Resolution:** Adopt a 3-layer modular JIT toolkit (`03_CPU_EXECUTION_DESIGN.md`):
  1. **Independent CPU-Specific Frontends:** Every processor (R3000A, R5900+VU0/1, Cell PPU, Cell SPU, Allegrex+VFPU, Gekko/Broadway+PS, x86 PIII, Xenon+VMX128, ARMv8-A+NEON) owns its own decoder, architectural state, exception model, and execution semantics.
  2. **Optional Reusable IRs & Passes:** Profiles opt into Linear IR, SSA HIR, LLVM IR, or bypass IR entirely with a specialized interpreter/JIT.
  3. **Shared Host Backends & Code Cache:** Reusable x86-64/AVX2 emitters, executable memory allocator, and cache manager.

### Correction E — `Nitro.Gfx` Over-Assumed Uniform GPU Capabilities (`ADAPTABLE` with Capability Gating)
- **Phase 1 Error:** Treated Direct SPIR-V/DXBC, Hybrid UberShaders, ROV/Fragment-Shader-Interlock, and `GpuSharedMemory` as universally interchangeable features across all consoles.
- **Phase 2 Resolution:** Redesign `Nitro.Gfx` as a **capability-based RHI** (`05_GRAPHICS_AND_SHADER_DESIGN.md`). Every console profile owns its GPU semantics, chooses its own shader/rendering strategy based on queried host GPU capabilities, and retains an explicit **software renderer or accuracy fallback path** (essential for PS1 transparency/dithering, PS2 GS blending, GC/Wii EFB, and Xbox 360 EDRAM when ROV is unavailable).

### Correction F — Overly Broad Legal & Firmware Statements (`NEW_IMPLEMENTATION` Governance)
- **Phase 1 Error:** Compressed licensing into repository-level summaries and blurred "zero-BIOS boot" with "zero firmware requirements."
- **Phase 2 Resolution:**
  - Enforce a **5-layer legal audit** (`08_IMPLEMENTATION_FEASIBILITY.md`): (1) root repository license, (2) per-file SPDX/headers, (3) third-party submodules/dependencies, (4) firmware/keys/copyrighted assets, (5) actual linking & distribution model—explicitly noting clean-room policy does not replace formal legal counsel.
  - Document **exact boot & firmware dependencies per console** (`06_CONSOLE_PROFILE_DESIGN.md`) separating mandatory BIOS/ROMs, optional system assets (fonts/menus), and user-supplied keys.

---

## 3. Wording & Architectural Precision Fix (Profile Loading)

- **Corrected Specification (Mandatory Across All Phase 2 Docs):**
  > *"Only the selected console profile DLL is loaded into memory during an emulation session. Other profile DLLs remain installed but unloaded."*

---

## 4. Phase 1 Subsystem Claims Classification Table

| Proposed Phase 1 Subsystem / Claim | Feasibility Label | Validation Rationale |
| :--- | :--- | :--- |
| Existing C#/.NET UI preserved + stable `IConsoleCore` C ABI + `HWND`/`EmuThread` | `ADAPTABLE` | Proven by Lichii (`EmuWindow`/`EmuThread`) and standard Windows native interop |
| Zero-singleton `ConsoleSession` isolation per emulation session | `ADAPTABLE` | Proven by Dolphin (`Core::System&`); requires disciplined C++20 ownership in Nitro |
| 3-Tier `SwitchableSetting` config + headless content/firmware managers | `ADAPTABLE` | Verified in Lichii (`settings_setting.h`, `frontend_common/config.h`) |
| Single monolithic 7-mode `VirtualMemoryArena` class | `NOT_RECOMMENDED` | Replaced by composable `Nitro.Memory` primitives + console-owned memory maps |
| Single universal JIT pipeline across all 8 console CPUs | `NOT_RECOMMENDED` | Replaced by independent CPU frontends + optional shared IR/backend toolkit |
| Single rigid 128-byte `ReservationTable` across PPC/Cell/ARM64 | `NOT_RECOMMENDED` | Replaced by configurable `ExclusiveMonitorFramework` |
| Windows `WHPX` as drop-in near-native backend for Original Xbox | `UNPROVEN` | xemu has a conditional WHPX implementation under `target/i386/whpx`; Nitro integration, guest-device exits, determinism, and performance still require a prototype spike |
| Independent PS3 PPU (AOT/LLVM) + 6× SPU (fast JIT + LS) pipelines | `ADAPTABLE` | Verified in RPCS3 (`PPUTranslator` vs. `SPULLVMRecompiler`/`SPUASMJITRecompiler`) |
| Capability-based `Nitro.Gfx` RHI (Vulkan/D3D12) + per-console GPU semantics & SW fallback | `NEW_IMPLEMENTATION` | Clean architectural synthesis; must be built and validated incrementally |
| Direct binary SPIR-V/DXBC + ROV EDRAM for Xbox 360 | `VERIFIED` (in Xenia) / `ADAPTABLE` (to Nitro) | Verified in Xenia (`dxbc_shader_translator*`, `spirv_shader_translator*`), gated on host ROV support |
| Separate `Nitro.Switch` (Tegra X1) vs. experimental `Nitro.Switch2` | `SOURCE-SUPPORTED / NITRO-UNVALIDATED` | Lichii source comments distinguish title core usage and identifies TU104/GA10x MME; confirm hardware interpretation separately |

---

## 5. Preserved Open Research Gaps (Carried Forward Explicitly)

All unverified low-level hardware details documented in Phase 1 `13_RESEARCH_GAPS_AND_TEST_PLAN.md` remain **open** and must NOT be treated as verified specs:
- PS1/PS2: exact GTE/VU0/VU1 cycle timings, non-IEEE-754 R5900 float clamping, GS alpha/DATE blending edge cases.
- PS3: PPU TOC/self-modifying code, SPU `frest`/`frsqest` precision, RSX FP16/ZCULL quirks, cooperative save-state thread barriers.
- PSP/GC/Wii: VFPU trig/NaN quirks, GE `ABSDIFF`/reinterpreted VRAM, TEV 10-bit fixed-point wrap, Macronix DSP 40-bit saturation, full PowerPC MMU.
- Xbox/Xbox 360/Switch: WHPX reset-vector big-real-mode transitions, NV2A Kelvin/combiner clamping, DSP56300 DMA timing, Xenos 7e3 ROV math & `MemExport`, Maxwell SASS control words & GOB tiling.

---

## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes conflicting earlier statements in this report.

### Evidence status and source claims
Use these statuses in the evidence matrix:
- `SOURCE_SYMBOLS_VERIFIED`: exact file and symbol found at the pinned upstream commit.
- `CLAIM_NARROWED`: symbol exists, but the original description overstated what it proves.
- `NITRO_VALIDATION_PENDING`: Nitro's own implementation and tests have not passed.
- `NITRO_SPIKE_REQUIRED`: a candidate requires a Nitro-specific experiment or benchmark.
- `HARDWARE_CROSS_CHECK_REQUIRED`: emulator-source comments are not sufficient as primary hardware documentation.

Upstream symbol verification is not proof of Nitro implementation, cycle accuracy, correctness, legal reuse, or performance. The evidence matrix has seven displayed columns: Decision/Claim plus six traceability fields.

### Corrected xemu / WHPX finding
The pinned xemu commit `fdffc507c77e8bb41431798aef0e628ce23bfa1f` has a real, conditional QEMU WHPX backend under `target/i386/whpx/`, including `whpx-all.c` and build rules. `accel/meson.build` also includes MSHV but is not the complete location of architecture-specific accelerator implementations. WHPX is a real candidate, while Nitro integration, device exit behavior, determinism, host prerequisites, and performance remain unproven.

### Corrected Lichii core-count interpretation
The cited Lichii `hardware_properties.h` defines `NUM_CPU_CORES = 6` for its emulation setup and comments that Switch 1 titles use guest cores 0–3 while Switch 2 titles may request 0–5. Keep `Nitro.Switch` (Tegra X1) and experimental `Nitro.Switch2` separate. Do not describe the global constant as proof that the source is a four-core build.
