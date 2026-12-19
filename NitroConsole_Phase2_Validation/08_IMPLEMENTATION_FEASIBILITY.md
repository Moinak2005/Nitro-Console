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
| `Nitro.Xbox` CPU Backend (`WHPX`/`MSHV` vs. x86-32 JIT) | **`UNPROVEN`** | **Requires Phase 2 Spike** before architecture commitment |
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
