# 01 — System Architecture Overview (xemu / Original Xbox)

**Research Subject:** xemu (`https://github.com/xemu-project/xemu.git`)
**Audited Commit:** `fdffc507c77e8bb41431798aef0e628ce23bfa1f` (`2026-12-18`)
**Target Console:** Microsoft Original Xbox (2001)
**Primary License:** `GPL-2.0` overall (QEMU-based; mixed `GPL-2.0+` / `LGPL-2.0+` / BSD / MIT per-file)

---

## 1. Original Xbox Hardware Architecture

Unlike Sony and Nintendo consoles built on custom RISC CPUs (MIPS/PowerPC), the Original Xbox is a **customized, locked-down x86 PC** centered on an NVIDIA nForce-derived chipset (**NV2A + MCPX**):

| Hardware Subsystem | Original Xbox Specification | xemu Emulation Strategy |
| :--- | :--- | :--- |
| **CPU** | Custom 32-bit x86 **Intel Pentium III** (Coppermine/Celeron, 733 MHz, 128 KB L2, MMX/SSE) | **Hardware Hypervisor** (WHPX/MSHV on Windows, KVM on Linux, HVF on macOS) or **TCG** software JIT fallback (`accel/`) |
| **GPU** | **NVIDIA NV2A** (GeForce 3 / NV20 derivative, 233 MHz, 2× programmable VSH + 8-stage Register Combiners) | Modular LLE register blocks (`hw/xbox/nv2a/`: `PMC`, `PFIFO`, `PGRAPH`, `PCRTC`, `PTIMER`) → GLSL → **Vulkan** / OpenGL |
| **Audio (APU)** | **NVIDIA MCPX APU** (SoundStorm): 256-voice **VP** + 2× **Motorola DSP56300** (`GP` & `EP`) + AC'97 (`ACI`) | Full LLE Voice Processor (`vp/`) + **DSP56300** interpreter/JIT (`dsp/dsp_jit.c`) + `aci.c` |
| **Memory** | **64 MB DDR SDRAM** Unified Memory Architecture (UMA; 128 MB on devkits) | Flat 64/128 MB guest RAM shared directly by CPU, NV2A, and MCPX DMA (`MemoryRegion`) |
| **Chipset & I/O** | PCI bus, Dual IDE (HDD FATX + DVD-ROM XISO), USB OHCI (`XID` gamepads), **NVNet** Ethernet, **SMBus** (SMC, Video Encoder, EEPROM), ACPI, PIT, RTC | Full PC/Xbox LLE chipset emulation (`hw/xbox/xbox.c`, `xbox_pci.c`, `amd_smbus.c`, `xid.c`, `nvnet/`) |
| **OS & Boot** | Minimal Windows-NT-derived Xbox Kernel stored in Flash BIOS ROM (`0xFF000000`) + 512 B MCPX Boot ROM | **100% LLE Boot** executing user-supplied MCPX + BIOS ROM + virtual FATX HDD + auto-generated EEPROM |

---

## 2. Why xemu Introduces a New Paradigm for Nitro Console

Every console analyzed so far (PS1, PS2, PS3, PSP, GameCube/Wii) required **cross-ISA software dynamic recompilation** (MIPS/PowerPC → x86-64). Original Xbox introduces **Hardware-Assisted Virtualization (Hypervisor Execution)** and **Full-System PC Chipset LLE**:

1. **Zero-JIT Native x86 Virtualization (`Nitro.Cpu::HypervisorBackend`):** On Windows x86-64, Nitro Console can run Original Xbox's 32-bit x86 guest code **directly on the host CPU** via the built-in **Windows Hypervisor Platform (`WHPX` — `WinHvPlatform.dll`)**, exiting to Nitro only on MMIO/PIO/HLT/IRQ traps—achieving near-100% native CPU speed with minimal code complexity, while falling back to a software x86 JIT only when virtualization is disabled.
2. **Modular Hardware-Block GPU Architecture (`NV2A`):** xemu's clean separation of `PFIFO` (DMA push-buffer), `PGRAPH` (state + shader gen), `PFB` (tiling), `PCRTC` (scanout), and `PTIMER` cleanly mirrors real NVIDIA GPU architecture and shares design DNA with PS3's NV47 RSX.
3. **Full LLE Hardware-Bus Emulation vs. HLE Kernel:** Because Xbox games link directly against the Xbox Kernel inside the Flash BIOS and talk directly to NV2A push-buffers and MCPX APU registers, **full LLE** yields vastly higher compatibility than HLE (such as Cxbx-Reloaded) at the cost of requiring user-supplied MCPX + BIOS ROMs.
