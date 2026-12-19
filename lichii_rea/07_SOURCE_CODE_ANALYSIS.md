# 07 — Source Code Deep-Dive & Execution Trace (Lichii)

**Analyzed Commit:** `2dada099e81b03c0686a6c0da1da1135a43d3d1b` (`2026-12-19`)

---

## 1. Master Source-to-Subsystem Reference Map

| Subsystem | Verified File Path | Key Classes / Symbols | Responsibility & Interactions |
| :--- | :--- | :--- | :--- |
| **System & Hardware Specs** | `src/core/core.{h,cpp}`, `hardware_properties.h`, `cpu_manager.{h,cpp}` | `BASE_CLOCK_RATE` (1.02 GHz), `CNTFREQ` (19.2 MHz), `NUM_CPU_CORES` (6) | Owns emulated Switch/NX2 session, core threads, and hardware constants |
| **ARMv8 Execution & Dynarmic** | `src/core/arm/{arm_interface.*,exclusive_monitor.*,dynarmic/arm_dynarmic_64.*,nce/*}`, `src/dynarmic/` | `ARM_Interface`, `DynarmicExclusiveMonitor` | AArch64/AArch32 → x64 JIT with AOT module pre-compilation + NCE ARM64 native path |
| **Memory & Dirty Tracking** | `src/core/{device_memory.*,device_memory_manager.h,memory.*,gpu_dirty_memory_manager.h}` | `DeviceMemory`, `DramMemoryMap::Base` (`0x80000000`), `GpuDirtyMemoryManager` | 4 GB backing DRAM, 39-bit CPU fastmem aliasing, 4 KB VEH GPU write-watch |
| **Horizon OS Kernel** | `src/core/hle/kernel/{k_handle_table.*,k_address_arbiter.*,k_client_session.*,k_device_address_space.*,global_scheduler_context.*}` | `KHandleTable`, `KAddressArbiter`, `GlobalSchedulerContext` | Capability-based HLE microkernel, SVCs, futexes, and multicore scheduling |
| **CMIF IPC Services** | `src/core/hle/service/{cmif_serialization.h,hle_ipc.*,hid/*,audio/*,filesystem/*,am/*}` | `CMIF`, `nvdrv`, `vi`, `hid`, `audren`, `fs` | Modular IPC servers replacing Switch OS system daemons |
| **Maxwell GPU & Engines** | `src/video_core/{gpu.*,dma_pusher.*,cdma_pusher.*,gpu_thread.*,gpu_split.*,memory_manager.*,macro_turing_jit.h}`, `engines/{maxwell_3d.*,kepler_compute.*,maxwell_dma.*,fermi_2d.*,puller.*}` | `Maxwell3D`, `KeplerCompute`, `MaxwellDMA`, `Tegra::MemoryManager` | 40-bit GMMU, GPFIFO/DMA pusher, MME Macro JIT, GPU thread split |
| **SSA Shader Recompiler** | `src/shader_recompiler/{frontend/*,ir_opt/*,backend/spirv/*,backend/glsl/*}` | `ssa_rewrite_pass`, `global_memory_to_storage_buffer_pass`, `vendor_workaround_pass` | Standalone Maxwell SASS → 20+ SSA IR passes → direct binary SPIR-V / GLSL |
| **GPU Caches & Vulkan** | `src/video_core/{buffer_cache/*,texture_cache/*,query_cache/*,shader_cache_v2/*,renderer_vulkan/*}` | `BufferCache`, `TextureCache`, `RendererVulkan` | Block-linear GOB textures, async SPIR-V PSO caching, FSR/SMAA, Vulkan presentation |
| **Audio Core (ADSP/Opus)** | `src/audio_core/{audio_core.*,audio_render_manager.*,adsp/*,opus/*,sink/*}` | `AudioRenderManager`, `ADSP` | 5 ms ADSP command-list audio renderer, Opus decoding, Cubeb/SDL2/Oboe output |
| **Timing & Loaders** | `src/core/core_timing.{h,cpp}`, `src/core/loader/*`, `src/core/file_sys/*` | `CoreTiming`, `NSO`/`NRO`/`NSP`/`XCI` | 19.2 MHz wall-clock timing & Switch container/RomFS loading |

---

## 2. End-to-End Execution Trace: NSO Boot → Dynarmic AArch64 → `nvdrv` GPFIFO → SSA SPIR-V → Vulkan

1. **Module Load & x64 AOT Pre-Compilation (`src/core/loader/` → `arm_dynarmic_64.cpp`):**
   - Loader maps `rtld`/`main`/`subsdk` NSOs into the 39-bit CPU virtual space (`KCodeMemory`), pre-compiles mapped AArch64 code on x64 (`2dada099`), and launches the entry `KThread`.
2. **Multicore ARMv8 Execution (`cpu_manager.cpp` + `src/dynarmic/`):**
   - Up to 4 (or 6 for NX2) host threads run compiled x86-64/AVX2 blocks accessing 39-bit fastmem directly and synchronizing via `ExclusiveMonitor` (`LDXR`/`STXR`) and `KAddressArbiter`.
3. **CMIF IPC & GPU Submission (`service/nvdrv` → `dma_pusher.cpp` → `engines/maxwell_3d.cpp`):**
   - The game issues `svcSendSyncRequest` to `nvdrv` with a `GPFIFO` push-buffer; `dma_pusher` translates 40-bit GPU virtual addresses via `video_core/memory_manager`, executes MME macros (`macro_turing_jit.h`), and dispatches `Maxwell3D` / `KeplerCompute` draws.
4. **SSA Shader Recompilation & Vulkan Draw (`src/shader_recompiler/` → `renderer_vulkan/`):**
   - On a shader miss, `shader_recompiler` decodes Maxwell SASS, runs 20+ SSA IR passes (`global_memory_to_storage_buffer_pass`, `lower_fp16_to_fp32`, `vendor_workaround_pass`), and emits binary **SPIR-V** directly to `renderer_vulkan` (async worker threads + `shader_cache_v2`).
   - `BufferCache` and `TextureCache` synchronize dirty 4 KB pages from `GpuDirtyMemoryManager` and submit Vulkan draws.
5. **Presentation & ADSP Audio (`host_vsync.cpp`, `audio_core/adsp/`):**
   - `vi` flips the swapchain on 60 Hz `host_vsync`, while `audio_render_manager` processes 5 ms ADSP command lists into Cubeb/SDL2.
