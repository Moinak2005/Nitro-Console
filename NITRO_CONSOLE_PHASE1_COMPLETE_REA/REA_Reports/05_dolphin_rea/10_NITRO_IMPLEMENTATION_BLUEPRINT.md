# 10 — Nitro Console Implementation Blueprint (`Nitro.GCWii`)

## 1. Host Integration & On-Demand Session Lifecycle

Nitro Console's existing C#/.NET Windows application remains unchanged as the host shell. When the user selects a **GameCube** or **Wii** title:
1. Nitro Console loads `NitroCore.GCWii.dll` (native C++20) via `IConsoleCore` C ABI—never initializing PS1, PS2, PS3, PSP, or any other console profile.
2. `NitroCore.GCWii.dll` instantiates a zero-singleton `GcWiiSession` parameterized by `ConsoleMode` (`GameCube` vs. `Wii`), reserves the Dual Physical + Logical 4 GB `VirtualMemoryArena` (24 MB MEM1 + optional 64 MB MEM2 + 16 KB Locked Cache), configures `MultiClockScheduler` (486 MHz or 729 MHz, `TIMER_RATIO = 12`), and attaches to `Nitro.Gfx` (Vulkan/D3D12) and `Nitro.Audio` (WASAPI/Cubeb).
3. On session exit, `NitroCore.GCWii.dll` joins the optional Dual-Core GPU thread, flushes virtual Memory Cards / Wii NAND saves and `ShaderCache`, unmaps both 4 GB arenas, and destroys `GcWiiSession` with zero leaked state.

---

## 2. Technology & Language Strategy per Subsystem

| Subsystem | Recommended Tech | Rationale |
| :--- | :--- | :--- |
| **Host App Bridge & Metadata** | C# / .NET (`IConsoleCore` P/Invoke) | Connects existing Nitro Console UI, disc banner/title metadata, GC/Wiimote controller profiles, and Dual-Core toggle |
| **Gekko/Broadway CPU & Memory** | Native C++20 (`NitroCore.GCWii.dll`) | Dual Physical+Logical 4 GB arena, `MmioBus`, `GPFifo` 32-byte burst buffer, zero-singleton `GcWiiSession` |
| **PowerPC Dynamic Recompiler** | Shared **`PowerPcAnalyst`** + **`FastmemBackpatcher`** + x64 JIT (Xbyak/AsmJit) | Shares PowerPC flag-liveness and `movbe` fastmem backpatching with PS3/Xbox 360; uses XMM/FMA3 for Paired Singles |
| **GX GPU & Hybrid UberShaders** | C++20 → **`Nitro.Gfx`** (`AbstractGfx` Vulkan/D3D12) + **`VertexJit`** + **`AsyncShaderCompiler`** | Eliminates TEV compilation stutter via Hybrid UberShaders while supporting EFB peeks/pokes and SSBO Bounding Box |
| **Audio DSP** | C++20 **`DspHle`** (default) + **`DspLle`** (interpreter + fast x64 JIT) | Covers 95%+ of games at minimal CPU cost via HLE AX/Zelda ucodes, with full LLE compatibility for custom ucodes |
| **Wii Starlet IOS & Peripherals** | Clean-Room C++20 HLE (`Nitro.Kernel` `VfsManager` + `HandleTable`) | Zero-IPL/zero-NAND-required commercial boot, virtual GC Memory Cards, Wiimote/Bluetooth HID abstraction |

---

## 3. Proposed Module Layout (`Nitro.GCWii`)

```text
Nitro.GCWii/
├── Core/
│   ├── GcWiiConsoleCore.{h,cpp}      # IConsoleCore C ABI & zero-singleton GcWiiSession
│   ├── GcWiiMemoryMap.{h,cpp}        # Dual Physical + BAT-Mirrored Logical 4 GB Arena + MmioBus
│   └── GcWiiTiming.{h,cpp}           # 486/729 MHz MultiClockScheduler (TIMER_RATIO = 12)
├── Cpu/
│   ├── PowerPcState.{h,cpp}          # gpr[32], ps0/ps1, spr[1024], BATs, SRs, GQR0-7
│   ├── PowerPcInterpreter.{h,cpp}    # Reference Gekko/Broadway interpreter + MMU
│   └── PowerPcJit64.{h,cpp}          # Uses Nitro PowerPcAnalyst + FastmemBackpatcher + Paired Singles XMM
├── Gx/
│   ├── GpFifo.{h,cpp}                # 0x0C008000 Write Gather Pipe & Dual-Core GpuSyncBarrier
│   ├── GxRegisters.{h,cpp}           # CP / XF / BP / 16-stage TEV register state
│   ├── GxVertexLayout.{h,cpp}        # Feeds Nitro.Gfx::VertexJit
│   ├── GxShaderGen.{h,cpp}           # Specialized TEV/XF shader gen + Hybrid UberShader fallback
│   └── GxFramebuffer.{h,cpp}         # 2 MB EFB, XFB scanout, SSBO BoundingBox, tiled TextureDecoder
├── Dsp/
│   ├── DspInterface.{h,cpp}          # Mailboxes, ARAM 16 MB DMA, AI 32/48 kHz bridge
│   ├── DspHle.{h,cpp}                # Clean-room AX / Zelda / Card / GBA microcode HLE
│   └── DspLle.{h,cpp}                # 16-bit Macronix DSP interpreter + optional JIT
├── Hw/
│   ├── Peripherals.{h,cpp}           # PI, VI, MI, AI, DI, EXI (MemCard/RTC), SI (GCPad)
│   └── WiiIos/                       # HLE Starlet IOS (WII_IPC, /dev/fs, /dev/es, /dev/di, /dev/usb, Wiimote)
└── Media/
    └── GcWiiDisc.{h,cpp}             # ISO/GCM/WBFS/RVZ reader + HLE BS2 zero-IPL booter
```

---

## 4. Phased Implementation Roadmap

1. **Phase 1 — Zero-Singleton Core, Dual 4 GB Arena & PowerPC Interpreter:** Stand up `GcWiiSession`, `m_physical_base` + `m_logical_base`, `MultiClockScheduler`, HLE BS2 `.dol` loader, and Gekko/Broadway interpreter passing CPU/Paired-Singles tests.
2. **Phase 2 — Flipper MMIO, `GPFifo`, & GX Fixed-Function Renderer:** Implement `PI`/`VI`/`DI`/`EXI`/`SI`, `GPFifo`, `GxVertexLayout` (`VertexJit`), `GxFramebuffer` (EFB/XFB), and specialized TEV shaders on `Nitro.Gfx` (Vulkan/D3D12).
3. **Phase 3 — `PowerPcJit64` + VEH Backpatching & Hybrid UberShaders:** Enable `PowerPcAnalyst`, `FastmemBackpatcher`, XMM Paired Singles, Dual-Core `GpuSyncBarrier`, and `AsyncShaderCompiler` + TEV UberShaders.
4. **Phase 4 — Audio DSP (HLE + LLE):** Implement `DspHle` (AX/Zelda) + `AudioCommon` mixing, then add `DspLle` for custom-microcode games.
5. **Phase 5 — Wii Expansion (`Mode::Wii`):** Activate 729 MHz clock, 64 MB `MEM2`, `WII_IPC`, HLE `WiiIos` (`/dev/fs`, `/dev/es`, `/dev/di`, `/dev/usb`), and Wiimote input emulation.
