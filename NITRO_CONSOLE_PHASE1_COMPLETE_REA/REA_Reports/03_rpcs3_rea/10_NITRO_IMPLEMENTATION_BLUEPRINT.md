# 10 — Nitro Console Implementation Blueprint (`Nitro.PS3`)

## 1. Host Integration & On-Demand Session Lifecycle

Nitro Console's existing C#/.NET Windows application remains completely unchanged as the host shell. When the user selects a PlayStation 3 title:
1. Nitro Console loads `NitroCore.PS3.dll` (native C++20) via the shared `IConsoleCore` C ABI—never initializing PS1, PS2, or any other console profile.
2. `NitroCore.PS3.dll` instantiates a scoped `SessionRegistry` (`Nitro.Kernel`), reserves the 4 GB `MultiViewArena` (Guest + Sudo views) and `ReservationTable`, mounts the user's PS3 VFS roots (`/dev_hdd0`, `/dev_flash`, `/dev_bdvd`), and attaches to Nitro's shared `Nitro.Gfx` (Vulkan/D3D12) and `Nitro.Audio` (WASAPI/XAudio2) backends.
3. On session exit, `NitroCore.PS3.dll` joins all PPU/SPU/RSX/Audio worker threads, flushes persistent shader/LLVM caches to disk, unmaps the 4 GB arena, and destroys `SessionRegistry` cleanly.

---

## 2. Technology & Language Strategy per Subsystem

| Subsystem | Recommended Tech | Rationale |
| :--- | :--- | :--- |
| **Host App Bridge & Settings** | C# / .NET (`IConsoleCore` P/Invoke) | Integrates directly with existing Nitro Console UI, library metadata (`PARAM.SFO`), and controller mappings |
| **PPU & SPU Core, MFC, VM** | Native C++20 (`NitroCore.PS3.dll`) | Deterministic 4 GB virtual-memory aliasing, `be_t<T>` zero-cost templates, lock-free 128-byte `cmpxchg` atomics, AVX2/FMA3 SIMD |
| **PPU AOT & SPU Recompiler** | **LLVM** (Apache-2.0 w/ LLVM Exception) + **AsmJit/Xbyak** (Zlib/BSD-3) | LLVM delivers near-native x86-64 codegen for static PPU ELF/PRX and hot SPU blocks; lightweight JIT provides instant fallback for transient SPU overlays |
| **RSX Frontend & Shader Decompiler** | C++20 → `Nitro.Gfx::ShaderIR` → **SPIR-V / DXIL** (`glslang` / DXC) | Vulkan (primary, matching RPCS3's proven path for RSX quirks) and D3D12 via shared `Nitro.Gfx` RHI with async PSO compilation + Uber-Shader fallback |
| **Lv2 Kernel & Cell Modules** | C++20 HLE + User-Supplied LLE `.sprx` | Fast HLE for threading/sync/FS/audio/GCM; optional LLE execution of user-supplied `/dev_flash/sys/external/*.sprx` for complex media codecs |
| **Audio & Input** | Shared `Nitro.Audio` (WASAPI/XAudio2) & `Nitro.Input` (SDL3/XInput/HID) | Reuses Nitro's low-latency 5.1/7.1 float mixer and controller abstraction |

---

## 3. Proposed Module Layout (`Nitro.PS3`)

```text
Nitro.PS3/
├── Core/
│   ├── Ps3ConsoleCore.{h,cpp}        # IConsoleCore C ABI entry point & SessionRegistry
│   ├── Ps3MemoryMap.{h,cpp}          # 4 GB MultiViewArena + ReservationTable + RSX IOIF
│   └── Ps3Timebase.{h,cpp}           # 79.8 MHz HostTimebase & clock scaling
├── Cell/
│   ├── Ppu/                          # PpuState, Interpreter, CfgAnalyser, LlvmTranslator
│   ├── Spu/                          # SpuState (256 KB LS), Interpreter, FastJit, LlvmJit, MfcEngine
│   ├── Lv2/                          # 1024-slot syscall table, HandleTable objects (threads/sync/fs/rsx/prx)
│   └── Modules/                      # HLE cellGcmSys, cellAudio, cellFs, cellPad, cellSpurs, cellSysutil
├── Rsx/
│   ├── RsxFifo.{h,cpp}               # NV47 push-buffer parser, command flattener, ZCULL sync
│   ├── RsxDecompiler.{h,cpp}         # NV47 VP/FP microcode -> Nitro ShaderIR
│   ├── RsxUberShader.{h,cpp}         # Zero-stutter fallback shader interpreter
│   └── RsxRenderer.{h,cpp}           # Bridges RSX state/textures/FBs to Nitro.Gfx (Vulkan/D3D12)
└── Media/
    ├── Ps3Vfs.{h,cpp}                # /dev_hdd0, /dev_bdvd, /dev_flash mount layout
    └── Ps3Loaders.{h,cpp}            # ELF/PRX/PSF/ISO/PUP (user-supplied firmware only)
```

---

## 4. Phased Implementation Roadmap

1. **Phase 1 — Memory, ELF Loader & PPU Interpreter:** Stand up `MultiViewArena` (4 GB Guest+Sudo), `be_t<T>`, `Ps3Timebase`, ELF loader, and a verified PowerPC64 PPU interpreter passing basic homebrew/CPU instruction tests.
2. **Phase 2 — Core Lv2 Kernel & Minimal HLE Modules:** Implement `HandleTable`, `sys_ppu_thread`, `sys_memory`, `sys_mutex`/`sys_lwmutex`/`sys_cond`/`sys_event`, `sys_fs`, `sys_prx` (NID linking), and `cellFs`/`cellPad`/`cellAudio` to run console-mode PS3 tests.
3. **Phase 3 — SPU Interpreter + MFC + `ReservationTable`:** Implement 256 KB Local Store, SPU ISA (including `frest`/`frsqest` precision), MFC DMA/channels, and 128-byte `GETLLAR`/`PUTLLC` atomic reservations to boot `cellSpurs` workloads.
4. **Phase 4 — RSX FIFO, Shader Decompiler & `Nitro.Gfx` Bridge:** Implement NV47 FIFO parsing, `cellGcmSys`, VP/FP → `ShaderIR` → SPIR-V/DXIL compilation, texture/framebuffer caching, and async PSO compilation with Uber-Shader fallback.
5. **Phase 5 — LLVM AOT/JIT Acceleration & Hybrid LLE `.sprx`:** Enable PPU LLVM AOT disk caching, SPU LLVM/FastJIT, and user-supplied `/dev_flash/sys/external/*.sprx` LLE loading for full commercial game compatibility.
6. **Phase 6 — Hardening & Compatibility:** Implement RSX write-watch surface synchronization, ZCULL occlusion readback, multi-channel audio resampling, and cooperative pause-checkpoint save-states.
