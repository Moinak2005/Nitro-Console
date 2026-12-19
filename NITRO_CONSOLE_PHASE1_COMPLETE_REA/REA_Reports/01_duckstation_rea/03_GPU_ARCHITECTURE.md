# 03 — GPU Architecture & Rendering Pipeline

**Research Subject:** DuckStation (`src/core/gpu*.{h,cpp}`, `src/core/video_thread*.{h,cpp}`, `src/util/gpu_device.{h,cpp}`)  
**Target GPU:** Sony PlayStation 1 GPU (CXD8514Q / CXD8561Q)

---

## 1. Original PS1 GPU Hardware Architecture (`src/core/gpu_types.h`, `src/core/gpu.h`)

The PS1 GPU is a fixed-function 2D rasterizer (3D projection is performed entirely on the CPU/GTE) operating on a **1 MB unified 16-bit VRAM** arranged as **1024 × 512 halfwords** (`VRAM_WIDTH = 1024`, `VRAM_1MB_HEIGHT = 512`, `VRAM_1MB_SIZE = 1048576` bytes; DuckStation also supports an optional 2 MB VRAM mode of `1024 × 1024`).

### 1.1 Unified VRAM Layout & Addressing
- Framebuffers, textures, and Color Lookup Tables (CLUTs) all coexist in the same 1024×512×16-bit address space—there is no hardware separation between render targets and textures.
- **Texture Pages:** Divided into 64×256-halfword pages (`VRAM_PAGE_WIDTH = 64`, `VRAM_PAGE_HEIGHT = 256`, 16 pages wide × 2 high in 1 MB mode). A single 256×256 texture spans:
  - **4-bit paletted (`Palette4Bit`):** 64 halfwords wide (4 pixels/halfword), indexed into a 16-entry CLUT (`g_gpu_clut`).
  - **8-bit paletted (`Palette8Bit`):** 128 halfwords wide (2 pixels/halfword), indexed into a 256-entry CLUT.
  - **15-bit direct (`Direct16Bit`):** 256 halfwords wide (1 pixel/halfword, `RGB555` + bit 15 semi-transparency/mask bit).
- **24-bit Display Mode:** Used primarily for MDEC FMVs; stores 3 bytes per pixel (`RGB888`) directly in VRAM, decoded only at CRTC scanout.

### 1.2 Command Ports & Status Registers (`src/core/gpu.cpp`, `gpu_types.h`)
Mapped at `0x1F801810`–`0x1F801817`:
- **`GP0` (`0x1F801810` write) / `GPUREAD` (`0x1F801810` read):** 16-word command FIFO accepting rendering primitives (Flat/Gouraud/Textured Triangles & Quads, Lines/Polylines, Variable/1×1/8×8/16×16 Rectangles/Sprites), VRAM transfers (Fill, CPU↔VRAM, VRAM→VRAM), drawing environment commands (`E1h` DrawMode, `E2h` TextureWindow, `E3h`/`E4h` DrawingArea, `E5h` DrawingOffset, `E6h` MaskBit), and `1Fh` GPU IRQ.
- **`GP1` (`0x1F801814` write) / `GPUSTAT` (`0x1F801814` read):** Control commands (`00h` ResetGPU, `01h` ClearFIFO, `02h` AckIRQ, `03h` DisplayDisable, `04h` DMADirection, `05h` DisplayStartAddress, `06h`/`07h` Horizontal/Vertical DisplayRange, `08h` DisplayMode, `09h` SetVRAMSize). `GPUSTATReg` (`gpu_types.h:158-205`) exposes active draw mode, interlacing field, DMA request/ready flags, and idle status.

### 1.3 Semi-Transparency, Dithering & Mask Bit
- **4 Semi-Transparency Blend Modes (`GPUTransparencyMode`):**
  - Mode 0: `0.5 * B + 0.5 * F`
  - Mode 1: `B + F`
  - Mode 2: `B - F`
  - Mode 3: `B + 0.25 * F`
- **Mask Bit (`GPUSTAT` bits 11–12):** Bit 15 of every 16-bit VRAM pixel acts as both a semi-transparency flag (for textures) and a 1-bit stencil mask (`set_mask_while_drawing`, `check_mask_before_draw`).
- **4×4 Ordered Dithering:** Applied to Gouraud-shaded and texture-modulated primitives when enabled (`E1h` bit 9), truncating 8-bit RGB channels to 5-bit VRAM precision.

---

## 2. DuckStation's Split GPU Architecture

DuckStation cleanly separates **PS1 GPU hardware emulation** from **host rendering**:

1. **Frontend State Machine (`namespace GPU`, `src/core/gpu.{h,cpp}`):**
   - Runs on the CPU emulation thread.
   - Parses `GP0`/`GP1` commands, manages the 16-word FIFO, tracks `GPUSTAT`, computes exact command execution ticks (`AddCommandTicks`), drives the CRTC scanline/HBlank/VBlank timing event (`CRTCTickEvent`), and maintains a shadow copy of 16-bit VRAM (`g_vram`) for software mode / CPU readbacks.
   - Emits normalized backend commands (`GPUBackendDrawPolygonCommand`, `GPUBackendDrawPrecisePolygonCommand`, `GPUBackendDrawRectangleCommand`, `GPUBackendDrawLineCommand`, `GPUBackendUpdateDisplayCommand`) via `GPUBackend` (`src/core/gpu_backend.{h,cpp}`).

2. **Host Thread Decoupling (`VideoThread`, `src/core/video_thread.{h,cpp}`):**
   - Optional dedicated rendering thread consuming queued `GPUBackend` commands over a lock-free/synchronized command queue (`video_thread_commands.h`).
   - Synchronizes only on CPU VRAM readbacks (`ReadVRAM`), state loads, or frame pacing boundaries.

3. **Hardware Renderer (`GPU_HW`, `src/core/gpu_hw.{h,cpp}`):**
   - **Virtual VRAM Texture:** Allocates a host render target of `(1024 * scale) × (512 or 1024 * scale)` (default RGBA8 or RGBA5551) plus a separate read texture (`m_vram_read_texture`) updated lazily via dirty rectangle tracking (`AddWrittenRectangle`, `AddDrawnRectangle`, `CheckForTexPageOverlap`) to handle PS1 games that render to VRAM and immediately sample that same region as a texture.
   - **Vertex Batching (`BatchVertex`, 32 bytes aligned):** Accumulates vertices `(x, y, z, w, color, texpage, u, v, uv_limits)` into dynamic host stream buffers, flushing only when `BatchConfig` (texture mode, transparency mode, dithering, mask bit, depth test) or texture-page overlap forces a barrier.
   - **Mask Bit Emulation:** Uses either a depth buffer (`write_mask_as_depth` — mapping bit 15 to depth `0.0`/`1.0`) or **Rasterizer Ordered Views / Fragment Shader Interlock (`use_rov`)** where supported by D3D12/Vulkan for exact per-pixel read-modify-write masking and blending.
   - **Semi-Transparency Emulation (`BatchRenderMode`):** Uses hardware **dual-source blending** (`TransparentAndOpaque`), two-pass split (`OnlyOpaque` + `OnlyTransparent`), or **ShaderBlend / Framebuffer Fetch / ROV** when exact per-texel transparency modulation is needed (because PS1 textures can mix opaque and semi-transparent texels within the same triangle via CLUT bit 15).
   - **PGXP & Upscaling:** Supports up to 32× internal resolution (`MAX_RESOLUTION_SCALE = 32`), MSAA, PGXP Z-buffer (`use_depth_buffer`), adaptive/box downsampling, and custom texture replacement (`GPUTextureCache`, `gpu_hw_texture_cache.{h,cpp}`).

4. **Software Renderer (`GPU_SW`, `src/core/gpu_sw.{h,cpp}`, `gpu_sw_rasterizer*.{h,cpp,inl}`):**
   - Executes pixel-exact PS1 integer rasterization directly into `g_vram` on the CPU (with an AVX2 SIMD fast path in `gpu_sw_rasterizer_avx2.cpp`), then uploads only the active CRTC display rectangle to a host `GPUTexture` for scanout. Serves as the accuracy gold standard.

---

## 3. Shader Generation & Graphics API Translation (`GPU_HW_ShaderGen`, `GPUDevice`)

- **Dynamic Shader Synthesis (`src/core/gpu_hw_shadergen.{h,cpp}`, `src/util/shadergen.{h,cpp}`):**
  - Instead of shipping hundreds of static shaders, `GPU_HW_ShaderGen` generates GLSL/HLSL/MSL source strings at runtime parameterized by `BatchVertexShaderSelector` (12 bitflags) and `BatchFragmentShaderSelector` (25+ flags/enums covering texture mode, CLUT lookup, texture window masking, dithering, ROV, interlacing, MSAA, 2 MB VRAM).
  - Also synthesizes specialized shaders for VRAM Fill, VRAM Write (from texel buffer/SSBO), VRAM Copy, VRAM Readback (compute or fragment), Depth/Mask sync, Adaptive Downsample, and Display Scanout.
  - Compiles GLSL → SPIR-V via `shaderc` (`util/spirv_module.{h,cpp}`) and cross-compiles to HLSL/MSL via `SPIRV-Cross` as needed, caching compiled pipelines on disk keyed by `shader_cache_version.h`.
- **Host Graphics API Abstraction (`GPUDevice`, `src/util/gpu_device.{h,cpp}`):**
  - Clean abstract interface with 5 concrete backends: `D3D11Device`, `D3D12Device` (using `D3D12MA`), `VulkanDevice`, `OpenGLDevice`, and `MetalDevice`.
  - Exposes `GPUTexture`, `GPUSampler`, `GPUShader`, `GPUPipeline`, `GPUTextureBuffer`, `GPUSwapChain`, and `StreamBuffer`.

---

## 4. Proposed Nitro Console GPU Implementation

1. **Universal Graphics Abstraction Layer (C++20 — DirectX 12 & Vulkan):** Since Nitro Console targets Windows, implement a lean, modern `Nitro::GfxDevice` supporting **DirectX 12** (primary Windows backend) and **Vulkan** (secondary/cross-vendor), exposing command lists, descriptor heaps, dynamic ring buffers, ROV/fragment-interlock queries, dual-source blend, and a disk-backed PSO/shader cache.
2. **PS1 GPU Core (Console-Specific):** Implement the exact GP0/GP1 state machine, 16-word FIFO, CRTC scanline generator, and a reference software rasterizer first (for bit-exact verification), followed by a hardware-accelerated `Ps1HardwareRenderer` that maps 1 MB/2 MB VRAM to a host texture, tracks dirty VRAM rects, and compiles specialized HLSL/SPIR-V shaders for 4-bit/8-bit CLUT, semi-transparency, and mask-bit emulation.
3. **Async Presentation:** Feed rendered frames into Nitro Console's existing Windows swapchain/viewport via a decoupled render queue so UI responsiveness is never blocked by emulation timing.
