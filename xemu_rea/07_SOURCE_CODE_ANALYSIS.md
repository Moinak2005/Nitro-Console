# 07 — Source Code Deep-Dive & Execution Trace (xemu)

**Analyzed Commit:** `fdffc507c77e8bb41431798aef0e628ce23bfa1f` (`2026-12-18`)

---

## 1. Master Source-to-Subsystem Reference Map

| Subsystem | Verified File Path | Key Classes / Symbols | Responsibility & Interactions |
| :--- | :--- | :--- | :--- |
| **Machine & Boot** | `hw/xbox/xbox.{h,c}`, `xbox_pci.{h,c}`, `eeprom_generation.{h,c}` | `xbox_flash_init`, `MAX_IDE_BUS` (`2`) | Wires 64/128 MB RAM, `0xFF000000` BIOS/MCPX ROMs, PCI devices, IDE HDD/DVD, PIT/RTC, SMBus |
| **CPU Virtualization** | `accel/{kvm,hvf,mshv,tcg}/`, `accel/accel-system.c` | Hypervisor vCPU loop / TCG JIT | Executes 32-bit x86 Pentium III natively via WHPX/KVM/HVF or software TCG |
| **NV2A Core & Blocks** | `hw/xbox/nv2a/{nv2a.c,nv2a_int.h,pmc.c,pfifo.c,pfb.c,pcrtc.c,ptimer.c,pramdac.c,pvideo.c}` | `NV2AState`, `DMAObject`, `nv_dma_load`, `nv_dma_map`, `nv2a_update_irq` | Modular NV2A MMIO register blocks, DMA push-buffer puller, VBlank & GPU timers |
| **NV2A PGRAPH & Shaders** | `hw/xbox/nv2a/pgraph/{pgraph.c,methods.h.inc,swizzle.c,texture.c,vertex.c}`, `pgraph/glsl/{vsh.c,vsh-prog.c,vsh-ff.c,psh.c,geom.c}` | `PGRAPHState`, `vsh-prog`, `psh` | Kelvin 3D method execution, 128-bit VSH decompiler, 8-stage Register Combiners → GLSL |
| **NV2A Vulkan Backend** | `hw/xbox/nv2a/pgraph/vk/{renderer.c,shaders.c,draw.c,surface.c,surface-compute.c,texture.c,reports.c,display.c}` | Vulkan PGRAPH renderer | Compiles GLSL → SPIR-V, manages UMA cached surfaces, compute deswizzling, occlusion queries |
| **MCPX APU & VP** | `hw/xbox/mcpx/apu/{apu.c,apu_int.h}`, `apu/vp/{vp.c,adpcm.h,hrtf.h,svf.h}`, `hw/xbox/mcpx/aci.c` | `MCPXAPUState`, `MCPXAPUVPState`, `MCPXAPUGPState`, `MCPXAPUEPState` | 256-voice hardware synth (Xbox ADPCM, SVF, 3D HRTF) + AC'97 DMA output |
| **MCPX DSP56300** | `hw/xbox/mcpx/apu/dsp/{dsp.c,dsp_jit.c,dsp_dma.c,gp_ep.c}` | DSP56300 JIT & DMA | Emulates dual 24-bit Motorola DSP56300 (`GP` effects + `EP` encode) |
| **SMBus & Video Encoders** | `hw/xbox/{amd_smbus.c,smbus_xbox_smc.c,smbus_cx25871.c,smbus_fs454.c,smbus_xcalibur.c,smbus_adm1032.c}` | SMC, Conexant/Focus/Xcalibur | Tray/LED/AV-pack control, video mode & field counter, temperature sensor, 256 B EEPROM |
| **USB XID & NVNet** | `hw/xbox/{xid.c,xid-gamepad.c,xblc.c}`, `hw/xbox/mcpx/nvnet/nvnet.c` | XID gamepad, NVNet MAC | Duke/Controller S input + rumble, Xbox Live Ethernet LAN/Insignia |

---

## 2. End-to-End Execution Trace: Boot → Ring-0 Game → NV2A PFIFO → Vulkan + MCPX APU

1. **Power-On & LLE Boot (`hw/xbox/xbox.c`):**
   - vCPU resets at `0xFFFFFFF0` inside the user-supplied 512 B MCPX Boot ROM, decrypts `2BL` from the Flash BIOS (`0xFF000000`), initializes PCI/SMBus/NV2A/IDE, loads the Xbox Kernel into 64 MB RAM, and launches `default.xbe` from the mounted `.xiso` on the IDE DVD-ROM.
2. **Native x86 Execution (`accel/`):**
   - The game executes directly in Ring 0 on the host x86-64 CPU via WHPX/KVM/HVF. All RAM reads/writes, SSE math, and Xbox Kernel calls run at native speed without leaving the hypervisor.
3. **Graphics Submission (`pfifo.c` → `pgraph/glsl/` → `pgraph/vk/`):**
   - Direct3D 8 (linked inside the `.xbe`) writes Kelvin 3D push-buffer commands into UMA RAM and updates the `PFIFO` `PUT` MMIO register (`0xFD000000` range), causing a quick WHPX MMIO exit that wakes the `PFIFO` puller thread.
   - `PGRAPH` decodes methods, translates programmable vertex shaders (`vsh-prog.c`) and 8-stage Register Combiners (`psh.c`) into GLSL → SPIR-V, deswizzles UMA textures via `surface-compute.c`, and submits Vulkan draw calls (`pgraph/vk/draw.c`).
4. **Audio Synthesis (`apu.c` → `vp.c` → `dsp_jit.c` → `aci.c`):**
   - Game audio writes voice descriptors into UMA RAM and rings the MCPX APU MMIO doorbell (`0xFE800000`).
   - Every 5.33 ms, the APU thread mixes active Xbox ADPCM/3D HRTF voices in `vp.c`, executes game-loaded DSP56300 effects microcode via `dsp_jit.c`, and streams 48 kHz PCM out through `aci.c`.
5. **VBlank & Input (`pcrtc.c`, `xid-gamepad.c`):**
   - At 59.94 Hz, `pcrtc.c` presents the Vulkan display framebuffer, updates the SMBus video-encoder field counter, and raises the NV2A VBlank IRQ; meanwhile USB OHCI polls `xid-gamepad.c` for controller state.
