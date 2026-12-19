# 10 — Nitro Console Implementation Blueprint (`Nitro.Xbox`)

## 1. Host Integration & On-Demand Session Lifecycle

Nitro Console's existing C#/.NET Windows application remains unchanged as the host shell. When the user selects an **Original Xbox** title:
1. Nitro Console loads `NitroCore.Xbox.dll` (native C++20) via the shared `IConsoleCore` C ABI—leaving PS1, PS2, PS3, PSP, GC/Wii, and all other console profiles completely unloaded.
2. `NitroCore.Xbox.dll` instantiates a scoped `XboxSession`, creates a **Windows Hypervisor Platform (`WHPX`)** partition via `Nitro.Cpu::HypervisorBackend`, maps 64 MB (or 128 MB) UMA RAM + user-supplied MCPX Boot ROM & Flash BIOS (`0xFF000000`), mounts the virtual FATX HDD and `.xiso` DVD image, and attaches to `Nitro.Gfx` (Vulkan/D3D12) and `Nitro.Audio` (WASAPI/XAudio2).
3. On session exit, `NitroCore.Xbox.dll` halts the WHPX vCPU, joins the NV2A and MCPX APU threads, flushes the virtual FATX HDD and shader cache, destroys the WHPX partition, and unloads cleanly.

---

## 2. Technology & Language Strategy per Subsystem

| Subsystem | Recommended Tech | Rationale |
| :--- | :--- | :--- |
| **Host App Bridge & Setup** | C# / .NET (`IConsoleCore` P/Invoke) | Connects existing Nitro Console UI, user-supplied MCPX/BIOS path wizard, virtual FATX HDD manager, and gamepad mapping |
| **Pentium III x86 Execution** | **Windows Hypervisor Platform (`WHPX` — `WinHvPlatform.dll`)** via C++20 | Native Windows API (zero GPL code, zero kernel drivers); executes 32-bit x86 + SSE + paging directly on host silicon at ~100% native speed |
| **Fallback Software x86 CPU** | Clean-room C++20 interpreter / `Nitro.Jit.IR` x86 frontend (optional) | Only activated on Windows systems where Hyper-V / WHPX is disabled in BIOS/Windows Features |
| **NV2A GPU & Shader Gen** | C++20 (`PMC`/`PFIFO`/`PGRAPH`/`PCRTC`) → **`Nitro.Gfx`** (Vulkan/D3D12) + `AsyncShaderCompiler` | Translates NV2A 128-bit VSH + 8-stage Register Combiners to SPIR-V/DXIL with `UmaSurfaceCache` + compute deswizzling |
| **MCPX APU & DSP56300** | C++20 (`VpSynth` + `Dsp56300Jit` via Xbyak/AsmJit) → `Nitro.Audio` | 256-voice ADPCM/SVF/HRTF mixer + fast x64 JIT for dual Motorola DSP56300 audio cores |
| **PC/Xbox Chipset & Storage** | Clean-room C++20 (`Nitro.Bus::PciBus`, `PortIoBus`, `BlockDevice`) | PCI, IDE/ATA (FATX + `.xiso`), USB OHCI (`XID`), SMBus (SMC/Video Encoders/EEPROM), PIC/PIT/RTC/ACPI, NVNet |

---

## 3. Proposed Module Layout (`Nitro.Xbox`)

```text
Nitro.Xbox/
├── Core/
│   ├── XboxConsoleCore.{h,cpp}       # IConsoleCore C ABI & zero-singleton XboxSession
│   ├── XboxMemory.{h,cpp}            # 64/128 MB UMA RAM + WHPX GPA mapping + 0xFF000000 ROM
│   └── XboxCpuWhpx.{h,cpp}           # WHPX vCPU loop, MMIO/PIO exit dispatch, 8259A PIC IRQ injection
├── Nv2a/
│   ├── Nv2aDevice.{h,cpp}            # PMC, PFIFO (RAMHT/RAMFC/DMAObject), PFB, PCRTC, PTIMER, PRAMDAC
│   ├── Nv2aPgraph.{h,cpp}            # Kelvin 3D class 0x0097 state & method dispatch
│   ├── Nv2aShaderGen.{h,cpp}         # 128-bit VSH decompiler + 8-stage Register Combiners -> SPIR-V/DXIL
│   └── Nv2aSurface.{h,cpp}           # Bridges UMA dirty-page tracking & compute deswizzling to Nitro.Gfx
├── Mcpx/
│   ├── ApuCore.{h,cpp}               # MCPX APU MMIO & 5.33 ms audio thread + AC'97 ACI
│   ├── VoiceProcessor.{h,cpp}        # 256-voice Xbox ADPCM, SVF, 3D HRTF mixer
│   ├── Dsp56300.{h,cpp}              # Dual GP/EP 24-bit Motorola DSP56300 interpreter + x64 JIT
│   └── Nvnet.{h,cpp}                 # nForce Ethernet MAC (LAN System Link)
└── Chipset/
    ├── XboxPciAndAcpi.{h,cpp}        # PCI bus, ACPI PM timer, 8254 PIT, MC146818 RTC
    ├── SmbusDevices.{h,cpp}          # SMC, Conexant/Focus/Xcalibur encoders, auto EEPROM generator
    ├── IdeStorage.{h,cpp}            # Dual IDE (virtual FATX HDD + .xiso DVD-ROM)
    └── UsbXid.{h,cpp}                # USB OHCI + XID Duke/Controller S gamepad bridge
```

---

## 4. Phased Implementation Roadmap

1. **Phase 1 — WHPX Partition, Chipset & Cromwell BIOS Boot:** Stand up `XboxCpuWhpx`, 64 MB UMA RAM, PCI/PIC/PIT/RTC/SMBus/ACPI, and boot the open-source **Cromwell** BIOS to serial/framebuffer output—verifying clean WHPX execution without any proprietary ROMs.
2. **Phase 2 — IDE Storage (`.xiso` + FATX) & Retail Boot Verification:** Implement IDE/ATA, virtual FATX HDD, auto-generated EEPROM, and USB OHCI `XID` input to boot user-supplied MCPX + BIOS ROMs into dashboard/homebrew `.xbe` titles.
3. **Phase 3 — NV2A `PFIFO`/`PGRAPH` & Shader Pipeline:** Implement Kelvin 3D methods, 128-bit VSH decompiler, 8-stage Register Combiners → `Nitro.Gfx` (Vulkan/D3D12), `UmaSurfaceCache`, and `PCRTC` 59.94 Hz VBlank.
4. **Phase 4 — MCPX APU (`VoiceProcessor` + `Dsp56300`):** Implement `ACI` + `VoiceProcessor` (ADPCM/SVF/HRTF) for game audio, then add `Dsp56300` interpreter + x64 JIT for full `GP`/`EP` effects.
5. **Phase 5 — Compatibility & Networking:** Add NV2A occlusion queries, compute deswizzling optimizations, `NVNet` LAN System Link, and full-VM save-states.
