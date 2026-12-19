# 12 — License, Legal & Code Reuse Audit (xemu)

**Audited Repository:** `https://github.com/xemu-project/xemu.git`
**Audited Commit:** `fdffc507c77e8bb41431798aef0e628ce23bfa1f` (`2026-12-18`)

---

## 1. Repository License Classification

- **Primary License (Verified in root `LICENSE` and `COPYING`):** **GNU General Public License, Version 2 (`GPL-2.0`)** overall as a QEMU derivative.
- **Per-File Licensing Mix:**
  - QEMU core and many device models are `GPL-2.0` or `GPL-2.0-or-later`.
  - Select Xbox machine files (e.g., `hw/xbox/xbox.c`) carry `LGPL-2.0-or-later` headers.
  - QEMU's Tiny Code Generator (`accel/tcg/`) is mostly BSD/MIT with some GPLv2 components.
- **Policy for Nitro Console:** **ZERO xemu or QEMU GPL/LGPL source code may be copied or adapted into Nitro Console.** All `Nitro.Xbox` components must be **independently engineered (clean-room)** using Microsoft's public **Windows Hypervisor Platform (`WHPX`)** API, open PC chipset specifications (PCI, IDE/ATA, 8259A, 8254, MC146818, OHCI, SMBus), public Motorola DSP56300 manuals, and open community Xbox/NV2A documentation (e.g., XboxDevWiki).

---

## 2. Architectural Ideas vs. Copyrighted Implementation

| Permitted (Unprotectable Ideas / Public Specs) | Prohibited (Protected GPL/LGPL Code) |
| :--- | :--- |
| Running 32-bit x86 Xbox guest code natively via Windows `WHPX` | Copying QEMU's `accel/`, `target/i386/`, or `hw/xbox/*` |
| Modular NV2A register-block decomposition (`PMC`/`PFIFO`/`PGRAPH`/`PCRTC`) | Copying `hw/xbox/nv2a/*` or `pgraph/glsl/*` |
| UMA dirty-page surface tracking + compute shader deswizzling | Copying `pgraph/vk/surface-compute.c` or `swizzle.c` |
| LLE MCPX APU (256-voice VP + dual DSP56300 JIT + AC'97 ACI) | Copying `hw/xbox/mcpx/apu/*` or `dsp_jit.c` |
| Auto-generating a clean virtual 256-byte EEPROM | Copying `eeprom_generation.c` or bundling retail ROMs |

---

## 3. Firmware, BIOS & DRM Compliance

- **Zero Bundled Proprietary Firmware:** Nitro Console must **never** bundle Microsoft's 512-byte MCPX Boot ROM, retail Xbox Flash BIOS images, or copyrighted Xbox Dashboard HDD dumps.
- **Clean-Room Verification & User Workflow:**
  - Use the open-source **Cromwell** BIOS and `nxdk` homebrew executables for automated testing and clean-room validation.
  - Require users to legitimately supply their own dumped MCPX Boot ROM, Flash BIOS, and legally owned `.xiso` disc images, while providing a clean tool to create an empty virtual FATX HDD and clean virtual EEPROM.
