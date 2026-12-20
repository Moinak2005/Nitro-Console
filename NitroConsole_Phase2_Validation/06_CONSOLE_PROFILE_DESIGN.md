# 06 — Independent Console Profile Design (8 Profiles + Switch 2 Separation)

**Purpose:** Define each of Nitro Console's 8 independent hardware profiles—including **exact boot & user-supplied firmware requirements** (never conflating "zero-BIOS" with "zero firmware assets") and the strict separation of **Switch 1 (`Nitro.Switch`)** from **experimental Switch 2 (`Nitro.Switch2`)**.

> **Profile Loading Rule:** *Only the selected console profile DLL is loaded into memory during an emulation session. Other profile DLLs remain installed but unloaded.*

---

## 1. Boot & User-Supplied Firmware Requirements Matrix

| Profile DLL | Mandatory User-Supplied Boot Firmware | Optional User-Supplied Assets | Boot Architecture |
| :--- | :--- | :--- | :--- |
| **`NitroCore.PS1.dll`** | **512 KB PS1 BIOS ROM** (`SCPH-*.bin`) | None | Full LLE hardware boot from `0xBFC00000` (fast-boot option skips intro) |
| **`NitroCore.PS2.dll`** | **4 MB PS2 BIOS ROM** (`SCPH-*.bin`) | HDD image for HDD-enabled titles | Full LLE hardware boot of EE + IOP from BIOS ROM |
| **`NitroCore.PS3.dll`** | **Official `PS3UPDAT.PUP`** (extracts `/dev_flash/sys/external/*.sprx` & fonts) | Legally dumped decrypted/user-keyed game media | HLE Lv2 Kernel + Hybrid HLE/LLE `.sprx` module loading |
| **`NitroCore.PSP.dll`** | **None required to boot commercial games** | Optional PSP system fonts (`flash0:/font`) for exact Japanese/symbol glyph parity | 100% HLE NID-linked PSP Kernel (`sceKernel*`) |
| **`NitroCore.GCWii.dll`** | **None required to boot commercial GC/Wii discs** | Optional GameCube IPL ROM (intro/fonts) or user Wii NAND backup (Wii System Menu & Mii data) | HLE BS2 booter (GC) + HLE Starlet `IOS` microkernel (Wii) |
| **`NitroCore.Xbox.dll`** | **512 B MCPX Boot ROM + Flash BIOS ROM** (256 KB–1 MB; or open-source **Cromwell** BIOS for homebrew) | Auto-generated clean 256 B virtual EEPROM + empty virtual FATX HDD | Full LLE x86 reset-vector boot from `0xFFFFFFF0` |
| **`NitroCore.Xbox360.dll`** | **None required to boot standard `.xex`/`.iso` titles** | Optional system avatar/dashboard assets if supported later | 100% HLE NT-derived `xboxkrnl` + `xam` ordinal kernel |
| **`NitroCore.Switch.dll`** | **User-dumped console keys (`prod.keys`)** for encrypted retail titles *(none needed for `libnx` `NRO`/`NSO` homebrew)* | Optional Switch 1 system firmware archives (shared system fonts, Mii data, time-zone DB) | 100% HLE Horizon OS microkernel + CMIF services |

---

## 2. Independent Profile Specifications

### 1. `Nitro.PS1` (`NitroCore.PS1.dll`)
- **Hardware Owned:** MIPS R3000A (33.8688 MHz), GTE (COP2), GP0/GP1 1 MB VRAM GPU (+ CPU software renderer), 24-voice SPU + 512 KB Sound RAM, 7-channel DMAC, CD-ROM drive, DualShock/Memory Cards.
- **NitroCore Services Used:** `CycleEventScheduler`, `Nitro.Jit.IR` + `BlockShadow`, `Nitro.Memory` (4 GB flat), `Nitro.Gfx` (Vulkan/D3D12 + `SoftwareFramePresenter`), `Nitro.Audio`, `Nitro.State` (Rewind), `DiscIO` (`CUE`/`BIN`/`CHD`).

### 2. `Nitro.PS2` (`NitroCore.PS2.dll`)
- **Hardware Owned:** Emotion Engine R5900 (294.912 MHz, 128-bit MMI, non-IEEE FPU), dedicated **microVU** JIT (`VU0`/`VU1` + MTVU), Graphics Synthesizer 4 MB eDRAM (+ MTGS + runtime-dispatched AVX2/SSE2 Software GS with scalar reference fallback), IOP (36.864 MHz R3000A + 48-voice SPU2), 10-channel DMAC, VIF/GIF/IPU/SIF.
- **NitroCore Services Used:** `CycleEventScheduler` (8:1 EE:IOP), `Nitro.Jit.IR`, `SpscRingBuffer`, `Nitro.Memory` (4 GB EE + 2 MB IOP), `Nitro.Gfx` (capability-gated ROV/interlock paths with validated multi-pass or software fallback + `SoftwareFramePresenter`), `Nitro.Audio`, `DiscIO` (`ISO`/`CHD`).

### 3. `Nitro.PS3` (`NitroCore.PS3.dll`)
- **Hardware Owned:** **Two separate CPU pipelines**: (a) Cell PPU (PPC64 + VMX → LLVM AOT disk cache / interpreter), (b) 6× Cell SPUs (128×128-bit SIMD + 256 KB LS → fast x64 JIT + cached LLVM blocks) + MFC DMA/mailboxes; RSX NV47 FIFO/flattener/VP/FP/ZCULL; HLE Lv2 Kernel (1024 syscalls) + hybrid LLE `.sprx`; `cellAudio` 256-sample mixer.
- **NitroCore Services Used:** `HostWallClock` (79.8 MHz), `ExclusiveMonitorFramework` (128B line + `SPU_EVENT_LR`), `Nitro.Memory` (Dual Guest+Sudo 4 GB), `Nitro.Jit.Llvm`, `Nitro.Gfx` (`ShaderIr` + Async Uber-Shader Interpreter), `HandleTable`, `VfsManager`.

### 4. `Nitro.PSP` (`NitroCore.PSP.dll`)
- **Hardware Owned:** Allegrex MIPS32R2 (1–333 MHz) + 128-reg VFPU (prefix state machine) + optional slice-interleaved `MeCore`; GE 256-reg display lists (2 MB VRAM, Bezier/Spline, CLUT, Software GE fallback); HLE NID Kernel (`sceKernel*`, `sceGe`, `sceDisplay`, `sceSas` 32-voice synth, ATRAC3/AVC HLE).
- **NitroCore Services Used:** `CycleEventScheduler` (fractional `usToCycles`), `Nitro.Jit.IR` + `BlockShadow`, `Nitro.Memory` (Masked 1 GB), `Nitro.Gfx` (`VertexJit` + `ShaderWriter`), `Nitro.State` (Rewind), `DiscIO` (`ISO`/`CSO`/`CHD`).

### 5. `Nitro.GCWii` (`NitroCore.GCWii.dll`)
- **Hardware Owned:** Gekko (486 MHz) / Broadway (729 MHz) PowerPC 750 + Paired Singles + `GQR0`–`7` + Write Gather Pipe (`0x0C008000`) + BAT/MMU; Flipper/Hollywood GX (16-stage TEV, 2 MB EFB, Bounding Box, Hybrid UberShaders + Software GX fallback); 81 MHz Macronix DSP (`DspHle` + `DspLle` JIT); Flipper MMIO (`PI`/`VI`/`MI`/`AI`/`DI`/`EXI`/`SI`) + Wii HLE Starlet `IOS` (`WII_IPC`, Wiimote).
- **NitroCore Services Used:** `CycleEventScheduler` (`TIMER_RATIO=12`, Single/Dual-Core `GpuSyncBarrier`), `Nitro.Memory` (Dual Physical+BAT 4 GB + VEH `FastmemBackpatcher`), `Nitro.Gfx` (`VertexJit` + `AsyncPipelineCompiler`), `DiscIO` (`ISO`/`GCM`/`WBFS`/`RVZ`).

### 6. `Nitro.Xbox` (`NitroCore.Xbox.dll`)
- **Hardware Owned:** Pentium III 733 MHz 32-bit x86 (Interpreter + **Spike-Decided** x86 JIT vs. `WHPX`/`MSHV` virtualization); NVIDIA NV2A (`PMC`/`PFIFO`/`PGRAPH`/`PFB`/`PCRTC`/`PTIMER`, 128-bit VSH + 8-stage Register Combiners); MCPX APU (256-voice ADPCM/SVF/HRTF + dual Motorola DSP56300 JIT + AC'97 `ACI`); PCI/IDE (FATX + `.xiso`)/USB OHCI (`XID`)/SMBus/NVNet.
- **NitroCore Services Used:** `HostWallClock`, `Nitro.Memory` (64/128 MB UMA + `PciBus`/`PortIoBus`), `Nitro.Gfx` (UMA dirty-page surface cache + compute deswizzle), `Nitro.Audio`, `BlockDevice` (virtual FATX HDD).

### 7. `Nitro.Xbox360` (`NitroCore.Xbox360.dll`)
- **Hardware Owned:** IBM Xenon (3 cores / 6 SMT threads, PPC64 + 128-reg VMX128); ATI Xenos (PM4 packets, 96-bit VLIW microcode, `MemExport`, 10 MB tiled EDRAM via capability-gated ROV or Native RT fallback); 256-context `XmaDecoder`; HLE NT Kernel (`xboxkrnl` + `xam` ordinals, XEX2/LZX loader).
- **NitroCore Services Used:** `HostWallClock` (50 MHz), `ExclusiveMonitorFramework` (Xenon LL/SC), `Nitro.Jit.HIR` (13-pass SSA), `Nitro.Memory` (4 GB Virtual + 512 MB Physical + VEH write-watch), `Nitro.Gfx` (Direct DXBC/SPIR-V + ROV/Interlock), `Nitro.Audio` (XAudio2).

### 8. `Nitro.Switch` (`NitroCore.Switch.dll` — Strictly Tegra X1 / Switch 1)
- **Hardware Owned:** 4-core ARM Cortex-A57 (`cores 0..3` @ 1.02 GHz, 19.2 MHz `CNTPCT_EL0`, NEON); NVIDIA Tegra X1 **Maxwell GM20B** (`Maxwell3D`, `KeplerCompute`, `MaxwellDMA`, `Fermi2D`, Maxwell MME Macro Engine — **excluding** Switch 2's TU104/GA10x `TuringMacroJit`), 40-bit GMMU + GOB tiling, 64-bit SASS; HLE Horizon OS microkernel + CMIF services (`nvdrv`, `vi`, `hid`, `audren`, `fs`, `am`); 5 ms ADSP + `libopus`.
- **NitroCore Services Used:** `HostWallClock` (19.2 MHz), `ExclusiveMonitorFramework` (ARMv8 64B `LDXR`/`STXR`), `Nitro.Jit.HIR` (or permissive `0BSD` Dynarmic) + AOT Precompile, `Nitro.Memory` (39-bit 512 GB sparse + 4 GB DRAM), `Nitro.Gfx` (Vulkan + SSA `ShaderRecompiler` direct SPIR-V + vendor workarounds).

### Separate Future Profile: `Nitro.Switch2` (Experimental — Out of Initial Scope)
- Explicitly quarantined from `Nitro.Switch`: 6+ CPU core topology (`cores 0..5`), Turing/Ampere-derived MME (`TU104/GA10x`), and Switch 2 OS/memory extensions remain a separate future research track and must **never** leak into `Nitro.Switch`.

---

## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes any fixed AVX2 assumption in profile-specific software renderers.

### Host CPU fallback
The PS2 software GS and any other SIMD-optimized software renderer must use runtime dispatch: AVX2 only when CPU and OS state support it, SSE2 as the x86-64 baseline, and a scalar/reference path. A profile must not require FMA3 merely because AVX2 is available. Define guest-visible floating-point behavior and test optimized paths against the reference renderer.

### Switch source interpretation
`Nitro.Switch` remains the Switch 1 Tegra X1 profile with its guest application core topology represented as cores 0–3. The cited Lichii source has a six-core emulation setup (`NUM_CPU_CORES = 6`) because it also handles Switch 2 titles; its comments distinguish Switch 1 title usage from Switch 2 usage. This source detail does not merge Switch 2 hardware into the Switch 1 profile. Keep `Nitro.Switch2` quarantined and deferred.
