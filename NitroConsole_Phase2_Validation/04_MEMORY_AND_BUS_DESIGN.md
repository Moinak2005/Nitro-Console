# 04 — Memory & Hardware Bus Design

**Purpose:** Replace the overly rigid "one 7-mode universal memory class" (`NOT_RECOMMENDED`) with a **flexible `Nitro.Memory` OS primitive layer** combined with **console-owned memory maps, MMUs, and bus topologies**.

---

## 1. Clear Separation: Shared Primitives vs. Console Memory Maps

### What `Nitro.Memory` Provides (`NEW_IMPLEMENTATION`)
1. **`SharedMemorySection`:** Wraps Windows `CreateFileMapping` / `VirtualAlloc2` / `MapViewOfFile3` to allocate physical backing RAM and map arbitrary aliased views at specified offsets and page protections.
2. **`VirtualAddressSpace`:** Reserves contiguous 64-bit host virtual placeholders (1 GB, 4 GB, or 512 GB sparse) and maps/unmaps `SharedMemorySection` slices cleanly on demand.
3. **`FaultInterceptor` (Windows VEH):** Uses the host-lifetime `ProcessExceptionDispatcher`. Profile DLLs do not call `AddVectoredExceptionHandler` or `RemoveVectoredExceptionHandler`. Session ranges are published through immutable snapshots; reader lifetime is protected by a reviewed RCU/epoch or hazard-pointer protocol. Unregistration prevents new dispatch, waits for all readers that may hold the old snapshot to quiesce, then releases callback contexts before profile unload.
4. **`MmioBus` & `PciBus` / `PortIoBus` Helpers:** Templated 8/16/32/64-bit register dispatch tables and generic PCI config-space (`0xCF8`/`0xCFC`) / DMA descriptor utilities.

### What Each Console Profile Owns Independently
Every console profile constructs its **own** `MemoryMap` class using the primitives above—never forcing incompatible MMUs or address layouts into a shared base class:

| Console Profile | Physical RAM | Virtual / Bus Mapping Owned by Profile | MMU / Coherence Strategy | Feasibility |
| :--- | :--- | :--- | :--- | :--- |
| **`Nitro.PS1`** | 2 MB RAM + 1 KB SP + 512 KB BIOS | Flat 4 GB reservation with KUSEG/KSEG0/KSEG1 mirrors (`0x00000000`/`0x80000000`/`0xA0000000`) | Static mirrors + 7-channel PS1 DMAC | `VERIFIED` / `ADAPTABLE` |
| **`Nitro.PS2`** | 32 MB RDRAM + 16 KB SP + 2 MB IOP | 4 GB EE arena + separate IOP 2 MB map + VIF/GIF/SIF DMA channels | Software TLB (`SoftwareTlb` for rare EE TLB games) + direct scratchpad | `VERIFIED` / `ADAPTABLE` |
| **`Nitro.PS3`** | 256 MB XDR + 256 MB GDDR3 + 6× 256 KB SPU LS | **Dual 4 GB views**: Guest view (write-watch protected) + Host Sudo view (unprotected RW for RSX/MFC) | VEH dirty-page traps for RSX surfaces + per-SPU isolated 256 KB LS arrays | `VERIFIED` / `ADAPTABLE` |
| **`Nitro.PSP`** | 32/64 MB RAM + 2 MB VRAM + 16 KB SP | **Masked 1 GB reservation (`0x3FFFFFFF`)** folding cached/uncached/kernel bits + `BlockShadow` + optional ME space | Zero-branch masked fastmem + `sceKernelDcacheWritebackRange` GPU sync | `VERIFIED` / `ADAPTABLE` |
| **`Nitro.GCWii`** | 24 MB MEM1 (+ 16 MB ARAM GC / + 64 MB MEM2 Wii) + 16 KB LC | **Dual 4 GB views**: `PhysicalView` (`MSR.DR=0`) + dynamic DBAT-mirrored `LogicalView` (`MSR.DR=1`) | VEH `FastmemBackpatcher` on MMIO/Gather Pipe (`0x0C008000`) + optional full PowerPC Hashed Page Table MMU | `VERIFIED` / `ADAPTABLE` |
| **`Nitro.Xbox`** | 64 MB (128 MB devkit) DDR UMA + Flash/MCPX ROM | Flat 32-bit x86 physical space + PCI BAR0 (`0xFD000000` NV2A) / BAR1 + x86 Port I/O | x86 paging (hardware EPT if virtualized, or SoftMMU if JIT) + UMA dirty-page tracking | `UNPROVEN` (depends on CPU spike) |
| **`Nitro.Xbox360`** | 512 MB GDDR3 UMA | **4 GB Virtual Heap reservation** (`0x00..0x80` virtual + `vA0`/`vC0`/`vE0` physical aliases) + **512 MB contiguous Physical view** | VEH MMIO + 4 KB write-watch feeding GPU `SharedMemory` | `VERIFIED` / `ADAPTABLE` |
| **`Nitro.Switch`** | 4 GB LPDDR4 UMA (`0x80000000`) | **39-Bit (512 GB) Sparse CPU Virtual Arena** + separate **40-Bit Maxwell GPU GMMU** page table | VEH 4 KB write-watch (`GpuDirtyTracker`) + GOB block-linear GPU address translation | `VERIFIED` / `ADAPTABLE` |

---

## 2. Endianness & Host Memory Safety Rules

- **Typed Endian Wrappers (`Nitro.Kernel::Endian`):** Provide zero-cost `be_t<T>` (PS3, GC/Wii, Xbox 360) and `le_t<T>` (PS1, PS2, PSP, Xbox, Switch) templates so guest struct reads/writes are self-documenting and immune to silent byte-order bugs.
- **Deterministic Teardown:** Every `SharedMemorySection` and `VirtualAddressSpace` uses RAII destructors owned by `ConsoleSession`. Document minimum Windows versions for `VirtualAlloc2`/`MapViewOfFile3`; provide a tested fallback or a clear unsupported result. A large sparse reservation must be validated on supported Windows builds and fully released before `FreeLibrary()`.

---

## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes the earlier per-session VEH registration description.

### Process-wide fault routing and teardown
`FaultInterceptor` is a client of the host-owned process-wide `ProcessExceptionDispatcher`; it does not install a separate VEH handler per profile. The dispatcher publishes immutable address-range snapshots. Reader lifetime is protected by a reviewed RCU/epoch or hazard-pointer protocol. Registration/unregistration is serialized on the writer side; a published replacement excludes retiring ranges, and the old snapshot plus callback contexts are reclaimed only after all possible readers have quiesced.

`DestroySession` must stop/join all profile worker threads, prevent new exported calls, wait for outstanding native calls/fault readers, unregister ranges, and prove that no callback or instruction pointer can enter profile code before DLL unload. The handler hot path must be bounded and avoid allocation, blocking locks, managed callbacks, and I/O.

### Windows memory API support
Document minimum supported Windows versions for `VirtualAlloc2` and `MapViewOfFile3`. Provide a tested fallback using supported primitives where feasible, or report a clear unsupported capability. Validate large sparse virtual reservations on each supported Windows configuration rather than assuming that a 512 GB reservation always succeeds.
