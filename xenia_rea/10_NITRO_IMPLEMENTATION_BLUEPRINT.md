# 10 — Nitro Console Implementation Blueprint (`Nitro.Xbox360`)

## 1. Host Integration & On-Demand Session Lifecycle

Nitro Console's existing C#/.NET Windows application remains unchanged as the host shell. When the user selects an **Xbox 360** title:
1. Nitro Console loads `NitroCore.Xbox360.dll` (native C++20) via the shared `IConsoleCore` C ABI—leaving PS1, PS2, PS3, PSP, GC/Wii, and Original Xbox profiles completely unloaded.
2. `NitroCore.Xbox360.dll` instantiates a zero-singleton `Xbox360Session`, initializes the `MultiHeapArena` (4 GB `virtual_membase` + 512 MB `physical_membase`), mounts `game:\` / `hdd:\` / `content:\` via `VfsManager`, initializes `HostTimebase` (50 MHz), and attaches to `Nitro.Gfx` (D3D12 primary with ROV + Vulkan) and `Nitro.Audio` (XAudio2/WASAPI).
3. On session exit, `NitroCore.Xbox360.dll` joins all 6 guest `XThread` workers, the `CommandProcessor` thread, and the `XmaDecoder` thread, flushes persistent binary shader caches and save-game containers, unmaps the 4 GB/512 MB arenas, and unloads cleanly.

---

## 2. Technology & Language Strategy per Subsystem

| Subsystem | Recommended Tech | Rationale |
| :--- | :--- | :--- |
| **Host App Bridge & Library** | C# / .NET (`IConsoleCore` P/Invoke) | Integrates with Nitro Console UI, XEX/STFS title metadata, XInput controller mapping, and ROV/resolution-scale settings |
| **Xenon CPU & HIR JIT** | Native C++20 + Shared **`PowerPcFrontend`** + **`Nitro.Jit.HIR`** → x64 (Xbyak/AsmJit) | Reuses PowerPC64 decoding with PS3/GCWii; isolates VMX128; compiles functions in microseconds with AVX2/FMA3 |
| **Memory & VEH Write-Watch** | C++20 **`Nitro.Memory::MultiHeapArena`** (`CreateFileMapping` + VEH) | Maps 512 MB physical RAM into `vA0000000`/`vC0000000`/`vE0000000` virtual aliases with 4 KB dirty-page GPU tracking |
| **Xenos GPU & EDRAM** | C++20 PM4 `CommandProcessor` → **`BinaryShaderEmitter`** (Direct DXBC/SPIR-V) → **`Nitro.Gfx`** (D3D12 ROV + Vulkan) | Zero text-shader compile stutter; pixel-accurate 10 MB EDRAM via D3D12 ROV / Vulkan interlock + native RT scaling path |
| **HLE NT Kernel (`xboxkrnl`/`xam`)** | Clean-Room C++20 (`Nitro.Kernel` `HandleTable` + `VfsManager`) | Zero-BIOS commercial boot; native host OS threads for all 6 SMT hardware threads |
| **XMA Audio & Output** | C++20 `XmaDecoder` (permissive/LGPL dynamic codec) → `Nitro.Audio` (XAudio2) | Low-latency 48 kHz 5.1/stereo audio with 5.33 ms callback cadence |

---

## 3. Proposed Module Layout (`Nitro.Xbox360`)

```text
Nitro.Xbox360/
├── Core/
│   ├── X360ConsoleCore.{h,cpp}       # IConsoleCore C ABI & zero-singleton Xbox360Session
│   ├── X360MemoryMap.{h,cpp}         # 4 GB Virtual + 512 MB Physical MultiHeapArena & VEH MMIO
│   └── X360Clock.{h,cpp}             # 50 MHz HostTimebase (QPC / raw RDTSC)
├── Cpu/
│   ├── XenonContext.{h,cpp}          # r[32], f[32], v[128] (VMX128), lr, ctr, fpscr
│   ├── Vmx128Lifter.{h,cpp}          # Extends Nitro PowerPcFrontend with VMX128 -> Nitro.Jit.HIR
│   └── XexLoader.{h,cpp}             # XEX2 parser, LZX decompression, ordinal ExportResolver
├── Xenos/
│   ├── Pm4Processor.{h,cpp}          # ATI PM4 Type0-Type3 packet parser & XE_SWAP
│   ├── XenosUcode.{h,cpp}            # 96-bit VLIW ALU/vfetch/tfetch/memexport -> BinaryShaderEmitter
│   ├── EdramCache.{h,cpp}            # 10 MB EDRAM ROV ByteAddressBuffer & Native RT resolve cache
│   └── XenosTextures.{h,cpp}         # Big-endian macro-tiled texture addressing & SharedMemory sync
├── Kernel/
│   ├── NtObjects.{h,cpp}             # XThread, XEvent, XMutant, XSemaphore, XTimer, XFile
│   ├── XboxKrnl.{h,cpp}              # HLE xboxkrnl.exe ordinal table
│   └── Xam.{h,cpp}                   # HLE xam.xex (profiles, XInput, saves, notifications)
└── Audio/
    └── XmaEngine.{h,cpp}             # 256-context XMA1/XMA2 decoder + 5.33 ms XAudio2 bridge
```

---

## 4. Phased Implementation Roadmap

1. **Phase 1 — `MultiHeapArena`, `XexLoader` & Xenon HIR JIT:** Stand up the 4 GB/512 MB aliased arena, XEX2/LZX loader, `PowerPcFrontend` + `Vmx128Lifter` → `Nitro.Jit.HIR` → x64 backend, passing Xenon CPU/VMX128 test suites.
2. **Phase 2 — Zero-BIOS HLE `xboxkrnl` & `xam` Core:** Implement `NtObjects` (`XThread` on host threads, `XEvent`, `XMutant`, `XFile`), `VfsManager` (`game:\`, `.iso`, `STFS`), and XInput to boot console-mode `.xex` tests.
3. **Phase 3 — PM4 `CommandProcessor`, `GpuSharedMemory` & Direct Binary Shaders:** Implement PM4 packet parsing, 512 MB GPU `SharedMemory` with VEH write-watch, and `XenosUcode` → direct binary DXBC/SPIR-V emission on `Nitro.Gfx`.
4. **Phase 4 — 10 MB EDRAM ROV & Resolve Cache:** Implement D3D12 ROV / Vulkan Fragment-Shader-Interlock EDRAM emulation, MSAA/7e3 resolves, and `XE_SWAP` 60 Hz presentation.
5. **Phase 5 — XMA Audio & Commercial Compatibility:** Implement `XmaEngine`, `memexport` buffer writebacks, hardware tessellation, and persistent disk PSO caching.
