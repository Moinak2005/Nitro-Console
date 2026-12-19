# 04 — Memory Architecture & Dual CPU/GPU Address Spaces (Lichii / Nintendo Switch)

## 1. Nintendo Switch Unified Memory & Dual Virtual Spaces

The Nintendo Switch has **4 GB of LPDDR4 Unified Memory (UMA)** (`DramMemoryMap::Base = 0x80000000ULL` in `src/core/device_memory.h`), but unlike older consoles, **both the CPU and the GPU have full independent hardware MMUs**:

| Address Space | Bit Width | Managed By | Role |
| :--- | :--- | :--- | :--- |
| **Physical DRAM** | 32–33 bit (4 GB, 6–8 GB devkit/NX2) | `Core::DeviceMemory` (`src/core/device_memory.h`) | Single contiguous OS shared-memory backing store (`Common::HostMemory`) |
| **CPU Virtual Space** | **39-Bit (512 GB)** (or 32/36-bit for AArch32) | `Kernel::KPageTable` + `Core::Memory::Memory` (`src/core/memory.h`) | Per-process Horizon OS virtual address space (Code, Alias, Heap, Stack, TLS, Transfer Memory) |
| **GPU Virtual Space (GMMU)** | **40-Bit (1 TB)** | `Tegra::MemoryManager` (`src/video_core/memory_manager.h`) | Sparse Maxwell GPU address space mapping pitch-linear & block-linear (GOB) buffers/textures to physical DRAM |

---

## 2. 39-Bit Fastmem Virtual Aliasing (`Common::HostMemory` & `DeviceMemoryManager`)

Because Windows 64-bit provides 128 TB of user-mode virtual address space, Lichii maps the guest's **entire 39-bit (512 GB) CPU virtual address space** into a contiguous host virtual reservation:
- **Zero-Branch Fastmem Loads/Stores:** Dynarmic x64 JIT emits a single `[r_fastmem_base + guest_vaddr]` access for every guest load/store.
- **Physical Aliasing (`Common::HostMemory`):** Horizon OS `svcMapMemory` / `svcMapSharedMemory` calls map multiple guest virtual addresses to the exact same physical offset inside `DeviceMemory`'s backing file mapping (`CreateFileMapping` / `MapViewOfFileEx` on Windows).
- **GPU Dirty-Memory Tracking (`src/core/gpu_dirty_memory_manager.h`, `device_memory_manager.h`):**
  - Pages actively cached by `BufferCache` or `TextureCache` are write-protected (`PAGE_READONLY`) in the CPU fastmem view.
  - When a guest ARM64 thread writes to a GPU-cached page, the Windows VEH handler intercepts the fault, records the dirty 4 KB page in `GpuDirtyMemoryManager` (`invalidation_accumulator.h`), unprotects the page, and resumes execution—enabling zero-overhead CPU↔GPU coherence without stalling the CPU thread!

---

## 3. Nitro Console Memory Architecture Takeaway

Lichii extends Nitro Console's `VirtualMemoryArena` to **64-bit / 39-bit (512 GB) sparse host reservations** on Windows x86-64 (using `VirtualAlloc2` / `MapViewOfFile3` placeholder views on Windows 10/11), cleanly unifying:
- 32-bit 4 GB arenas (PS1, PS2, PS3, GC/Wii, Xbox 360)
- Masked 1 GB arena (PSP)
- WHPX 64 MB GPA (Original Xbox)
- **39-bit (512 GB) Sparse Arena + 40-bit Software GPU Page Table** (Nintendo Switch)
