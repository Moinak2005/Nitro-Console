# 04 — Memory Architecture, Virtual Address Space & Atomic Reservations

**Research Subject:** RPCS3 (`rpcs3/Emu/Memory/{vm,vm_ptr,vm_locking,vm_reservation,vm_var}.{h,cpp}`)  
**Target Console:** Sony PlayStation 3

---

## 1. PS3 Virtual Address Space Layout (`rpcs3/Emu/Memory/vm.h`)

Although the Cell PPU is a 64-bit processor, PS3 GameOS (Lv2) runs user applications in a **32-bit effective address space (4 GB)** backed by 256 MB XDR Main RAM and 256 MB GDDR3 RSX VRAM, partitioned into fixed `memory_location_t` regions (`vm.h:44-56`):

| Region (`vm::memory_location_t`) | Approximate PS3 Virtual Range | Backing / Purpose |
| :--- | :--- | :--- |
| **`main`** | `0x00010000`–`0x1FFFFFFF` | ELF/PRX executables, static data, heap (256 MB XDR Main RAM) |
| **`user64k` / `user1m`** | `0x20000000`–`0x2FFFFFFF` | User memory containers (`sys_memory_allocate`, 64 KB or 1 MB pages) |
| **`rsx_context`** | `0x40000000`–`0x4FFFFFFF` | RSX FIFO command buffer & DMA control registers |
| **`video`** | `0xC0000000`–`0xCFFFFFFF` | 256 MB RSX GDDR3 VRAM mapped into PPU address space |
| **`stack`** | `0xD0000000`–`0xDFFFFFFF` | PPU thread stacks (with guard pages: `stack_guarded`) |
| **`spu`** | `0xE0000000`–`0xFFFFFFFF` | RawSPU (`0xE0000000`) & Lv2 SPU Local Store + Problem State (`0xF0000000`, 1 MB stride per SPU) |

---

## 2. RPCS3's Multi-View 4 GB Host Virtual Memory Arena (`vm.h:33-40`)

RPCS3 reserves **multiple parallel 4 GB virtual address views** of the exact same backing shared-memory (`utils::shm`) pages on 64-bit hosts:
1. **`vm::g_base_addr` (4 GB):** Normal guest memory view with OS page protections (`PAGE_NOACCESS`, `PAGE_READONLY`, `PAGE_READWRITE`) enforced for guest code, stack guards, and RSX surface-cache coherency traps.
2. **`vm::g_sudo_addr` (4 GB):** Always-read/write privileged mirror of the exact same physical pages, allowing the emulator's HLE kernel, RSX DMA, and debugger to inspect or modify guest memory without tripping RSX page-fault traps!
3. **`vm::g_exec_addr` (8 GB+):** Executable code/JIT dispatch table mirror (`g_exec_addr_seg_offset = 0x2'0000'0000ULL`) mapping guest executable addresses directly to compiled PPU function pointers.
4. **Per-4KB-Page Atomic Metadata (`vm::g_pages[0x100000000 / 4096]`):** 1,048,576 atomic `u8` entries tracking `page_readable`, `page_writable`, `page_executable`, `page_fault_notification`, `page_no_reservations`, `page_64k_size`, `page_1m_size`, and `page_allocated`.

### 2.1 Typed Big-Endian Smart Pointers (`vm_ptr.h`, `util/to_endian.hpp`)
- Because x86-64/ARM64 are little-endian and PS3 is big-endian, RPCS3's HLE Lv2 syscalls and Cell modules use `vm::ptr<T>` and `be_t<T>` types that automatically add `vm::g_base_addr` and byte-swap on read/write, eliminating manual endian bugs across 340+ HLE kernel/module files.

---

## 3. Lock-Line Atomic Reservation Engine (`vm::g_reservations`, `vm_reservation.h`)

Cell hardware relies heavily on **128-byte cache-line Load-Linked / Store-Conditional (LL/SC)** across the PPU (`lwarx`/`ldarx` + `stwcx.`/`stdcx.`) and all 6 SPUs (`MFC_GETLLAR` + `MFC_PUTLLC`):
- RPCS3 allocates a global **reservation timestamp/counter table** (`vm::g_reservations[65536 / 128 * 64]` hashed by 128-byte aligned address).
- Every 128-byte reservation tracks an atomic 64-bit generation counter (with a lock bit and waiter notification flags).
- When an SPU executes `MFC_GETLLAR` or PPU executes `lwarx`, it snapshots the 128-byte line and its reservation counter. Any store or `MFC_PUTLLC` to that 128-byte line atomically increments the counter (using host `CMPXCHG16B` / atomic CAS + `TSX`/mutex fallback), causing competing `stwcx.` / `MFC_PUTLLC` operations to fail cleanly and triggering `SPU_EVENT_LR` (Reservation Lost) when an SPU is waiting on a lock line!

---

## 4. Proposed Nitro Console Memory Subsystem Extensions

1. **Multi-View Mirroring in `Nitro::Memory::VirtualMemoryArena`:** Upgrade the 4 GB Windows arena (`VirtualAlloc2` + `MapViewOfFile3`) to support **dual Guest + Privileged (`sudo`) views** of the same backing section—invaluable for PS3 RSX coherency, Xbox 360, and Switch without toggling `VirtualProtect` on every HLE read.
2. **Universal `Nitro::Memory::ReservationTable`:** Implement a 128-byte cache-line atomic reservation table with `CMPXCHG` / futex wakeups in the Universal Framework; directly reusable by **PS3 (Cell PPU/SPU)**, **Xbox 360 (Xenon `lwarx`/`stwcx.`)**, **GameCube/Wii (PowerPC)**, and **Switch (ARM64 `LDXR`/`STXR`)**.
