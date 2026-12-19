# 10 — Nitro Console Implementation Blueprint (`Nitro.PSP`)

## 1. Host Integration & On-Demand Session Lifecycle

Nitro Console's existing C#/.NET Windows application remains unchanged as the host shell. When the user selects a PlayStation Portable title:
1. Nitro Console loads `NitroCore.PSP.dll` (native C++20) through the shared `IConsoleCore` C ABI—leaving PS1, PS2, PS3, and all other console profiles unloaded.
2. `NitroCore.PSP.dll` initializes a masked 1 GB `VirtualMemoryArena` (32 MB or 64 MB RAM + 2 MB VRAM + 16 KB Scratchpad + `BlockShadow`), configures `MultiClockScheduler` (default 222 MHz, dynamically scalable up to 333 MHz), mounts `disc0:` and `ms0:` via `VfsManager`, and attaches to `Nitro.Gfx` (Vulkan/D3D12) and `Nitro.Audio` (WASAPI/XAudio2).
3. On session exit, `NitroCore.PSP.dll` flushes Memory Stick saves and shader caches, releases `Nitro.Gfx` resources, unmaps the arena, and unloads cleanly.

---

## 2. Technology & Language Strategy per Subsystem

| Subsystem | Recommended Tech | Rationale |
| :--- | :--- | :--- |
| **Host App Bridge & Metadata** | C# / .NET (`IConsoleCore` P/Invoke) | Connects existing Nitro Console UI, `PARAM.SFO` library metadata, save-state/rewind hotkeys, and controller profiles |
| **Allegrex CPU, VFPU & Memory** | Native C++20 (`NitroCore.PSP.dll`) | Linear `MipsState` layout, masked fastmem + `BlockShadow`, VEH fault recovery |
| **Dynamic Recompiler** | Shared **`Nitro.Jit.IR`** → x86-64 (Xbyak/AsmJit) + SSE4.1/AVX2 | Solves MIPS delay slots & VFPU prefix folding in portable IR; emits AVX2/FMA3 for 4×4 VFPU matrix ops |
| **GE Display List & Shaders** | C++20 → **`Nitro.Gfx::VertexJit`** + **`ShaderWriter`** → SPIR-V/DXIL | Vulkan & D3D12 via Nitro's unified `Nitro.Gfx` RHI with persistent `PipelineCache` and GPU CLUT depalettization |
| **HLE PSP Kernel** | Clean-Room C++20 (`Nitro.Kernel` `HandleTable` + `VfsManager`) | Zero-BIOS commercial boot; deterministic cooperative/preemptive thread multiplexing on `MultiClockScheduler` |
| **Audio & Video Codecs** | C++20 `SasSynth` + permissive/clean decoders + `Nitro.Audio` | 32-voice VAG/ADPCM/ADSR synth + clean ATRAC3/AVC decoding (avoiding GPL codec entanglement) |

---

## 3. Proposed Module Layout (`Nitro.PSP`)

```text
Nitro.PSP/
├── Core/
│   ├── PspConsoleCore.{h,cpp}        # IConsoleCore C ABI & SessionRegistry
│   ├── PspMemoryMap.{h,cpp}          # 1 GB Masked Arena (32/64 MB RAM, 2 MB VRAM, 16 KB SP, BlockShadow)
│   └── PspTiming.{h,cpp}             # Dynamic 1-333 MHz MultiClockScheduler + 59.94 Hz VBlank
├── Cpu/
│   ├── AllegrexState.{h,cpp}         # r[32], f[32], v[128], vfpuCtrl[16], cop0
│   ├── AllegrexInterpreter.{h,cpp}   # Reference interpreter (MIPS32R2 + VFPU)
│   ├── AllegrexIrFrontend.{h,cpp}    # Lifts MIPS + folds delay slots & VFPU prefixes into Nitro.Jit.IR
│   └── MeCore.{h,cpp}                # Optional slice-interleaved Media Engine for homebrew/POPS
├── Kernel/
│   ├── NidLinker.{h,cpp}             # 32-bit SHA-1 NID resolver & syscall dispatcher
│   ├── ThreadManager.{h,cpp}         # Priority scheduler, wait queues, callbacks
│   ├── SyncObjects.{h,cpp}           # Semaphores, Mutexes, EventFlags, Mbx, MsgPipes
│   ├── IoAndUmd.{h,cpp}              # disc0:/ms0: via Nitro VfsManager + AsyncIO
│   └── Modules/                      # sceGe, sceDisplay, sceCtrl, sceAudio, sceSas, sceAtrac, sceMpeg, scePower, sceUtility
├── Ge/
│   ├── GeState.{h,cpp}               # 256-register cmdmem & dirty-state tracking
│   ├── GeDisplayList.{h,cpp}         # Queue, stall address, FastRunLoop, Bezier/Spline tessellation
│   ├── GeVertexLayout.{h,cpp}        # Feeds Nitro.Gfx::VertexJit
│   └── GeShaderGen.{h,cpp}           # VShaderId/FShaderId -> Nitro.Gfx::ShaderWriter -> Vulkan/D3D12
└── Audio/
    ├── SasSynth.{h,cpp}              # 32-voice VAG/ADPCM/ADSR mixer + Reverb
    └── CodecBridge.{h,cpp}           # ATRAC3 / H.264 HLE decode bridge
```

---

## 4. Phased Implementation Roadmap

1. **Phase 1 — Memory, ELF Loader & Allegrex Interpreter:** Stand up the masked 1 GB arena, `MultiClockScheduler`, `ELF`/`PBP` loader, and MIPS32R2 + VFPU reference interpreter passing `pspautotests` CPU/VFPU suites.
2. **Phase 2 — Zero-BIOS HLE Kernel Core:** Implement `NidLinker`, `ThreadManager`, sync primitives, `sceIo`/`sceUmd`, `sceCtrl`, and `sceDisplay` to boot console/2D PSP homebrew and `pspautotests` kernel suites.
3. **Phase 3 — GE Display-List Engine & `Nitro.Gfx` Integration:** Implement `GeDisplayList`, `GeVertexLayout` (`VertexJit`), `GeShaderGen` (`ShaderWriter` → SPIR-V/DXIL), `VirtualFramebuffer` VRAM tracking, and GPU CLUT depalettization.
4. **Phase 4 — `Nitro.Jit.IR` Acceleration & `BlockShadow`:** Connect `AllegrexIrFrontend` (with static VFPU prefix folding) to Nitro's shared x64 IR backend and enable O(1) `BlockShadow` dispatch.
5. **Phase 5 — Audio, Media Codecs & Polish:** Implement 32-voice `SasSynth`, ATRAC3/H.264 HLE playback, `sceUtility` save-data dialogs, live rewind (`RewindRingBuffer`), and optional LAN Ad-Hoc networking.
