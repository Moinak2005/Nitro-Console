# 04 — Memory Architecture & Address Mapping (PPSSPP / PlayStation Portable)

## 1. Physical PSP Memory Map

The PlayStation Portable has a simple, flat 32-bit physical memory map with **no virtual-memory MMU page tables** for games—only standard MIPS fixed segment aliasing (cached `0x00000000`/`0x80000000` vs. uncached `0x40000000`/`0xA0000000`):

| Guest Address Range | Size | Hardware Region | Notes |
| :--- | :--- | :--- | :--- |
| `0x00010000` – `0x00013FFF` | 16 KB (`SCRATCHPAD_SIZE = 0x4000`) | **Scratchpad RAM** | Ultra-fast on-chip SRAM; heavily used for vertex/matrix stacks |
| `0x04000000` – `0x041FFFFF` | 2 MB (`VRAM_SIZE = 0x200000`) | **eDRAM VRAM** | Mirrored 4× across `0x04000000`–`0x047FFFFF` (swizzled/unswizzled views) |
| `0x08000000` – `0x09FFFFFF` | 32 MB (`RAM_NORMAL_SIZE = 0x2000000`) | **Main RAM (PSP-1000)** | `0x08000000`–`0x087FFFFF` Kernel (8 MB); `0x08800000`–`0x09FFFFFF` User (24 MB) |
| `0x08000000` – `0x0BFFFFFF` | 64 MB (`RAM_DOUBLE_SIZE = 0x4000000`) | **Main RAM (PSP-2000+ Slim)** | Extra 32 MB user/cache partition (`MV_IS_EXTRA1_RAM`, `MV_IS_EXTRA2_RAM`) |
| `0x1C000000` – `0x1FFFFFFF` | MMIO Window | **Hardware I/O Registers** | Rarely hit directly by commercial games (handled by HLE kernel); used by `MeCore`/POPS |
| `0x40000000`+ / `0x80000000`+ | Mirrors | **Uncached & Kernel Mirrors** | Bits `[31:30]` select cacheability/privilege and alias the exact same physical RAM/VRAM |

---

## 2. Masked Fastmem Virtual Arena (`Core/MemMap.{h,cpp}`)

PPSSPP achieves near-native memory load/store speed with a single **masked 1 GB virtual address reservation**:

- **Base Pointer & Mask (`Core/MemMap.h`):**
  - `extern u8 *base;` points to a 1 GB host virtual reservation on 64-bit platforms (`MEMVIEW32_MASK = 0x3FFFFFFF`; 256 MB / `0x0FFFFFFF` on 32-bit).
  - **Why Masking Works:** Dropping bits 30–31 (`address & 0x3FFFFFFF`) automatically folds MIPS kernel (`0x80000000`), uncached kernel (`0xA0000000`), and uncached user (`0x40000000`) addresses onto the exact same mapped physical region—requiring **zero branch instructions** in JIT-emitted loads/stores:
    ```cpp
    // Effective host address emitted by X64IRJit:
    // mov eax, [r_membase + r_guest_addr]  (after AND with 0x3FFFFFFF)
    ```
  - **Hardware Mirroring (`MV_MIRROR_PREVIOUS`):** Using OS shared-memory section views (`CreateFileMapping` / `MapViewOfFileEx` on Windows), PPSSPP maps the 2 MB VRAM backing store multiple times across `0x04000000`–`0x047FFFFF` and aliases uncached ranges cleanly.
  - **Isolated Media Engine Space (`MV_MAIN_CPU_ONLY`, `MV_ME_ONLY`, `MV_EDRAM`):** When `MeCore` is active, `Memory::CreateMESpace()` creates a separate view exposing the ME's private 2 MB eDRAM without polluting the main CPU's map.

---

## 3. Parallel `blockShadow` & Memory Fault Handling (`Core/MemFault.{h,cpp}`)

- **Instruction Block Shadow (`Memory::blockShadow`):**
  - Parallel 1 GB virtual reservation (only committed over valid PSP RAM ranges) indexed by `address & BLOCK_SHADOW_ENTRY_MASK` (`0x3FFFFFFC`).
  - Stores one `u32` JIT block ID or replacement-hook ID per 4-byte MIPS instruction.
- **Fault / Guard-Page Handling (`Core/MemFault.{h,cpp}`):**
  - Unmapped regions inside the 1 GB reservation remain `PAGE_NOACCESS`.
  - Stray guest memory accesses trigger a Windows VEH / POSIX `SIGSEGV` fault caught by `MemFault`, which either reports a safe guest exception (`ReadOrException_U32`) or ignores/recovers gracefully instead of crashing the host application.
- **VRAM / GPU Coherence:**
  - Because PSP games explicitly notify the GPU via `sceKernelDcacheWritebackRange` and GE display lists, PPSSPP avoids heavy write-watch page-fault storms on main RAM, instead checking texture/framebuffer hashes and invalidating GPU caches on `sceGe` / `sceKernelDcache*` calls (and `MemMap` VRAM writes when needed).

---

## 4. Nitro Console Memory Architecture Implications

PPSSPP confirms that Nitro Console's `VirtualMemoryArena` should support a **Masked Aliasing Mode** (`mask = 0x3FFFFFFF` or `0x1FFFFFFF`) alongside PS1/PS2's 4 GB arenas and PS3's Dual Guest+Sudo views. Because PSP has only 32–64 MB of committed physical RAM and 2 MB of VRAM, the entire `Nitro.PSP` memory footprint fits effortlessly inside Nitro Console with minimal commit overhead and instant save-state snapshots.
