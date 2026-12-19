# 03 — GPU Architecture: VIF, GIF & Graphics Synthesizer (GS)

**Research Subject:** PCSX2 (`pcsx2/Vif*`, `pcsx2/Gif*`, `pcsx2/MTGS*`, `pcsx2/GS/*`)  
**Target GPU:** Sony PlayStation 2 Graphics Synthesizer (GS) + VIF0/1 + GIF

---

## 1. Original PS2 Graphics Pipeline (VIF → VU → GIF → GS)

Unlike modern programmable-shader GPUs, the PS2 separates **geometry transformation** (done on EE/VU0/VU1) from **rasterization** (done on the fixed-function Graphics Synthesizer):

1. **VIF0 & VIF1 (`pcsx2/Vif.{h,cpp}`, `Vif_Unpack*.{h,cpp}`, `Vif_Dynarec.cpp`):**
   - Decompress and unpack packed vertex attributes (`UNPACK` modes: `S_32`, `V2_16`, `V3_8`, `V4_5`, etc., with row/col mask & offset addition) from EE DMA into VU0/VU1 data memory.
   - PCSX2 dynamically recompiles `UNPACK` routines (`Vif_Dynarec.cpp` + `Vif_UnpackSSE.cpp`) into host SSE/AVX2 kernels because vertex unpacking is a major hot path.
   - `VIF1` also supports `DIRECT` / `DIRECTHL` commands that bypass VU1 and stream GS packets straight to **GIF Path 2**, plus **MFIFO** (Memory FIFO ring buffer in EE RAM via `Vif1_MFIFO.cpp`).

2. **GIF — Graphics Interface (`pcsx2/Gif_Unit.{h,cpp}`):**
   - Arbitrates three input paths into the GS:
     - **Path 1 (Highest Priority):** VU1 `XGKICK`.
     - **Path 2 (Medium Priority):** VIF1 `DIRECT` / `DIRECTHL`.
     - **Path 3 (Lowest Priority):** EE DMA Channel 2 (`GIF`).
   - Parses 128-bit `GIFtag` headers (`HW_Gif_Tag`: `NLOOP`, `EOP`, `PRE`, `PRIM`, `FLG`, `NREG`, `REGS[2]`) in three modes: **PACKED** (`GIF_FLG_PACKED`), **REGLIST** (`GIF_FLG_REGLIST`), and **IMAGE** (`GIF_FLG_IMAGE` raw VRAM uploads).

3. **Graphics Synthesizer — GS (`pcsx2/GS/GSState.{h,cpp}`, `GSLocalMemory.{h,cpp}`):**
   - Fixed-function 147.456 MHz rasterizer with **4 MB of embedded DRAM (eDRAM)** offering ~48 GB/s internal bandwidth.
   - **Complex Swizzled Memory Layout (`GSLocalMemory`):** The 4 MB eDRAM is organized into **8 KB Pages**, **256-byte Blocks**, and **64-byte Columns** with format-dependent swizzling (`PSMCT32`, `PSMCT24`, `PSMCT16`, `PSMCT16S`, `PSMT8`, `PSMT4`, `PSMZ32`, `PSMZ24`, `PSMZ16`, `PSMZ16S`). Games routinely reinterpret the same eDRAM bytes as 32-bit color, 24-bit Z, 8-bit paletted textures, or CLUTs simultaneously ("channel/texture shuffles").
   - **Two Independent Drawing Contexts (Context 0 & Context 1):** Each has its own `FRAME`, `ZBUF`, `TEX0`, `TEX1`, `CLAMP`, `ALPHA`, `TEST`, `SCISSOR`, `XYOFFSET`.
   - **Unique Hardware Features:**
     - **Destination Alpha Test (`DATE`):** Per-pixel discard based on the destination framebuffer's alpha bit.
     - **Alpha Blending with Fixed Alpha (`FIX`) & Range 0..255 (128 = 1.0):** Supports `Cd`/`Cs`/`0` combinations exceeding standard `[0,1]` host blending, requiring **Dual-Source Blending** or **Fragment Shader Interlock / ROV** (`GSRendererHW`).
     - **Alpha Test Fail Actions (`AFAIL`):** On alpha-test failure, PS2 can still write *only* RGB (`AFAIL_FB_ONLY`), *only* Z (`AFAIL_ZB_ONLY`), or RGB without Alpha (`AFAIL_RGB_ONLY`).
     - **24-bit/32-bit Z-Buffer (`ZBUF`):** Reversed or arbitrary integer depth comparisons; `ZTE == 0` disables depth writes on real hardware (`GSRendererHW.h:68`).

---

## 2. PCSX2's Multi-Threaded GS (`MTGS`) & Rendering Backends

### 2.1 `MTGS` Decoupling (`pcsx2/MTGS.{h,cpp}`)
- EE/GIF/MTVU write raw GIF packets (`GIFPath1`, `GIFPath2`, `GIFPath3`, `GSPacket`, `MTVUGSPacket`, `VSync`, `InitAndReadFIFO`) into an **8 MB ring buffer** (`RingBufferSize = 1 << 19` 128-bit qwords).
- The GS thread drains the ring buffer asynchronously, invoking `GSState` → `GSRendererHW` or `GSRendererSW`. Only GS→EE VRAM readbacks (`InitAndReadFIFO`), save states (`Freeze`), or ring-buffer-full conditions stall the EE thread (`WaitGS()`).

### 2.2 Hardware Renderer (`GSRendererHW`, `pcsx2/GS/Renderers/HW/`)
- **Host Texture Cache (`GSTextureCache`):** Tracks active 4 MB eDRAM regions as host GPU render targets (`Target`), depth-stencil targets, and sampled textures (`Source`)—supporting upscaling while detecting **texture shuffles**, **CLUT draws** (`CLUTDrawOnGPU` / `CLUTDrawOnCPU`), **partial clears**, and **framebuffer-to-texture reinterpretation**.
- **Dynamic Shader Pipeline (`GSDevice`, `pcsx2/GS/Renderers/{DX12,Vulkan,DX11,OpenGL,Metal}/`):**
  - Generates specialized vertex/geometry/pixel shaders keyed by GS state (palette lookup, texture wrap/region clamp, `ATST`/`AFAIL`, `DATE` barrier/primid, fog, dithering, colclip, channel shuffle, hardware vs. software-style blending).
  - Supports **DirectX 12** (`D3D12MA`), **Vulkan**, **DirectX 11**, **OpenGL**, and **Metal**, plus post-processing (`DoMerge` CRTC circuit blending, `DoInterlace`, `DoFXAA`, `DoCAS`).
- **Hybrid Software Sprite Fallback (`SwSpriteRender`):** Complex overlapping/palette-swizzled 2D effects can selectively render into CPU `GSLocalMemory` and upload back to the hardware texture cache.

### 2.3 Software Renderer (`GSRendererSW`, `pcsx2/GS/Renderers/SW/`)
- Multi-threaded, **Multi-ISA SIMD** (`SSE4.1` / `AVX2` / `AVX-512` / `NEON` via `MultiISA.h`) software rasterizer operating directly on the exact 4 MB swizzled `GSLocalMemory`. Provides near-100% accuracy for games with heavy eDRAM reinterpretation or exotic blending.

---

## 3. Proposed Nitro Console PS2 GPU Implementation

1. **Share `Nitro::Gfx` (D3D12/Vulkan + RenderThread + PSO Cache):** Reuse the exact same host `Nitro::Gfx::IDevice` and disk shader cache built for `Nitro.PS1`, extending it with `DATE` (barrier/ROV), dual-source blend, and compute-shader swizzle/unswizzle helpers.
2. **PS2-Specific `Nitro::PS2::GsFrontend` & `GsHwRenderer`:**
   - Implement exact 4 MB `GsLocalMemory` swizzle tables (`PSMCT32/24/16`, `PSMT8/4`, `PSMZ32/24/16`) and a Multi-ISA SIMD `GsSwRenderer` as the accuracy oracle.
   - Implement `GsHwRenderer` with a page-tracked `GsTextureCache` handling eDRAM reinterpretation, CLUT updates, and `AFAIL`/`DATE` blending on D3D12/Vulkan via an 8 MB SPSC `MtGsRingBuffer`.
