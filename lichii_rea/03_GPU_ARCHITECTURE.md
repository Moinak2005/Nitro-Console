# 03 — GPU Architecture & SSA Shader Recompiler (Lichii / Nintendo Switch)

## 1. Target GPU: NVIDIA Tegra X1 Maxwell (GM20B)

Unlike older consoles with fixed-function combiners, the Nintendo Switch contains a genuine **modern NVIDIA Maxwell GPU** (256 CUDA cores, full compute shaders, bindless textures, hardware tessellation, and a dedicated **40-bit GPU Virtual Memory MMU**). Games submit commands through Horizon OS's `nvdrv` service into `GPFIFO` push-buffers consumed by `dma_pusher.{h,cpp}` and `engines/puller.{h,cpp}`:

### Maxwell GPU Sub-Engines (`src/video_core/engines/`)
| Engine | Verified Source Files | Hardware Responsibility |
| :--- | :--- | :--- |
| **Maxwell 3D** | `maxwell_3d.{h,cpp}`, `draw_manager.cpp` | Full programmable 3D graphics pipeline (VS, TCS, TES, GS, FS), constant buffers, viewports, render targets |
| **Kepler Compute** | `kepler_compute.{h,cpp}` | General-purpose compute shader dispatch (`QMD` — Queue Meta Data, `front_qmd.h`, `native_qmd.h`) |
| **Maxwell DMA** | `maxwell_dma.{h,cpp}` | High-speed pitch-linear ↔ block-linear (GOB tiled) memory copies & clears |
| **Fermi 2D** | `fermi_2d.{h,cpp}` | 2D surface blits, format conversions, and stretching |
| **Kepler Memory** | `kepler_memory.{h,cpp}`, `engine_upload.{h,cpp}` | Inline GPU memory uploads (I2M) |
| **MME Macro Engine** | `macro.{h,cpp}`, `macro_turing.h`, `macro_turing_jit.h` | Programmable GPU command-processor macros (accelerated via a dedicated **Macro JIT**!) |
| **Host1x / NVDEC** | `cdma_pusher.{h,cpp}`, `host1x/` | Hardware H.264/VP8/VP9 video decoding and syncpoints |

---

## 2. Dedicated SSA Shader Recompiler (`src/shader_recompiler/`)

Lichii's `shader_recompiler/` is a standalone, modular compiler converting **NVIDIA Maxwell SASS** (and Turing extensions) binary shader microcode directly into host **SPIR-V** (Vulkan) or **GLSL** (OpenGL):

1. **Frontend (`shader_recompiler/frontend/`):** Decodes 64-bit Maxwell SASS instructions (plus scheduling control words) into structured control flow and SSA IR.
2. **20+ Modular SSA IR Optimization Passes (`shader_recompiler/ir_opt/`):**
   - `ssa_rewrite_pass.cpp`, `constant_propagation_pass.cpp`, `dead_code_elimination_pass.cpp`, `identity_removal_pass.cpp`
   - `global_memory_to_storage_buffer_pass.cpp` (resolves Maxwell 64-bit bindless GPU pointers into Vulkan SSBO bindings!)
   - `lower_fp16_to_fp32.cpp`, `lower_fp64_to_fp32.cpp`, `lower_int64_to_int32.cpp` (portability passes for host GPUs lacking native FP16/FP64/INT64)
   - `texture_pass.cpp`, `dual_vertex_pass.cpp`, `geometry_compaction_pass.cpp`, `rescaling_pass.cpp`, `warp_shared_order_pass.cpp`
   - `vendor_workaround_pass.cpp` (compensates for NVIDIA/AMD/Intel/Qualcomm Vulkan driver quirks!)
3. **Direct Binary Backends (`shader_recompiler/backend/`):**
   - **`spirv/`:** Direct binary SPIR-V emitter for **`renderer_vulkan/`** (zero `glslang` text-parsing overhead!).
   - **`glsl/` & `glasm/`:** OpenGL / NVIDIA assembly fallback emitters.
4. **Async Shader Compilation & Disk Cache (`shader_cache_v2/`, `shader_jobs.h`, `pipeline_cache_files.h`, `shader_warm/`):** Compiles Vulkan pipelines asynchronously across worker threads and caches SPIR-V/pipelines to disk.

---

## 3. GPU Memory Management, Caches & Thread Split (`src/video_core/`)

- **GPU 40-Bit Virtual Memory (`video_core/memory_manager.{h,cpp}`, `pte_kind.h`):** Translates 40-bit Maxwell GPU virtual addresses to physical Switch DRAM (`DeviceMemory`) with page-table kind metadata (block-linear GOB layouts).
- **Unified Caches (`buffer_cache/`, `texture_cache/`, `query_cache/`, `fence_manager.h`):**
  - `BufferCache` and `TextureCache` track GPU buffers and block-linear GOB textures using CPU write-watch dirty pages (`gpu_dirty_memory_manager.h`, `invalidation_accumulator.h`), supporting resolution scaling, FSR (`fsr.h`), SMAA, and async readbacks (`nx2_async_readback.h`).
- **GPU Thread Split (`gpu_thread.{h,cpp}`, `gpu_split.{h,cpp}`):** Decouples CPU `GPFIFO` submission from Maxwell command parsing and Vulkan command-buffer recording/submission for higher multicore throughput.

---

## 4. Nitro Console GPU Architecture Takeaway

Lichii's `shader_recompiler/` + `video_core/` confirms that **Nitro Console's `Nitro.Gfx` architecture is now 100% future-proof across all 8 consoles**:
- Direct binary SPIR-V emission (shared with Xenia), async disk-backed PSO caching (shared with RPCS3/Dolphin/Xenia), paged GPU dirty-memory tracking (shared with xemu/Xenia/RPCS3), and vendor-workaround IR passes form one cohesive `Nitro.Gfx` engine—only the **Maxwell SASS frontend**, **40-bit GMMU**, and **MME Macro JIT** belong inside `Nitro.Switch`.
