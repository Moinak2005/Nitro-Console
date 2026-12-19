# 10 — Nitro Console Implementation Blueprint (`Nitro.Switch`)

## 1. Host Integration & On-Demand Session Lifecycle

Nitro Console's existing C#/.NET Windows application remains unchanged as the host shell. When the user selects a **Nintendo Switch** title:
1. Nitro Console loads `NitroCore.Switch.dll` (native C++20) via the shared `IConsoleCore` C ABI—leaving PS1, PS2, PS3, PSP, GC/Wii, Original Xbox, and Xbox 360 profiles completely unloaded.
2. `NitroCore.Switch.dll` instantiates a zero-singleton `SwitchSession`, reserves the 39-bit (512 GB) sparse `VirtualMemoryArena` backed by 4 GB DRAM, initializes `HostTimebase` (19.2 MHz `CNTPCT_EL0`), mounts `RomFS` / `SaveData` via `VfsManager`, and attaches to `Nitro.Gfx` (Vulkan primary) and `Nitro.Audio` (Cubeb/WASAPI).
3. On session exit, `NitroCore.Switch.dll` joins all 4 (or 6) CPU worker threads, the GPU/split thread, and the 5 ms ADSP thread, flushes `SaveData` and SPIR-V/AOT caches to disk, unmaps the 512 GB sparse reservation, and unloads cleanly.

---

## 2. Technology & Language Strategy per Subsystem

| Subsystem | Recommended Tech | Rationale |
| :--- | :--- | :--- |
| **Host App Bridge & Library** | C# / .NET (`IConsoleCore` P/Invoke) | Connects existing Nitro Console UI, NSO/NRO/NSP metadata, user-supplied key/firmware path config, and Joy-Con/Pro controller profiles |
| **ARMv8-A CPU & JIT** | Native C++20 **`AArch64Frontend`** → **`Nitro.Jit.HIR`** (or permissive 0BSD **Dynarmic** library) + `AotPrecompiler` | Delivers fast AArch64 + NEON → x86-64/AVX2 execution with `ReservationTable` (`LDXR`/`STXR`) and pre-startup AOT compilation |
| **39-Bit CPU + 40-Bit GPU Memory** | C++20 **`VirtualMemoryArena`** (Windows `VirtualAlloc2`/`MapViewOfFile3` + VEH write-watch) + `MaxwellGmmu` | Zero-branch 39-bit CPU fastmem + sparse 40-bit Maxwell GPU page tables + 4 KB dirty-page coherence |
| **Maxwell GPU & Shader Recompiler** | C++20 `Maxwell3D`/`KeplerCompute`/`MME Macro JIT` → **`Nitro.Gfx::ShaderRecompiler`** (Direct SPIR-V) → **Vulkan** | Vulkan maps almost 1:1 to Maxwell/NVN features (bindless textures, compute, tessellation, descriptor indexing) with zero GLSL parsing overhead |
| **Horizon OS HLE Kernel & IPC** | Clean-Room C++20 (`Nitro.Kernel` `HandleTable`, `AddressArbiter`, `IpcDispatcher`, `VfsManager`) | Capability-based SVCs and modular CMIF services (`nvdrv`, `vi`, `hid`, `audren`, `fs`, `am`) |
| **ADSP Audio & Opus** | C++20 `AdspRenderer` + permissive BSD-3 **`libopus`** → `Nitro.Audio` | Exact 5 ms (240-sample @ 48 kHz) command-list audio mixing + native Opus decoding |

---

## 3. Proposed Module Layout (`Nitro.Switch`)

```text
Nitro.Switch/
├── Core/
│   ├── SwitchConsoleCore.{h,cpp}     # IConsoleCore C ABI & zero-singleton SwitchSession
│   ├── SwitchMemory.{h,cpp}          # 4 GB DRAM + 39-bit Sparse Arena + VEH GpuDirtyTracker
│   └── SwitchClock.{h,cpp}           # 19.2 MHz CNTPCT_EL0 HostTimebase
├── Cpu/
│   ├── Arm64State.{h,cpp}            # X0-X30, V0-V31 (NEON), TPIDR_EL0, NZCV
│   ├── Arm64Frontend.{h,cpp}         # Lifts AArch64/AArch32 into Nitro.Jit.HIR (or 0BSD Dynarmic bridge)
│   └── NsoLoader.{h,cpp}             # NSO/NRO/NPDM loader + AotPrecompiler hook
├── Horizon/
│   ├── Kernel/{Svc,KProcess,KThread,KPageTable,KHandleTable,KAddressArbiter}.{h,cpp}
│   └── Services/{Cmif,Nvdrv,Vi,Hid,Audren,Fs,Am,Apm,Acc}.{h,cpp}
├── Maxwell/
│   ├── Gmmu.{h,cpp}                  # 40-bit GPU virtual memory & GOB block-linear layout
│   ├── DmaPusher.{h,cpp}             # GPFIFO puller & MME Macro JIT
│   ├── Engines/{Maxwell3D,KeplerCompute,MaxwellDma,Fermi2D,Host1x}.{h,cpp}
│   └── SassFrontend.{h,cpp}          # 64-bit Maxwell SASS -> Nitro.Gfx::ShaderRecompiler (Direct SPIR-V)
└── Audio/
    └── AdspEngine.{h,cpp}            # 5 ms AudioRenderer command-list DSP + libopus
```

---

## 4. Phased Implementation Roadmap

1. **Phase 1 — 39-Bit Arena, `NsoLoader` & ARMv8 JIT:** Stand up 4 GB DRAM + 512 GB sparse fastmem, `Arm64Frontend` → `Nitro.Jit.HIR` (or 0BSD Dynarmic) + `ReservationTable`, and boot libnx `NRO`/`NSO` console homebrew.
2. **Phase 2 — Horizon OS HLE Kernel & Core CMIF Services:** Implement `KProcess`/`KThread`/`KAddressArbiter`/`KHandleTable`, core `SVC`s, and `sm`/`fs`/`hid`/`am`/`vi` to run 2D framebuffer homebrew.
3. **Phase 3 — `nvdrv`, 40-Bit `Gmmu`, `Maxwell3D` & `SassFrontend`:** Implement `GPFIFO` command pushing, MME Macro interpreter/JIT, `SassFrontend` → `Nitro.Gfx::ShaderRecompiler` (direct SPIR-V), and `BufferCache`/`TextureCache` on Vulkan.
4. **Phase 4 — `AdspEngine` & `libopus` Audio:** Implement 5 ms `AudioRenderer` command lists and Opus decoding feeding `Nitro.Audio`.
5. **Phase 5 — Commercial Compatibility & Performance:** Add `KeplerCompute`, `Host1x` NVDEC video, `AotPrecompiler`, GPU thread split, and `vendor_workaround_pass` tuning.
