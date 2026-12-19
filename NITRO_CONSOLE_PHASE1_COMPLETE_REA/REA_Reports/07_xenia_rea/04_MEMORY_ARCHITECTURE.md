# 04 — Memory Architecture & Multi-Heap Virtual Aliasing (Xenia / Xbox 360)

## 1. Xbox 360 Unified Memory Layout (512 MB GDDR3)

Xbox 360 has **512 MB of unified physical RAM** shared by the 3-core Xenon CPU, ATI Xenos GPU, and XMA audio decoder. Because the Xbox 360 kernel maps that single 512 MB physical pool into distinct virtual address windows with different page sizes (4 KB, 64 KB, 16 MB) and cacheability attributes, Xenia models the full 32-bit virtual space cleanly in `src/xenia/memory.{h,cc}`:

| Guest Virtual Address Range | Heap Type in Xenia (`src/xenia/memory.h`) | Page Size / Hardware Role |
| :--- | :--- | :--- |
| `0x00000000` – `0x3FFFFFFF` | `VirtualHeap` (4 KB / 64 KB) | User virtual memory (`.xex` code, heaps, stacks) |
| `0x40000000` – `0x7FFFFFFF` | `VirtualHeap` (64 KB) | Extended virtual memory / title heaps |
| `0x80000000` – `0x9FFFFFFF` | `VirtualHeap` (64 KB / System) | Executable `.xex` image mappings & kernel structures |
| `0xA0000000` – `0xBFFFFFFF` | `PhysicalHeap vA0000000` | Direct physical RAM alias (64 KB pages, cached) |
| `0xC0000000` – `0xDFFFFFFF` | `PhysicalHeap vC0000000` | Direct physical RAM alias (16 MB pages, write-combined — heavily used for GPU/XMA buffers) |
| `0xE0000000` – `0xFFFFFFFF` | `PhysicalHeap vE0000000` | Direct physical RAM alias (4 KB pages) + MMIO register windows (`0x7FC80000` GPU, `0x7FEA0000` XMA) |

---

## 2. Dual-Base Virtual + Physical Mapping (`src/xenia/memory.h` — `Memory`)

Xenia's `Memory` class reserves two contiguous host address spaces backed by a single 512 MB OS shared-memory file mapping (`CreateFileMapping` / `MapViewOfFileEx` on Windows):

1. **`uint8_t* virtual_membase_` (4 GB Reservation):**
   - Every guest virtual address `ea` maps directly to `virtual_membase_ + ea`—allowing x64 JIT code to execute guest loads/stores as a single base-indexed big-endian instruction (`movbe` / `mov` + `bswap`) with **zero software TLB lookups**.
   - `VirtualHeap` and `PhysicalHeap` (`vA0000000`, `vC0000000`, `vE0000000`) commit and alias views of the underlying 512 MB physical backing section into the exact guest virtual windows!
2. **`uint8_t* physical_membase_` (512 MB Reservation):**
   - Gives the Xenos GPU (`SharedMemory`), `XmaDecoder`, and HLE kernel direct, contiguous linear access to all 512 MB of physical RAM (`physical_membase_ + phys_addr`) without traversing virtual page tables.
3. **MMIO & Write-Watch Traps (`src/xenia/cpu/mmio_handler.{h,cc}`):**
   - Unmapped MMIO ranges (Xenos GPU registers, XMA registers) and GPU-tracked `SharedMemory` pages are marked `PAGE_READONLY` / `PAGE_NOACCESS` in `virtual_membase_`.
   - Windows VEH (`AddVectoredExceptionHandler`) intercepts traps, dispatches MMIO reads/writes to `CommandProcessor` or `XmaDecoder`, or marks dirty 4 KB pages in `SharedMemory` for GPU upload before unprotecting the page and resuming execution.

---

## 3. Nitro Console Memory Architecture Takeaway

Xenia's `virtual_membase_` (4 GB aliased views) + `physical_membase_` (512 MB contiguous physical view) + `MMIOHandler` VEH write-watch directly reinforces Nitro Console's **`VirtualMemoryArena`** design—unifying the exact same Windows `CreateFileMapping` + `MapViewOfFileEx` + VEH primitive across PS3, GC/Wii, Original Xbox, and Xbox 360.
