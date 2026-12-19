# 10 — Nitro Console Independent Implementation Blueprint (PlayStation 2)

**Objective:** Design a clean-room, independent PlayStation 2 hardware profile (`Nitro.PS2`) inside Nitro Console's native C++20 engine (`NitroCore.dll`), sharing the Universal Emulation Framework established during the PS1 REA while initializing **only** `Nitro.PS2` when the user launches a PS2 title from Nitro Console's existing Windows UI.

---

## 1. Integration with Nitro Console's Universal Framework

`Nitro.PS2` plugs into the exact same `IConsoleCore` interface and C ABI (`nitro_core_api.h`) used by `Nitro.PS1`:
- **Zero UI Changes:** Nitro Console's existing C#/.NET UI, game library, and console selector simply invoke `NitroCore_CreateSession(NITRO_CONSOLE_PS2, &config)`.
- **Strict Resource Isolation:** All PS2 state (`Ps2Machine` — 32/128 MB EE RAM, 2 MB IOP RAM, 4 MB GS eDRAM, 2 MB SPU2 RAM, EE/IOP/VU JIT arenas, `MtVuWorker`, `MtGsWorker`) is heap-owned by the active session and completely freed on `NitroCore_DestroySession()`.
- **Shared Universal Services Reused Directly from `Nitro.Framework`:**
  - `Nitro::Memory::VirtualMemoryArena` + new `SoftwareTlb` (`vtlb`-style 4 KB page table + Windows VEH fastmem).
  - `Nitro::Timing::MultiClockScheduler` (294.912 MHz EE + 36.864 MHz IOP 8:1 coupled clock).
  - `Nitro::Jit` (Xbyak x64 emitter extended with 128-bit XMM/YMM register allocation + program-hash cache).
  - `Nitro::Gfx::D3D12Device` / `VulkanDevice` + disk PSO cache + `SpscRingBuffer` (`MtGs` 8 MB / `MtVu` 16 MB).
  - `Nitro::Audio::WasapiStream` (48 kHz stereo/surround output), `Nitro::Media` (ISO/CHD/CSO async reader), `Nitro::State` (versioned save states).

---

## 2. Technology & Language Strategy (Per Subsystem)

| Subsystem | Recommended Technology | Rationale |
| :--- | :--- | :--- |
| **Host Integration** | **C# / .NET** (`LibraryImport` P/Invoke) | Connects Nitro Console's existing Windows UI/viewport/input to `NitroCore.dll` without overhead. |
| **EE (R5900), IOP (R3000A), DMAC, VIF, GIF, IPU, SPU2, CDVD** | **C++20** (`/O2 /arch:AVX2`) | Deterministic memory layout, zero GC pauses, Multi-ISA SIMD (`SSE4.2`/`AVX2`/`AVX-512`) for SPU2/IPU/GS-SW. |
| **EE, IOP, VU0/1 & VIF JITs** | **C++20 + Xbyak** (BSD-3-Clause) | Direct x86-64 SSE/AVX2 emission for 128-bit R5900 MMI, VLIW VU0/VU1, and VIF `UNPACK` kernels. |
| **Graphics Synthesizer (GS)** | **DirectX 12** (`D3D12MA`, MIT) primary + **Vulkan** secondary | Native Windows performance, Rasterizer Ordered Views (ROVs) for exact `DATE`/alpha blending without barriers, DXC/SPIR-V shader cache. |
| **Media & Compression** | **libchdr** (BSD-3-Clause) + **zlib / zstd** | Fast compressed CHD/CSO/Gzipped-ISO reading and save-state compression. |

---

## 3. Clean-Room Phased Implementation Roadmap (`Nitro.PS2`)

### Phase 1: Universal Framework Extensions
1. Add `Nitro::Memory::SoftwareTlb` (4 KB sign-bit page table + VEH fastmem) and `Nitro::Threading::SpscRingBuffer`.
2. Extend `Nitro::Jit` register allocator for 128-bit XMM/YMM registers and program-level micro-kernel caching.

### Phase 2: Bootable PS2 BIOS Core (Interpreter + Software GS)
1. Implement `Ps2BiosLoader` (user-supplied 4 MB `ROM` + `NVM`), `Ps2EeBus` (32 MB RAM, 16 KB Scratchpad, 48-entry TLB), `Ps2IopBus` (2 MB RAM), and `Ps2SifBridge`.
2. Implement clean-room `R5900Cpu` interpreter (MIPS-III/IV, MMI, clamped FPU, COP0), `IopCpu` interpreter (36.864 MHz R3000A), `EeDmac` (10 ch) + `IopDmac` (13 ch), `EeTimers` + `IopTimers`, and dual INTCs.
3. Implement `Ps2VifUnit`, `Ps2GifArbiter`, `Ps2GsLocalMemory` (exact 4 MB swizzle tables), and `Ps2GsSwRenderer`.
4. **Milestone:** Boot legitimate user-supplied PS2 BIOS cleanly to the PS2 OSDSYS 3D floating-cubes menu.

### Phase 3: Full Playable PS2 (Games, Audio, FMV, Peripherals)
1. Implement `Ps2VuUnit` (VU0 Macro/Micro + VU1 `XGKICK`), `Ps2Cdvd` (ISO/CHD/CSO + Mechacon), `Ps2Spu2Unit` (48 voices @ 48 kHz + reverb), `Ps2IpuDecoder` (MPEG-1/2), and `Ps2Sio2` (DualShock 2 + 8 MB Memory Cards).
2. **Milestone:** Boot and play commercial PS2 games end-to-end on interpreter + software GS (the accuracy oracle).

### Phase 4: High-Performance JITs, MTVU & Hardware GS Renderer
1. Build `R5900X64Jit`, `IopX64Jit`, `MicroVuJit` (with static flag-liveness pruning), `VifUnpackJit`, and enable `MtVuWorker` (16 MB SPSC) + `MtGsWorker` (8 MB SPSC).
2. Build `Ps2GsHwRenderer` on `Nitro::Gfx::D3D12Device` (`GsTextureCache`, eDRAM shuffle/CLUT detection, `DATE`/ROV/`AFAIL` HLSL shader generator, upscaling, PSO disk cache).
3. Add optional `DEV9` (ATA/SMAP) and `OHCI USB` modules plus per-game YAML compatibility overrides.
