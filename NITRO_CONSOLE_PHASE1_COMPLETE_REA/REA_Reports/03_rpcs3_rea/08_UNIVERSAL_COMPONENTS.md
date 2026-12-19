# 08 — Universal Components Extraction (Category 1 & Shared Category 3)

This document classifies every RPCS3 architectural principle that belongs in **Nitro Console's shared Universal Emulation Framework**—building cumulatively on the PS1 (DuckStation) and PS2 (PCSX2) baselines.

---

## 1. Category 1 — Universal Infrastructure Additions

### A. Multi-View Virtual Memory Arena (`Nitro.Memory::MultiViewArena`)
- **Originated in:** `rpcs3/Emu/Memory/vm.{h,cpp}` (`g_base_addr`, `g_sudo_addr`, `g_exec_addr`).
- **Why Universal:** Any console with asynchronous GPU/DMA engines and JIT code caches (PS3, Xbox 360, Switch, Wii) faces page-protection contention when guest CPU write-watches collide with host emulator reads/writes.
- **Nitro Abstraction:** Extend PS1/PS2's `VirtualMemoryArena` to map the **same physical backing section** (`CreateFileMapping` + `MapViewOfFileEx` on Windows) into two virtual address views:
  1. **Guest View (`guest_base`):** Subject to fine-grained `PAGE_READONLY` / `PAGE_NOACCESS` traps for GPU surface dirty-tracking and SMC/JIT invalidation.
  2. **Host/Sudo View (`sudo_base`):** Permanently `PAGE_READWRITE` for zero-trap access by DMA, GPU command parsers, HLE syscalls, and debuggers.

### B. Atomic Cache-Line Reservation Table (`Nitro.Memory::ReservationTable`)
- **Originated in:** `rpcs3/Emu/Memory/vm_reservation.h` (`vm::g_reservations`).
- **Why Universal:** PowerPC (PS3, Xbox 360, GameCube/Wii) and ARM (Switch) architectures all implement Load-Linked / Store-Conditional (`lwarx`/`stwcx.`, `ldxr`/`stxr`) semantics that do not map 1:1 to x86-64 `LOCK CMPXCHG` without ABA protection.
- **Nitro Abstraction:** A reusable lock-free table of 64-bit monotonic version counters indexed by `guest_addr >> cache_line_shift` (configurable 32/64/128-byte granularity) with futex wait/notify hooks.

### C. HLE Kernel Foundations (`Nitro.Kernel`: `HandleTable`, `VfsManager`, `BigEndian`)
- **Originated in:** `rpcs3/Emu/IdManager.h`, `rpcs3/Emu/VFS.h`, `rpcs3/util/endian.hpp`.
- **Why Universal:** Modern OS-backed consoles (PS3, PSP, Xbox 360, Nintendo Switch) all require HLE kernel object handles, virtual device path mounting, and explicit guest-endianness types.
- **Nitro Abstraction:**
  - `HandleTable<T>` (`IdManager` pattern): Concept-constrained, save-state-serializable handle allocator for threads, mutexes, event queues, and file descriptors.
  - `VfsManager`: Mount-point table mapping console virtual roots (`/dev_hdd0`, `ms0:`, `romfs:`) to host directories with Windows-safe POSIX unlink/escape semantics.
  - `be_t<T>` / `le_t<T>` (`Nitro.Common::Endian`): Zero-overhead typed endianness wrappers eliminating manual byte-swap bugs across big-endian (PS3, Xbox 360, GC/Wii) and little-endian (PS1, PS2, PSP, Xbox, Switch) cores.
  - `SessionRegistry` (`g_fxo` pattern): Scoped type-indexed container created when a console profile boots and cleanly destroyed on session exit so zero state leaks between consoles.

### D. Host-Clock Concurrent Timing Engine (`Nitro.Timing::HostTimebase`)
- **Originated in:** `rpcs3/Emu/Cell/timers.hpp`.
- **Why Universal:** Multicore consoles (PS3, Xbox 360, Switch) cannot run efficiently on a single-threaded cycle-stepped scheduler.
- **Nitro Abstraction:** A calibrated high-resolution monotonic timebase (`QueryPerformanceCounter`) with configurable target tick frequency (e.g., 79.8 MHz for PS3, 50 MHz for Xbox 360, 19.2 MHz for Switch), lazy decrementer math, and global clock-scaling support.

### E. Pluggable Resampling Audio Pipeline (`Nitro.Audio`)
- **Originated in:** `rpcs3/Emu/Audio/AudioBackend.h`, `audio_resampler.h`.
- **Nitro Upgrade:** Extend the PS1/PS2 audio layer to support multi-channel 5.1/7.1 float PCM ring buffers, smooth volume ramping, and optional time-stretching for variable-speed host execution.

---

## 2. Shared Category 3 — Universal Optimization Infrastructure

### A. Two-Tier Compilation & Disk-Cached AOT/JIT (`Nitro.Jit::LlvmAotCache` + `FastJit`)
- **Originated in:** RPCS3's PPU LLVM AOT cache + SPU LLVM/ASMJIT dual backend.
- **Why Universal:** Consoles with large static binaries (PS3, Xbox 360, Switch) benefit massively from compiling functions once via LLVM IR into a versioned on-disk object/ELF cache (`zstd`-compressed), while dynamically generated or small transient code uses a fast low-latency JIT (ASMJIT/Xbyak).
- **Nitro Abstraction:** Add an optional `Nitro.Jit.Llvm` module (linked cleanly under Apache-2.0 with LLVM Exception) alongside the lightweight x64 JIT from PS1/PS2, sharing a common disk-cache manager keyed by guest binary hash + compiler version.

### B. Shader IR, SPIR-V Pipeline & Async Uber-Shader Fallback (`Nitro.Gfx::ShaderPipeline`)
- **Originated in:** `rpcs3/Emu/RSX/Program/` (`ProgramStateCache`, `ShaderInterpreter`) + `VKAsyncScheduler`.
- **Why Universal:** Programmable-shader consoles (PS3, Original Xbox, Xbox 360, Switch, GC/Wii TEV) suffer severe frame-time hitching ("shader compilation stutter") if pipelines compile synchronously on the render thread.
- **Nitro Abstraction:**
  - Unified **Shader Intermediate Representation (ShaderIR)** that console-specific decompilers target, with shared SPIR-V / DXIL emitters (`glslang` / DXC).
  - **Async Pipeline Compilation Queue:** Background thread pool compiling PSOs while an optional fallback path (console uber-shader or skip/interpreter) keeps frame pacing smooth.
  - Persistent disk-backed PSO/SPIR-V cache (`PipelineCache`).

### C. Futex-Backed Cross-Thread Wait Primitives (`Nitro.Sync::AtomicWait`)
- **Originated in:** `rpcs3/util/atomic.hpp`.
- **Why Universal:** On Windows, C++20 `std::atomic::wait` / `WaitOnAddress` allows guest spin-locks, mailboxes, and event flags to sleep with microsecond wakeup latency and zero busy-wait power draw.

---

## 3. Cumulative Nitro Universal Framework Evolution (PS1 → PS2 → PS3)

| Framework Layer | PS1 Baseline (DuckStation) | PS2 Additions (PCSX2) | PS3 Additions (RPCS3) |
| :--- | :--- | :--- | :--- |
| **Memory** | `VirtualMemoryArena` + VEH fastmem | `SoftwareTlb` | `MultiViewArena` (Guest + Sudo) + `ReservationTable` (LL/SC) |
| **CPU / JIT** | x64 JIT + 2-level PC LUT | 128-bit XMM/YMM regalloc + `MultiIsa` SIMD | `LlvmAotCache` + Two-Tier JIT (LLVM + FastJIT) |
| **Timing** | Single-clock `EventScheduler` | Ratio-coupled `MultiClockScheduler` | `HostTimebase` (Wall-clock + lazy decrementers) |
| **Concurrency** | Single-thread + RenderThread | Lock-free `SpscRingBuffer` (MTGS/MTVU) | Full Host-OS Multicore + `AtomicWait` futexes |
| **Graphics** | D3D12/Vulkan + basic PSO cache | `TextureCache` + render-target hashing | `ShaderIR` + Async PSO Compiler + Uber-Shader fallback |
| **OS / Kernel** | Bare-metal BIOS loader | Bare-metal BIOS + ELF loader | `HandleTable`, `VfsManager`, `SessionRegistry`, `be_t<T>` |
