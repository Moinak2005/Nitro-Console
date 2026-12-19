# 04 — Memory Architecture & Unified Memory (UMA) (xemu / Original Xbox)

## 1. Original Xbox Physical Memory Map (32-Bit x86 + UMA)

Because the Original Xbox is a customized x86 PC with Unified Memory Architecture (UMA), its 32-bit physical address space follows standard PC PCI/BIOS conventions while sharing a single 64 MB RAM pool between the Pentium III CPU, NV2A GPU, and MCPX APU:

| Physical Address Range | Size | Hardware Region | Access Path |
| :--- | :--- | :--- | :--- |
| `0x00000000` – `0x03FFFFFF` | **64 MB** | **Main DDR SDRAM (UMA)** (`128 MB` up to `0x07FFFFFF` on devkits/Chihiro) | Shared by CPU, NV2A (`PFIFO`/surfaces), MCPX APU, IDE DMA |
| `0xF0000000` – `0xF3FFFFFF` | 64 MB | **NV2A Contiguous Framebuffer Alias (BAR1)** | Direct tiled/linear GPU aperture into UMA RAM |
| `0xFD000000` – `0xFDFFFFFF` | 16 MB | **NV2A MMIO Registers (BAR0)** | `PMC`, `PFIFO`, `PGRAPH`, `PFB`, `PCRTC`, `PTIMER`, `PRAMDAC` |
| `0xFE800000` – `0xFE87FFFF` | 512 KB | **MCPX APU MMIO Registers** | Voice Processor (`VP`), `GP`/`EP` DSP56300, DMA |
| `0xFEC00000` – `0xFEC00FFF` | 4 KB | **AC'97 Audio Codec Interface (`ACI`)** | PCM/SPDIF DMA descriptors |
| `0xFED00000` – `0xFED09FFF` | 40 KB | **USB OHCI Controllers (2×)** | `XID` gamepads & USB peripherals |
| `0xFEF00000` – `0xFEF003FF` | 1 KB | **NVNet Ethernet Controller** | DMA ring descriptors & MAC registers |
| `0xFF000000` – `0xFFFFFFFF` | 16 MB | **Flash BIOS ROM Window** (`256 KB`–`1 MB` mirrored) | Reset vector at `0xFFFFFFF0` (overlaid by 512 B MCPX Boot ROM at power-on) |

### Port I/O Space (x86 `IN`/`OUT`)
- `0x0020`/`0x00A0`: Dual 8259A PICs (Interrupt Controllers)
- `0x0040`–`0x0043`: 8254 Programmable Interval Timer (PIT)
- `0x0070`–`0x0071`: MC146818 Real-Time Clock (RTC) / CMOS
- `0x01F0`–`0x01F7`: Primary IDE/ATA Controller (HDD + DVD-ROM)
- `0x0CF8`/`0x0CFC`: PCI Configuration Space Address/Data
- `0x8000`–`0x80FF`: Xbox ACPI Power Management & Timer (`acpi_xbox.c`)
- `0xC000`–`0xC0FF`: AMD/NVIDIA SMBus Controller (`amd_smbus.c`)

---

## 2. Address Translation & Memory Mapping in xemu (`hw/xbox/xbox.c`, `xbox_pci.c`)

- **x86 Hardware Paging:** The Xbox Kernel enables standard 32-bit x86 paging (`CR0.PG = 1`, `CR3`), typically identity-mapping lower RAM (`0x00000000`) and mapping `0x80000000` → physical `0x00000000` (cached kernel space) plus contiguous allocations (`MmAllocateContiguousMemory`).
- **Under WHPX / KVM / HVF:** The host CPU's hardware MMU + EPT/NPT handles guest x86 paging **automatically in silicon**—Nitro Console never needs a software TLB for Original Xbox when running under WHPX!
- **Under Software TCG:** QEMU's SoftMMU walks guest x86 page tables on TLB miss and caches translations per 4 KB page.
- **DMA & UMA Coherence (`nv_dma_map`, `pgraph/surface.h`):**
  - NV2A `PFIFO`, MCPX APU, IDE, and NVNet read/write directly into the host pointer backing the 64 MB guest RAM block.
  - To detect CPU modifications to GPU-cached textures or render targets inside the shared 64 MB RAM, xemu uses **page dirty-bitmap tracking** (via hypervisor dirty-logging or memory-region write protection) and flushes/downloads surfaces on demand.

---

## 3. Nitro Console Memory Architecture Takeaway

Original Xbox's memory footprint is tiny (**64 MB** RAM, 128 MB optional) and maps straight into **WHPX Guest Physical Memory (`WHvMapGpaRange`)**:
- `Nitro.Memory::VirtualMemoryArena` simply registers the 64 MB host buffer with `WHvMapGpaRange` (Read/Write/Execute) while leaving MMIO ranges (`0xFD000000`, `0xFE800000`, etc.) unmapped in EPT so the hypervisor traps directly into Nitro's shared `MmioBus`.
- Dirty-page tracking for NV2A UMA surfaces reuses the exact same `VirtualProtect` / write-watch dirty-page mechanism designed for PS3's RSX!
