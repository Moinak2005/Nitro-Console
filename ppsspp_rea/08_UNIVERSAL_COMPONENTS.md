# 08 — Universal Components Extraction (Category 1 & Shared Category 3)

This document identifies every architectural pattern from PPSSPP that strengthens **Nitro Console's shared Universal Emulation Framework**—building cumulatively on the PS1 (DuckStation), PS2 (PCSX2), and PS3 (RPCS3) baselines.

---

## 1. Category 1 — Universal Infrastructure Additions

### A. Portable Linear JIT IR (`Nitro.Jit.IR`)
- **Originated in:** `Core/MIPS/IR/` (`IRFrontend`, `IROp`, `IRPassSimplify`, `IRInterpreter`).
- **Why Universal:** Rather than writing bespoke guest-to-x64 emitters for every CPU architecture (PS1 R3000A, PS2 EE/IOP, PSP Allegrex, GC/Wii PowerPC, Xbox 360 Xenon, Switch ARM64), a lightweight linear IR cleanly separates **guest ISA decoding** (delay slots, condition flags, vector prefixes) from **shared optimization passes** (constant folding, dead-store elimination, register caching) and **x86-64/ARM64 codegen**.
- **Nitro Abstraction:** Pair `Nitro.Jit.IR` (fast, low-latency JIT for dynamic/retro/handheld cores) with `Nitro.Jit.Llvm` (heavyweight AOT cache for PS3/Xbox 360/Switch).

### B. Flat `BlockShadow` Dispatch & Native Replacement Hooks (`Nitro.Jit::BlockShadow`)
- **Originated in:** `Core/MemMap.h` (`Memory::blockShadow`, `BLOCK_SHADOW_ENTRY_MASK`) + `Core/HLE/ReplaceTables.h`.
- **Why Universal:** Any console with a compact executable address space (≤ 256 MB: PS1, PS2, PSP, GameCube/Wii, Original Xbox) benefits from an O(1) masked array mapping every 4-byte aligned guest PC to its compiled JIT block handle—and optionally hooking known C-library functions (`memcpy`, `memset`, `sinf`).

### C. Masked Fastmem Aliasing Mode (`Nitro.Memory::VirtualMemoryArena`)
- **Originated in:** `Core/MemMap.h` (`MEMVIEW32_MASK = 0x3FFFFFFF`, `MV_MIRROR_PREVIOUS`).
- **Why Universal:** Consoles with fixed high-bit cache/kernel segment mirrors (PS1, PS2, PSP, GameCube/Wii) avoid runtime address-translation branches entirely by folding upper bits via a single `AND` mask onto a shared physical section mapped at mirrored virtual offsets.

### D. Unified Serialization & Live Rewind (`Nitro.State::StateSerializer` + `RewindRingBuffer`)
- **Originated in:** `Core/SaveState.{h,cpp}`, `Core/SaveStateRewind.{h,cpp}`, `PointerWrap`.
- **Why Universal:** A single bidirectional `DoState(StateSerializer &s)` interface (read/write/measure with one code path) guarantees save-state consistency across all deterministic console profiles and makes **instant live rewind** a shared framework feature rather than a per-console rewrite.

### E. Thin Graphics RHI & Fixed-Function Shader Builder (`Nitro.Gfx::ShaderWriter` + `ShaderId`)
- **Originated in:** `Common/GPU/thin3d.h`, `Common/GPU/ShaderWriter.h`, `Common/GPU/ShaderTranslation.h`.
- **Why Universal:** Complements RPCS3's microcode decompiler inside `Nitro.Gfx`: fixed-function 3D consoles (PSP GE, GameCube/Wii GX TEV, PS1/PS2 software-assisted pipelines) all need a fast **bitfield `ShaderId` → `ShaderWriter` → SPIR-V/DXIL** generator sharing the same Vulkan/D3D12 `PipelineCache`.

### F. Fractional-Precision Cycle Timing (`Nitro.Timing::MultiClockScheduler`)
- **Originated in:** `Core/CoreTiming.h` (`usToCycles` remainder-preserving math + `cyclesLate` compensation).
- **Why Universal:** Prevents audio/video clock drift on consoles with variable or non-integer MHz clocks (PSP 189.913/222/333 MHz, GC/Wii 486/729 MHz, PS2 294.912 MHz).

---

## 2. Shared Category 3 — Universal Optimization Infrastructure

### A. JIT-Compiled Vertex Format Unpacker (`Nitro.Gfx::VertexJit`)
- **Originated in:** `GPU/Common/VertexDecoderX86.cpp`, `VertexDecoderCommon.h`.
- **Why Universal:** Legacy consoles (PSP GE, GameCube/Wii GX, Original Xbox NV2A) submit tightly packed, non-standard vertex attribute streams (8/16-bit positions, unaligned normals, 565/4444 colors, bone weights). Compiling small native x64/SIMD unpacker kernels keyed by vertex-format bitfields accelerates geometry throughput across all three consoles.

### B. CLUT Depalettization & Texture Upscaling Shaders (`Nitro.Gfx::TexturePipeline`)
- **Originated in:** `GPU/Common/DepalettizeShaderCommon.h`, `TextureScalerCommon.h`, `TextureReplacer.h`.
- **Why Universal:** Hardware-accelerated GPU palette lookup (PS1, PS2, PSP, GC/Wii), optional xBRZ/upscaling compute shaders, and custom HD texture replacement packs can be implemented once in `Nitro.Gfx`.

---

## 3. Cumulative Nitro Universal Framework Matrix (PS1 → PS2 → PS3 → PSP)

| Framework Layer | Cumulative Shared Capabilities (Now Covering PS1, PS2, PS3, PSP) |
| :--- | :--- |
| **Memory** | `VirtualMemoryArena` (4 GB + Masked Aliasing + Dual Guest/Sudo Views) + VEH Fastmem + `SoftwareTlb` + `ReservationTable` |
| **CPU / JIT** | `Nitro.Jit.IR` (Portable Linear IR + `IRInterpreter` + x64/ARM64 Backend) + `BlockShadow` + `LlvmAotCache` + `MultiIsa` SIMD |
| **Timing** | `MultiClockScheduler` (Fractional `usToCycles` + `cyclesLate`) + `HostTimebase` (Wall-clock multicore) |
| **Graphics** | `Nitro.Gfx` (Thin Vulkan/D3D12 RHI) + `VertexJit` + `ShaderWriter` (Fixed-Function) + `ShaderIR` (Microcode) + Async PSO/Uber-Shader + `TextureCache`/CLUT |
| **OS / Kernel** | `HandleTable` + `VfsManager` + `SessionRegistry` + `be_t`/`le_t` + NID-Linker Helper |
| **State & Media** | Bidirectional `StateSerializer` + `RewindRingBuffer` + `CHD`/`ISO`/`CSO` Media Readers + Resampling `Nitro.Audio` |
