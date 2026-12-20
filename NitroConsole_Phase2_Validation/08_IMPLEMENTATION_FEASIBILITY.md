# 08 — Implementation Feasibility, Risk Register & 5-Layer Legal Audit

**Purpose:** Provide an honest engineering risk assessment, experimental spike plan for all `UNPROVEN` components, and a rigorous 5-layer legal governance model before writing production code.

---

## 1. Master Feasibility Classification Summary

| Component | Classification | Engineering Notes |
| :--- | :--- | :--- |
| Host C#/.NET `IConsoleCore` C ABI + `HWND` + `EmuThread` | `ADAPTABLE` | Low risk; standard Windows P/Invoke + swapchain child HWND |
| Zero-Singleton `ConsoleSession` + 3-Tier Config + Headless Services | `ADAPTABLE` | Low risk; enforces clean unload & session isolation |
| `Nitro.Memory` OS Primitives (`VirtualAlloc2`, `MapViewOfFile3`, VEH) | `NEW_IMPLEMENTATION` | Low–Medium risk; well-documented Win32 APIs |
| `Nitro.Timing` (`CycleEventScheduler` + `HostWallClock`) | `ADAPTABLE` | Low risk; proven across all 8 research subjects |
| `Nitro.Gfx` Capability-Based Vulkan/D3D12 RHI + `SoftwareFramePresenter` | `NEW_IMPLEMENTATION` | Medium risk; keep RHI lean and capability-gated |
| `Nitro.Jit.IR` (Linear IR + `BlockShadow`) for PS1/PS2/PSP | `NEW_IMPLEMENTATION` | Medium risk; well-understood compiler engineering |
| `Nitro.Jit.HIR` (13-Pass SSA) for GC/Wii, Xbox 360, Switch | `NEW_IMPLEMENTATION` | High effort; start with interpreter parity + incremental passes |
| Configurable `ExclusiveMonitorFramework` (Cell / Xenon / ARMv8) | `NEW_IMPLEMENTATION` | Medium–High risk; requires multi-core stress testing per arch |
| `Nitro.Xbox` CPU Backend (interpreter / x86-32 JIT / WHPX / MSHV) | **`UNPROVEN`** | xemu's pinned commit includes a conditional WHPX backend under `target/i386/whpx`; Nitro integration and comparative performance require a Phase 2 spike |
| `Nitro.PS2` Dedicated `microVU` JIT + GS Software/HW Parity | `NEW_IMPLEMENTATION` | High complexity; non-IEEE floats & GS alpha/DATE quirks |
| `Nitro.PS3` Dual PPU (LLVM AOT) + 6× SPU (Fast JIT + MFC) Sync | `ADAPTABLE` / `UNPROVEN` | Very high complexity; save-state barriers & RSX sync are hard |
| `Nitro.Xbox360` Direct DXBC/SPIR-V + 10 MB EDRAM ROV | `ADAPTABLE` / `UNPROVEN` | High complexity; 7e3 float math & non-ROV fallback require testing |
| `Nitro.Switch` (Tegra X1) Maxwell SASS + 40-bit GMMU + Horizon OS | `NEW_IMPLEMENTATION` | High complexity; `0BSD` Dynarmic reduces CPU JIT risk significantly |
| `Nitro.Switch2` (6-Core / TU104-GA10x MME) | **`UNPROVEN` / DEFERRED** | Experimental; explicitly excluded from Nitro Console v1–v4 |
| Single Monolithic 7-Mode Memory Class / Single Universal JIT / Fixed 128B Reservation | **`NOT_RECOMMENDED`** | Formally rejected in Phase 2 validation |

---

## 2. Mandatory Pre-Implementation Technical Spikes (De-Risking `UNPROVEN` Items)

1. **Spike 1 — Original Xbox CPU Execution Benchmark:** Build a minimal Cromwell BIOS + `nxdk` harness comparing **Windows `WHPX`** (measuring VM-exit rates on `PFIFO`/PIT/SMBus and `0xFFFFFFF0` big-real-mode reset) vs. a prototype **x86-32 JIT** before selecting `Nitro.Xbox`'s default CPU backend.
2. **Spike 2 — `Nitro.Gfx` ROV / Interlock vs. Fallback Benchmark:** Validate D3D12 ROV and Vulkan `EXT_fragment_shader_interlock` across NVIDIA, AMD, and Intel Windows GPUs to verify fallback behavior for PS2 GS blending and Xbox 360 10 MB EDRAM.
3. **Spike 3 — Multi-Architecture `ExclusiveMonitorFramework` Stress Test:** Verify zero ABA failures and correct wakeup semantics across 4–6 concurrent Windows threads for Cell 128B (`SPU_EVENT_LR`), Xenon `lwarx`/`stwcx.`, and ARMv8 `LDXR`/`STXR`.

---

## 3. Five-Layer Legal & Licensing Governance Framework

Clean-room engineering is a strong baseline policy, **not a substitute for formal legal review**. Before shipping any Nitro Console binary, every external dependency and reference must clear all 5 layers:

| Legal Audit Layer | Mandatory Verification Requirement |
| :--- | :--- |
| **Layer 1 — Root Repository License** | Verified for all 8 research repos: DuckStation (`CC-BY-NC-ND-4.0`/`PolyForm`), PCSX2 (`GPL-3.0+`), RPCS3 (`GPL-2.0`), PPSSPP (`GPL-2.0+`), Dolphin (`GPL-2.0+`), xemu (`GPL-2.0`), Xenia (`BSD-3-Clause`), Lichii (`GPL-3.0+`). Zero code copied from non-permissive repos. |
| **Layer 2 — Individual Source-File Licenses** | Audit per-file SPDX headers before adopting *any* permissive utility (e.g., PPSSPP `thin3d.h` MIT vs. GPL callers; Xenia BSD-3-Clause vs. third-party files). |
| **Layer 3 — Third-Party Dependencies & Submodules** | Audit pinned commits of every library Nitro links (`Xbyak`, `AsmJit`, `LLVM`, `Dynarmic` `0BSD`, `VMA`, `DirectX-Headers`, `SPIRV-Tools`, `cubeb`, `libopus`, `libchdr`, `zstd`). Keep LGPL libraries (e.g., `FFmpeg` if ever used) strictly dynamically linked with LGPL compliance, or use native Windows Media Foundation instead. |
| **Layer 4 — Firmware, Keys & Copyrighted Assets** | Zero bundled BIOS ROMs, `PS3UPDAT.PUP`, GameCube IPL, Wii NAND, Xbox MCPX/BIOS, Switch `prod.keys`/firmware, or copyrighted game assets. User-supplied paths only; no active DRM circumvention. |
| **Layer 5 — Distribution & Linking Arrangements** | Confirm final Windows installer packaging, static vs. dynamic DLL linking, third-party `THIRD_PARTY_NOTICES.txt` attribution files, and formal legal counsel sign-off prior to commercial or public release. |

---

## Phase 2.1 Integration — v2.1 authoritative feasibility corrections

This section supersedes earlier claims that infer absence of WHPX from the `accel/` directory alone.

### Original Xbox execution
The pinned xemu commit contains a conditional QEMU WHPX backend under `target/i386/whpx/`, with Windows/x86-64 and required-header build gates. Its presence makes WHPX a legitimate candidate. It does not prove that Nitro's Xbox device model, reset behavior, MMIO/PIO exits, save-state model, determinism, or performance are compatible. Keep the comparison spike mandatory: interpreter for initial bring-up, then WHPX vs. MSHV vs. custom x86 JIT under common workloads.

### Additional engineering gates
- **VEH lifetime spike:** deterministic reader/unregister/reclamation race, two concurrent sessions, profile unload stress, and no callback after Destroy.
- **Host ISA spike:** mocked CPUID/XCR0 dispatch tests, SSE2 baseline, optional AVX2 and independent FMA/BMI flags, floating-point parity and concurrent JIT invalidation.
- **RHI fallback spike:** per-console ordered-blend/depth/feedback tests, software reference images, driver workarounds, swapchain recreation versus device-loss recovery.

### Source and licensing status
A pinned xemu NV2A internal header (`hw/xbox/nv2a/nv2a_int.h`) carries an LGPL-2.1-or-later notice. Continue the per-file and dependency audit; do not infer file licensing solely from a repository-level label. Source-symbol verification is not legal clearance and does not mean Nitro has implemented the feature.
