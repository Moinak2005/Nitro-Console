# 04 — Memory Architecture, Address Mapping & DMA

**Research Subject:** DuckStation (`src/core/bus.{h,cpp}`, `src/core/dma.{h,cpp}`, `src/util/page_fault_handler.{h,cpp}`)  
**Target Console:** Sony PlayStation 1

---

## 1. Physical & Virtual Memory Map (`src/core/bus.h`, `src/core/cpu_types.h`)

The MIPS R3000A in the PS1 has **no TLB**. Virtual-to-physical translation is a fixed 3-bit mask of the upper address bits across four segments (`CPU::Segment` in `cpu_types.h:20-26`):
- **`KUSEG` (`0x00000000`–`0x7FFFFFFF`):** Cached, user/kernel accessible. Physical = `vaddr & 0x1FFFFFFF`.
- **`KSEG0` (`0x80000000`–`0x9FFFFFFF`):** Cached, kernel-only. Physical = `vaddr & 0x1FFFFFFF`.
- **`KSEG1` (`0xA0000000`–`0xBFFFFFFF`):** Uncached, kernel-only. Physical = `vaddr & 0x1FFFFFFF` (used for BIOS boot at `0xBFC00000` and MMIO registers at `0xBF801xxx`).
- **`KSEG2` (`0xC0000000`–`0xFFFFFFFF`):** Unmapped except for the internal CPU Cache Control register at `0xFFFE0130`.

### 1.1 Physical Address Space Layout (`src/core/bus.h:20-78`)

| Physical Base | Size | Mirroring / Notes | Component |
| :--- | :--- | :--- | :--- |
| `0x00000000` | `0x00200000` (2 MB) | Mirrored across first 8 MB (`0x00000000`–`0x007FFFFF`); expandable up to 16 MB (`RAM_MAX_SIZE`) | Main RAM |
| `0x1F000000` | `0x00800000` (8 MB) | Parallel I/O / Expansion Region 1 (`EXP1_BASE`) | PIO / Cheat Carts |
| `0x1F800000` | `0x00000400` (1 KB) | Cached segments only (`KUSEG`/`KSEG0`), not accessible via `KSEG1` | CPU Scratchpad |
| `0x1F801000` | `0x00000040` (64 B) | 9 registers (`MEMCTRL_REG_COUNT = 9`): EXP1/2/3/BIOS/SPU/CDROM delay & size | Memory Control 1 |
| `0x1F801040` | `0x00000010` (16 B) | Joypad / Memory Card serial interface (`PAD_BASE`) | PAD (SIO0) |
| `0x1F801050` | `0x00000010` (16 B) | Link Cable serial interface (`SIO_BASE`) | SIO (SIO1) |
| `0x1F801060` | `0x00000010` (16 B) | RAM Size & Mirroring configuration (`MEMCTRL2_BASE`) | Memory Control 2 |
| `0x1F801070` | `0x00000010` (16 B) | `I_STAT` (`+0x0`), `I_MASK` (`+0x4`) | Interrupt Controller |
| `0x1F801080` | `0x00000080` (128 B) | 7 channels × 16 B (`+0x00`..`+0x6F`) + `DPCR` (`+0x70`) + `DICR` (`+0x74`) | DMA Controller |
| `0x1F801100` | `0x00000040` (64 B) | 3 timers × 16 B (Current, Mode, Target) | Hardware Timers |
| `0x1F801800` | `0x00000010` (16 B) | 4-byte banked ports (Index 0–3) | CD-ROM Controller |
| `0x1F801810` | `0x00000010` (16 B) | `GP0`/`GPUREAD` (`+0x0`), `GP1`/`GPUSTAT` (`+0x4`) | GPU |
| `0x1F801820` | `0x00000010` (16 B) | Command/Data (`+0x0`), Control/Status (`+0x4`) | MDEC |
| `0x1F801C00` | `0x00000400` (1 KB) | 24 voices + main volume + reverb + transfer control | SPU |
| `0x1F802000` | `0x00002000` (8 KB) | Expansion Region 2 (`EXP2_BASE`, DUART/POST/debug) | EXP2 |
| `0x1FA00000` | `0x00200000` (2 MB) | Expansion Region 3 (`EXP3_BASE`) | EXP3 |
| `0x1FC00000` | `0x00080000` (512 KB) | Mirrored across 4 MB (`BIOS_MIRROR_SIZE = 0x400000`) | BIOS ROM |
| `0xFFFE0130` | 4 B | `KSEG2` only; `CPU::CacheControl` | Cache Control |

### 1.2 Address Translation Example
- Guest reads `0x80012340` (`KSEG0` cached RAM):
  1. Upper 3 bits `100b` → `KSEG0` (cached, kernel).
  2. Physical address = `0x80012340 & 0x1FFFFFFF = 0x00012340`.
  3. Masked against `g_bus.ram_mask` (`0x001FFFFF` for 2 MB) → offset `0x12340` in `g_bus.ram`.
- Guest writes `0xA0000000 + 0x1F801810 = 0xBF801810` (`KSEG1` uncached MMIO):
  1. Upper 3 bits `101b` → `KSEG1` (uncached).
  2. Physical address = `0x1F801810` → dispatches to `GPU::WriteRegister(0x0, value)` (`GP0`).

---

## 2. DuckStation's Dual-Tier Memory Dispatch (`src/core/bus.{h,cpp}`)

DuckStation implements three complementary access mechanisms optimized for interpreter, LUT-fastmem, and mmap-fastmem modes:

1. **Two-Level Handler LUT (`GetMemoryHandlers(bool isolate_cache)`):**
   - Top level indexes 1 MB regions (`MEMORY_LUT_REGION_SHIFT = 20`).
   - Second level indexes 4 KB pages (`MEMORY_LUT_PAGE_SHIFT = 12`, 256 pages/region), separated by access size (Byte/Halfword/Word) and direction (Read/Write) via `OffsetHandlerArray()`.
   - Swapping `SR.IsC` (Isolate Cache) instantaneously switches `CPU::g_state.memory_handlers` to a separate table routing writes to I-Cache instead of RAM.

2. **MMap 4 GB Fastmem Arena (`ENABLE_MMAP_FASTMEM`, `FASTMEM_ARENA_SIZE = 0x100000000`):**
   - Reserves a contiguous 4 GB virtual address region on 64-bit hosts (`s_locals.fastmem_arena.Create(FASTMEM_ARENA_SIZE)`).
   - Maps physical RAM (with all KUSEG/KSEG0/KSEG1 mirrors) and BIOS ROM directly into their exact 32-bit offsets inside this 4 GB arena using OS shared-memory views (`MapViewOfFileEx` / `mmap`).
   - Unmapped gaps (MMIO, Scratchpad, unmapped space) remain `PAGE_NOACCESS`, triggering `PageFaultHandler` on access so the JIT backpatches them into slow-path thunks.
   - **Code Page Write-Protection:** Calling `Bus::SetRAMCodePage(index)` marks the corresponding 4 KB host page read-only across all fastmem mirrors (`SetRAMPageWritable(index, false)`). Any guest write to executable RAM faults cleanly into `PageFaultHandler`, invalidates stale JIT blocks, restores write access, and resumes. Meanwhile `g_bus.unprotected_ram` provides a separate always-writable view for the debugger and DMA.

3. **Software LUT Fastmem Fallback (`s_locals.fastmem_lut`):**
   - On platforms without 4 GB mmap arenas (or when disabled), allocates `FASTMEM_LUT_SLOTS` (`0x100000 * 2` entries covering both `IsC=0` and `IsC=1`), mapping each 4 KB virtual page to a host base pointer (or `nullptr` / scratchpad sentinel to trigger slow-path).

4. **Bus Waitstates & Access Timings (`Bus::RecalculateMemoryTimings`):**
   - Dynamically computes CPU access latencies (`exp1_access_time`, `exp2_access_time`, `bios_access_time`, `cdrom_access_time`, `spu_access_time`) from the `MEMCTRL` delay registers for 8/16/32-bit widths, while CPU RAM reads incur `RAM_READ_TICKS = 6` waitstates (+1 opcode cycle = 7 cycles total).

---

## 3. DMA Controller Architecture (`src/core/dma.{h,cpp}`)

The PS1 DMA controller (`0x1F801080`–`0x1F8010FF`) manages **7 channels** (`DMA::Channel` in `dma.h:17-26`):

| Channel | Device | Direction | Primary Use |
| :--- | :--- | :--- | :--- |
| **0** | `MDECin` | RAM → MDEC | Feeding compressed FMV bitstreams |
| **1** | `MDECout` | MDEC → RAM | Extracting decoded 16×16 RGB macroblocks |
| **2** | `GPU` | RAM ↔ GPU | Linked-list display lists (`GP0`) & VRAM texture uploads/readbacks |
| **3** | `CDROM` | CDROM → RAM | Streaming 2048/2324-byte disc sectors |
| **4** | `SPU` | RAM ↔ SPU | Uploading ADPCM samples & reading SPU capture buffers |
| **5** | `PIO` | RAM ↔ EXP1 | Parallel port expansion transfers |
| **6** | `OTC` | OTC → RAM | Hardware reverse-linked-list initializer for Ordering Tables |

### 3.1 Registers & Transfer Modes (`src/core/dma.cpp`)
- **Per-Channel Registers:** Base Address (`MADR`), Block Control (`BCR` — word count or block size × block count), Channel Control (`CHCR` — direction, address step ±4, chopping enable, sync mode, start/busy, force-start).
- **Global Control:** `DPCR` (master enable & 3-bit priority per channel) and `DICR` (force IRQ, per-channel IRQ enable/flags, master IRQ enable/flag feeding `InterruptController::IRQ::DMA`).
- **Three Sync Modes (`SyncMode`):**
  1. **Immediate (0):** Transfers entire block at once (e.g., OTC, CD-ROM).
  2. **Request / Slice (1):** Transfers blocks on device DRQ (`DMA::SetRequest()`), pausing between slices (e.g., MDEC, SPU, GPU VRAM transfers).
  3. **Linked-List (2):** GPU-only; walks a singly linked list of command packets in RAM (`header = [count:8 | next_addr:24]`) until `next_addr == 0xFFFFFF`.
- **Cycle Stealing (`Bus::GetDMARAMTickCount` & `DMA::HaltTransfer`):** DMA uses DRAM Hyper Page mode (`word_count + ((word_count + 15) / 16)` ticks, i.e., ~17 cycles per 16 words vs. CPU's 7 cycles/word), halting CPU execution via `TimingEvent` (`UnhaltTransfer`) so DMA bus contention is accurately accounted for.

---

## 4. Proposed Nitro Console Memory Subsystem

1. **Universal Memory Arena Manager (C++20):** Provide a reusable `Nitro::VirtualMemoryArena` abstraction using Windows `VirtualAlloc2` / `CreateFileMapping` + `MapViewOfFile3` (or `VirtualAlloc` + VEH) supporting arbitrary-size guest arenas, mirrored views, and per-page write-protection callbacks for JIT SMC invalidation.
2. **PS1 Bus & DMA Module:** Implement the exact 32-bit physical map, `KUSEG`/`KSEG0`/`KSEG1` mirroring, `MEMCTRL` waitstate calculator, 2-level MMIO dispatch table, and 7-channel DMA state machine with linked-list traversal and cycle-stealing hooks into Nitro's `TimingEngine`.
