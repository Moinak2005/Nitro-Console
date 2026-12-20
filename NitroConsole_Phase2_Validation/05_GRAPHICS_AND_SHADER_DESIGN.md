# 05 — Graphics & Shader Translation Design (`Nitro.Gfx`)

**Purpose:** Redesign `Nitro.Gfx` as a **capability-based rendering framework** that cleanly separates **host Graphics API abstraction (Vulkan / D3D12)** from **console-specific GPU semantics**, while guaranteeing **software renderer / accuracy fallback paths** wherever modern PC GPUs cannot natively reproduce original hardware.

---

## 1. Two-Layer Graphics Architecture

### Layer A — Shared `Nitro.Gfx` Host RHI & Optional Toolkits (`NEW_IMPLEMENTATION`)
`Nitro.Gfx` owns **host GPU mechanics only**:
1. **Thin Vulkan & D3D12 RHI (`IGfxDevice`, `ICommandList`, `ITexture`, `IBuffer`, `IPipeline`, `ISwapchain`):** Manages device creation on the host `HWND`, memory allocation (`VMA` / D3D12MA), command-list recording, synchronization barriers, and presentation.
2. **Explicit Host Capability Manifest (`GfxCapabilities`):** Queried once at session start so each console profile selects the highest-accuracy rendering path supported by the user's GPU:
   - `supports_rov` (D3D12 Rasterizer Ordered Views) / `supports_fragment_shader_interlock` (Vulkan `EXT_fragment_shader_interlock`)
   - `supports_dual_source_blend`, `supports_logic_op`, `supports_bindless_descriptors`
   - `supports_fp16`, `supports_int64`, `supports_geometry_shader`, `supports_compute_shader`
   - `gpu_vendor` (`Nvidia`, `AMD`, `Intel`, `Unknown` — for driver workaround selection)
3. **Optional Shared Rendering Helpers (Opt-In per Profile):**
   - `AsyncPipelineCompiler` + persistent disk `PipelineCache`
   - `ShaderIr` + SPIR-V / DXIL emission helpers (used by programmable-shader profiles)
   - `ShaderWriter` (text/bitfield shader builder for fixed-function profiles)
   - `VertexJit` (x64 dynamic vertex-format unpacker for PSP GE / GC-Wii GX / Xbox NV2A)
   - `SoftwareFramePresenter` (zero-copy staging texture upload so any console's **CPU software renderer** presents cleanly through the exact same `HWND` swapchain!)

### Layer B — Console-Specific GPU Implementations (Owned by Each Profile)
Each console profile implements its own command processor, VRAM/texture layout, blending rules, shader frontend, and accuracy fallback:

| Console Profile | GPU Semantics Owned by Profile | Primary Hardware Strategy | Accuracy / Software Fallback | Feasibility |
| :--- | :--- | :--- | :--- | :--- |
| **`Nitro.PS1`** | GP0/GP1 packets, 1 MB 16-bit VRAM, 4 semi-transparency modes, 15-bit dithering, affine UVs | Vulkan/D3D12 hardware renderer + PGXP | **Full CPU Software Renderer** (exact 15-bit blending/mask-bit parity) | `ADAPTABLE` |
| **`Nitro.PS2`** | GS 4 MB eDRAM swizzling, CLUT palettes, DATE/alpha-test, framebuffer-as-texture | Dedicated **MTGS** thread + `TextureCache` + ROV/interlock or multi-pass blending | **CPU Software GS Renderer** with runtime-dispatched AVX2 optimization, SSE2 baseline, and scalar reference fallback for broken/exotic blend games | `ADAPTABLE` |
| **`Nitro.PS3`** | NV47 FIFO + flattener, 128-bit VP/FP microcode, ZCULL, morton swizzle | Vulkan/D3D12 + `ShaderIr` + **Async Uber-Shader Interpreter** fallback | Exact-float / strict-rendering mode (disables aggressive surface caching) | `ADAPTABLE` |
| **`Nitro.PSP`** | GE 256-reg display lists, 2 MB VRAM, 8-bone skinning, Bezier/Spline, CLUT | `VertexJit` + bitfield `ShaderId` → `ShaderWriter` → Vulkan/D3D12 | Software transform + CPU depth rasterizer + **Software GE Fallback** | `ADAPTABLE` |
| **`Nitro.GCWii`** | GX CP/XF/BP, 16-stage TEV combiner, 2 MB EFB, SSBO Bounding Box | `VertexJit` + **Hybrid UberShaders** + `AsyncShaderCompiler` (Vulkan/D3D12) | Synchronous/Exclusive UberShader mode + **Software GX Fallback** | `ADAPTABLE` |
| **`Nitro.Xbox`** | NV2A `PMC`/`PFIFO`/`PGRAPH`, 128-bit VSH + 8-stage Register Combiners, UMA surfaces | Vulkan/D3D12 + UMA dirty-page surface cache + compute deswizzle | Strict readback sync mode when CPU pokes active render targets | `ADAPTABLE` |
| **`Nitro.Xbox360`** | Xenos PM4 packets, 96-bit VLIW unified microcode, `MemExport`, **10 MB tiled EDRAM** | Direct binary DXBC/SPIR-V + 512 MB `GpuSharedMemory` + **D3D12 ROV / Vulkan Interlock** (when `GfxCapabilities::supports_rov` / `supports_fragment_shader_interlock`) | **Native Render-Target EDRAM fallback** (when host lacks ROV/interlock) + CPU `ShaderInterpreter` for debugging | `ADAPTABLE` / `UNPROVEN` (ROV edge cases) |
| **`Nitro.Switch`** | Tegra X1 Maxwell 3D/Compute/DMA/2D, 40-bit GMMU, GOB tiling, 64-bit SASS | **Vulkan primary** + SSA `ShaderRecompiler` (direct SPIR-V + vendor workarounds) + `BufferCache`/`TextureCache` | Conservative sync / host-memory readback mode (`Sync` accuracy level) | `ADAPTABLE` |

---

## 2. Capability-Gated Feature Policy

No console profile may blindly assume a host GPU feature exists:
- **ROV / Interlock Missing:** `Nitro.Xbox360` falls back cleanly from ROV EDRAM to Native Render-Target EDRAM; `Nitro.PS2` falls back from single-pass interlock blending to multi-pass barriers or Software GS.
- **FP16 / INT64 Missing:** FP16-to-FP32 lowering is permitted only when guest rounding and conversion semantics are preserved. INT64 must use native 64-bit operations or a correct pair-of-32-bit/software implementation; a generic INT64-to-INT32 lowering is not valid.
- **Cold Shader Cache:** Profiles with large shader permutations (`Nitro.GCWii`, `Nitro.PS3`, `Nitro.Switch`, `Nitro.Xbox360`) use `AsyncPipelineCompiler` + UberShader/interpreter fallback or direct binary SPIR-V/DXBC to prevent frame-time hitches.

---

## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes earlier fallback and capability assumptions.

### Canonical names and capability query
Use `SoftwareFramePresenter` and `GfxCapabilities::supports_*` consistently. Vulkan and D3D12 feature discovery is API-specific; do not infer feature parity between the two backends.

### Correct shader fallback semantics
FP16-to-FP32 lowering is allowed only where guest rounding and conversion points remain correct. A generic `INT64`-to-`INT32` lowering is invalid; use native 64-bit operations or a correct pair-of-32-bit/software implementation.

### Ordered operations and renderer tiers
ROV and fragment interlock are usable only after exact feature and driver checks. Multi-pass barriers or native render-target fallbacks are acceptable only when console-specific tests prove matching ordering, blending, depth, and framebuffer-feedback semantics. Otherwise use a validated software renderer or report the mode unsupported. Each profile reports one of: validated hardware path, validated alternate hardware path, software path, or unsupported.

### Presenter, device loss, and accuracy
`SoftwareFramePresenter` consumes a CPU-owned frame buffer with explicit format, pitch, dimensions, and lifetime. A GPU upload is an optional presentation route, not a device-independent fallback. Treat Vulkan out-of-date/suboptimal swapchain statuses separately from device loss; treat D3D12 device removal/reset separately and record the removal reason. Quiesce submissions/workers before recreating device-dependent resources. If recovery fails, leave the session in a safe reported state.

Software reference output is compared exactly. Hardware output uses per-feature tolerances and mismatch limits; PSNR/SSIM are supplemental only. Test blending, depth, dithering, mask bits, alpha test, and framebuffer feedback separately.
