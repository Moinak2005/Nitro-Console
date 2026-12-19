# 04 — Memory Architecture, vTLB, Fastmem & Dual DMACs

**Research Subject:** PCSX2 (`pcsx2/MemoryTypes.h`, `pcsx2/vtlb.{h,cpp}`, `pcsx2/Dmac.{h,cpp}`, `pcsx2/IopMem.{h,cpp}`, `pcsx2/IopDma.{h,cpp}`, `pcsx2/Sif*.{h,cpp}`)  
**Target Console:** Sony PlayStation 2

---

## 1. Dual Physical Address Spaces (EE vs. IOP)

Because the PS2 houses two independent CPUs with separate main memories, PCSX2 models **two distinct address spaces** bridged by the SIF (`SIF0`/`SIF1`/`SIF2`) and SBUS:

### 1.1 Emotion Engine (EE) Physical Address Map (`pcsx2/MemoryTypes.h`)
| Physical Address Range | Size | Description |
| :--- | :--- | :--- |
| `0x00000000`–`0x01FFFFFF` | 32 MB | EE Main RDRAM (`Ps2MemSize::MainRam`, expandable to 128 MB devkit) |
| `0x10000000`–`0x1000FFFF` | 64 KB | EE Hardware Registers (`eeHw`: Timers, IPU, GIF, VIF0/1, DMAC, INTC, SBUS) |
| `0x11000000`–`0x1100FFFF` | 64 KB | VU0 Micro (4 KB) & Data (4 KB) + VU1 Micro (16 KB) & Data (16 KB) |
| `0x12000000`–`0x12001FFF` | 8 KB | GS Privileged Registers (`PMODE`, `SMODE`, `DISPFB`, `CSR`, `IMR`, etc.) |
| `0x1C000000`–`0x1C1FFFFF` | 2 MB | IOP RAM window (accessible from EE via SBUS) |
| `0x1FC00000`–`0x1FFFFFFF` | 4 MB | Boot ROM (`BIOS`), plus `ROM1` (4 MB DVD Player) & `ROM2` (4 MB) |
| `0x70000000`–`0x70003FFF` | 16 KB | **EE Scratchpad RAM** (`Ps2MemSize::Scratch`, mapped via TLB `S` bit) |

### 1.2 IOP Physical Address Map (`pcsx2/IopHw.h`, `pcsx2/MemoryTypes.h`)
- **`0x00000000`–`0x001FFFFF`:** 2 MB IOP RAM (`Ps2MemSize::IopRam`, expandable to 8 MB).
- **`0x1F801000`–`0x1F808FFF`:** IOP Hardware MMIO (`SSBUS`, `SIO0`/`SIO2`, `INTC`, `IOP DMAC`, `IOP Timers`, `CDVD`, `SPU2` at `0x1F900000`/`0x1F801C00`, `USB` at `0x1F801600`, `FW` FireWire at `0x1F808400`, `DEV9`).
- **`0x1FC00000`–`0x1FFFFFFF`:** Shared 4 MB Boot ROM.

---

## 2. PCSX2's Virtual TLB (`vtlb`) & Fastmem Engine (`pcsx2/vtlb.{h,cpp}`)

Unlike PS1's fixed 3-bit segment masking, the PS2 R5900 has a **real 48-entry hardware TLB** (`struct tlbs` in `R5900.h:207-229`) supporting variable page sizes (`4 KB` to `16 MB`), kernel/supervisor/user segments, and TLB-mapped Scratchpad (`EntryLo0.S`).

PCSX2 implements **`vtlb`** (`pcsx2/vtlb.{h,cpp}`) to make virtual-to-physical translation near-zero-cost:
- **Two Flat Page Tables (`VTLB_PAGE_SIZE = 4096`):**
  - `VTLB_PMAP_ITEMS` (`512 MB / 4 KB = 131,072` entries) maps physical addresses to either a raw host RAM pointer (`VTLBPhysical::fromPointer`) or a negative-sign-bit MMIO handler ID (`VTLBPhysical::fromHandler`, up to `128` registered 8/16/32/64/128-bit handler sets).
  - `VTLB_VMAP_ITEMS` (`4 GB / 4 KB = 1,048,576` entries) caches `VTLBVirtual` entries pre-biased by `-vaddr` so that `entry.value + vaddr` directly yields the host pointer in a single addition, while setting the sign bit (`POINTER_SIGN_BIT`) if it's an MMIO handler!
- **Fastmem + Dynamic Backpatching (`vtlb_BackpatchLoadStore`, `vtlb_DynBackpatchLoadStore`):**
  - Mirrors the exact 4 GB OS virtual reservation technique we saw in DuckStation: JIT loads/stores optimistically access `[fastmem_base + guest_vaddr]`.
  - On page fault (MMIO, unmapped TLB page, or write-protected JIT code page), `vtlb_BackpatchLoadStore` resolves or backpatches the faulting host instruction to call the slow-path `vtlb` dispatcher (`vtlb_DynGenDispatchers`), preserving full 8/16/32/64/128-bit (`r128`) access widths.

---

## 3. Dual DMA Controllers & SIF Interconnect

### 3.1 EE 10-Channel DMAC (`pcsx2/Dmac.{h,cpp}`)
Operates on 128-bit quadwords (`QWC`) across **10 channels** (`VIF0`, `VIF1`, `GIF`, `IPU0` fromIPU, `IPU1` toIPU, `SIF0` fromIOP, `SIF1` toIOP, `SIF2` bidirectional, `SPR0` fromSPR, `SPR1` toSPR):
- **Transfer Modes (`LogicalTransferMode`):** `NORMAL_MODE` (contiguous), `CHAIN_MODE` (walks 128-bit `tDMA_TAG` lists supporting 8 tag IDs: `REFE`, `CNT`, `NEXT`, `REF`, `REFS`, `CALL`, `RET`, `END` with a 2-level call stack `ASR0`/`ASR1`), and `INTERLEAVE_MODE`.
- **Advanced Hardware Features:**
  - **MFIFO (`mfd_type`):** Circular ring buffer in EE RAM shared between CPU/SPR and `VIF1`/`GIF` (`DMAC_STAT_MEIS` empty interrupt).
  - **Stall Control (`sts_type` / `std_type`):** Synchronizes source channels (`SIF0`, `fromSPR`, `fromIPU`) against destination channels (`VIF1`, `GIF`, `SIF1`) via `STADR` so consumer DMAs never overtake producer DMAs (`DMAC_STAT_SIS`).

### 3.2 IOP 13-Channel DMAC (`pcsx2/IopDma.{h,cpp}`)
Extends the PS1's 7-channel DMA architecture to **13 channels** (adding `SPU2 Core 0` on DMA4, `SPU2 Core 1` on DMA7, `DEV9` on DMA8, `SIF0` on DMA9, `SIF1` on DMA10, `SIO2in` on DMA11, `SIO2out` on DMA12, alongside `CDVD` on DMA3 and PS1-compat channels).

### 3.3 SIF — Sub-system Interface (`pcsx2/Sif.{h,cpp}`, `Sif0.cpp`, `Sif1.cpp`, `sif2.cpp`)
- Connects EE and IOP via **128-word hardware FIFOs** (`FIFO_SIF_W = 128`) plus shared MSCOM/SMCOM/MSFLG/SMFLG mailbox registers.
- Notable hardware quirk documented in `Sif.h:53-80`: if the IOP transfers fewer than 1 QWC (4 words), hardware pads the remaining words with "junk data" from the previously completed quadword or EE/IOP DMA tags.

---

## 4. Proposed Nitro Console Memory Subsystem Extensions

1. **Extend `Nitro::Memory::VirtualMemoryArena` for Hardware TLBs:** Add a reusable `Nitro::Memory::SoftwareTlb` / `VtlbTable` layer (mapping 4 KB virtual pages to biased host pointers or negative-bit handler indices) on top of the 4 GB VEH fastmem arena built for PS1—directly reusable for **PS2, PSP, GameCube/Wii, Xbox, and Xbox 360**.
2. **PS2-Specific Bus & Dual DMACs:** Implement `Ps2EeBus` (with 48-entry R5900 TLB + 16 KB Scratchpad `S`-bit support), `Ps2EeDmac` (10 channels, Chain/CALL/RET, MFIFO, Stall Control), `Ps2IopBus` + `Ps2IopDmac` (13 channels), and `Ps2SifBridge`.
