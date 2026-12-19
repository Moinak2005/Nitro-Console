# 03 — GPU Architecture & Rendering Pipeline (PPSSPP / PlayStation Portable)

## 1. Target GPU: PSP Graphics Engine (GE)

The PSP's **Graphics Engine (GE)** is a 166 MHz **fixed-function 3D rasterizer** (no programmable guest shaders) with surprisingly rich geometry features for a 2004 handheld:
- **256 24-bit Command Registers (`GPU/GPUState.h` — `GEState::cmdmem[256]`):** Encoded as 32-bit words (`[31:24]` opcode, `[23:0]` data), submitted via memory-resident **Display Lists** (`sceGeListEnQueue`).
- **2 MB Embedded DRAM (eDRAM) VRAM (`VRAM_SIZE = 0x00200000`):** Holds active color framebuffers, 16-bit depth/stencil buffers, and swizzled textures with ultra-high on-die bandwidth.
- **Fixed-Function Features:**
  - Hardware Transform & Lighting (up to 4 lights, directional/point/spot, specular).
  - **Hardware Skeletal Skinning** (up to 8 bone matrices per vertex) & **Morph Targets** (up to 8 weights).
  - **Hardware Bezier & Spline Surface Tessellation** (`GPU/Common/SplineCommon.{h,cpp}`).
  - **Through-Mode (`GE_VTYPE_THROUGH`):** Pre-transformed 2D screen-space vertices bypassing transform/lighting/clipping.
  - **CLUT (Paletted Textures):** 4-bit/8-bit/16-bit/32-bit indexed textures dynamically decoded via GPU shaders (`DepalettizeShaderCommon.{h,cpp}`).
  - **Non-Standard Blending & Stencil Tricks:** `GE_BLENDMODE_ABSDIFF`, color-test/alpha-test, and arbitrary VRAM reinterpretation (rendering to a 16-bit buffer and reading it back as a 32-bit texture or CLUT — handled by `ReinterpretFramebuffer.{h,cpp}`).

---

## 2. Display-List Execution & Frontend (`GPU/GPUCommon.{h,cpp}`, `GPU/GPUCommonHW.{h,cpp}`)

- **Display List Queue (`GPUCommon::dls[64]`, `dlQueue`):**
  - Games enqueue display lists via `sceGeListEnQueue` (optionally with a **stall address** so the CPU can stream commands ahead of the GE).
  - `ProcessDLQueue()` iterates active display lists and dispatches into `FastRunLoop(DisplayList &list)` (tight inline switch over `cmdmem` updates) or `SlowRunLoop()` (when debugger breakpoints are active).
  - Supports nested `CALL`/`RET`, `JUMP`/`BJUMP`, `SIGNAL`/`FINISH` interrupts back to the CPU, and `BBOX` bounding-box culling tests.
- **State Diffing (`GPUState.cpp`, `GPUStateUtils.{h,cpp}`):**
  - `ExecuteOp(u32 op, u32 diff)` tracks dirty state bits (`DIRTY_VERTEXSHADER_STATE`, `DIRTY_FRAGMENTSHADER_STATE`, `DIRTY_TEXTURE_IMAGE`, `DIRTY_BLEND_STATE`) so consecutive register writes batch cleanly until a `PRIM`, `BEZIER`, or `SPLINE` draw command triggers a flush.

---

## 3. High-Speed Geometry & JIT Vertex Decoding (`GPU/Common/VertexDecoder*`)

PSP vertex streams pack attributes tightly (e.g., 8-bit normals, 16-bit UVs, 565/4444/5551 colors, 8-bit bone weights, optional alignment padding) in formats modern Vulkan/D3D12 APIs cannot bind natively.
- **JIT Vertex Decoder (`VertexDecoderCommon.{h,cpp}`, `VertexDecoderX86.cpp`, `VertexDecoderArm64.cpp`):**
  - Keyed by the 24-bit `GE_CMD_VERTEXTYPE` register, PPSSPP dynamically JIT-compiles a tiny specialized x64/ARM64 loop that reads raw PSP vertices from `Memory::base` and emits clean, 32-bit aligned float/normalized structs into a streaming GPU vertex buffer.
  - **Software Transform Fallback (`SoftwareTransformCommon.{h,cpp}`):** Used for complex edge cases (hardware clipping quirks, certain through-mode/depth-range edge cases, or software-rasterized depth readbacks via `DepthRaster.{h,cpp}`).

---

## 4. Dynamic Shader Generation & `thin3d` RHI (`GPU/Common/` + `Common/GPU/`)

Because the PSP GE is fixed-function, PPSSPP translates active `GEState` combinations into **uber-compact specialized host shaders** on the fly:
1. **State Hashing (`ShaderId.{h,cpp}`):** Packs all shader-relevant GE state (skinning bone count, light count/types, fog, texfunc, alpha test, color test, blend emulation, flat shading) into compact `VShaderID` / `FShaderID` bitfields.
2. **Code Generation (`VertexShaderGenerator.{h,cpp}`, `FragmentShaderGenerator.{h,cpp}`):** Emits clean GLSL/HLSL/MSL source using `Common/GPU/ShaderWriter.{h,cpp}`, then translates via `ShaderTranslation.{h,cpp}` (`glslang` + `SPIRV-Cross`) for the active backend.
3. **Thin Graphics Abstraction (`Common/GPU/thin3d.h` — MIT Licensed):**
   - Provides a uniform `Draw::DrawContext` interface (`Vulkan`, `D3D11`, `OpenGL/GLES`, `Metal`) for pipelines, framebuffers, textures, samplers, and push-constants/UBOs.
   - Notably, **Vulkan** (`GPU/Vulkan/`) is PPSSPP's fastest backend on Windows/Android due to low draw-call overhead, explicit pipeline caching, and clean framebuffer-fetch / barrier control.
4. **Framebuffer & Texture Management (`FramebufferManagerCommon`, `TextureCacheCommon`, `TextureDecoder`, `TextureScalerCommon`):**
   - Tracks `VirtualFramebuffer` entries mapped to PSP's 2 MB VRAM addresses, handling render-to-texture, copy-block (`sceGeTransfer`), depth-buffer reuse, and optional xBRZ/upscaling + custom texture replacement (`TextureReplacer`).

---

## 5. Architectural Takeaways for Nitro Console

- **JIT Vertex Unpacking (`Nitro.Gfx::VertexJit`):** Reusable across fixed-function/legacy consoles (PSP, GameCube/Wii GX, Original Xbox NV2A) that pack non-standard vertex attribute formats.
- **Bitfield Shader-ID Generator (`ShaderId` → `ShaderWriter` → `SPIR-V`):** Cleanly complements RPCS3's microcode decompiler inside `Nitro.Gfx`—Nitro's RHI can host both **fixed-function shader generators** (PSP, GC/Wii) and **microcode shader decompilers** (PS3, Xbox 360, Switch) behind one Vulkan/D3D12 `PipelineCache`.
- **`thin3d` Design Reference:** Demonstrates how lean a cross-backend graphics RHI should stay—handling only resource lifecycle, render passes, and PSOs while keeping console-specific VRAM/texture semantics in the console profile.
