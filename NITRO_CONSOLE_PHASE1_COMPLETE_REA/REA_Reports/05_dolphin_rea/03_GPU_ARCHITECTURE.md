# 03 — GPU Architecture & Hybrid UberShader Pipeline (Dolphin / GameCube & Wii)

## 1. Target GPU: Flipper (GameCube) & Hollywood (Wii) — GX Pipeline

Flipper (162 MHz) and Hollywood (243 MHz) implement Nintendo's **GX** fixed-function-plus-combiner 3D architecture across three internal units:
1. **Command Processor (`CPMemory.{h,cpp}`, `CommandProcessor.{h,cpp}`):** Consumes 32-byte FIFO bursts from the CPU Write Gather Pipe (`GPFifo`), decodes vertex streams (`OpcodeDecoding.{h,cpp}`), and feeds the XF/BP units.
2. **Transform Unit (`XFMemory.{h,cpp}`):** Hardware matrix palette skinning, texture-coordinate generation, and up to 8 hardware lights (`LightingShaderGen.{h,cpp}`).
3. **Blitting Processor & TEV Combiner (`BPMemory.{h,cpp}`, `BPFunctions.{h,cpp}`, `BPStructs.{h,cpp}`):**
   - **TEV (Texture Environment):** Up to **16 programmable fixed-function combiner stages** (`D + ((1 - C)*A + C*B)`), indirect texture lookups (bump mapping/water distortion), alpha compare, fog, and Z-texture depth modification.
   - **2 MB Embedded Framebuffer (EFB, `EFBInterface.{h,cpp}`):** Ultra-fast on-die render target (640×528 max) supporting direct CPU pixel pokes/peeks (`EFB Access`), hardware **Bounding Box (`BoundingBox.{h,cpp}`)** occlusion readbacks (used heavily by *Paper Mario: TTYD*), and copy-to-texture / copy-to-XFB (`FramebufferManager.{h,cpp}`).

---

## 2. JIT Vertex Loader & FIFO Dual-Core Execution

- **JIT Vertex Loader (`VertexLoaderX64.{h,cpp}`, `VertexLoaderARM64.{h,cpp}`, `VertexLoaderManager.{h,cpp}`):**
  - Like PPSSPP's `VertexDecoderX86`, GX vertex attributes can be indexed or direct in 8/16-bit quantized fixed-point formats. Dolphin dynamically JIT-compiles specialized x64/ARM64 vertex loaders per vertex-descriptor (`VAT`/`VCD`) to unpack raw FIFO bytes into GPU vertex buffers at native speed.
- **Dual-Core Asynchronous FIFO (`Source/Core/VideoCommon/Fifo.{h,cpp}`):**
  - Runs the CPU on one host thread and GX FIFO parsing + host GPU submission on a second host thread via a lock-free ring buffer.
  - Synchronizes explicitly only on deterministic hazard points (`Fifo::SyncGPUReason`: `EFBPoke`, `BBox`, `PerfQuery`, `Swap`, `Wraparound`, `AuxSpace`).

---

## 3. Dynamic Shader Generation & Hybrid UberShaders (`VideoCommon/`)

Because GX's 16-stage TEV combiner has millions of legal register combinations, naive on-demand shader compilation causes severe hitching on modern Vulkan/D3D12 drivers. Dolphin solved this industry-wide problem with **Hybrid UberShaders**:

1. **Specialized Shader Generators (`VertexShaderGen.{h,cpp}`, `PixelShaderGen.{h,cpp}`, `GeometryShaderGen.{h,cpp}`):**
   - Hash the active XF/BP/TEV state into compact UIDs and emit optimal specialized GLSL/HLSL shaders with zero dynamic branches.
2. **UberShaders (`UberShaderCommon.{h,cpp}`, `UberShaderVertex.{h,cpp}`, `UberShaderPixel.{h,cpp}`):**
   - A small set of precompiled GPU shaders that **interpret the full XF/BP/TEV register state from a UBO in a GPU loop**.
3. **Hybrid Async Pipeline (`AsyncShaderCompiler.{h,cpp}`, `ShaderCache.{h,cpp}`):**
   - On a specialized shader cache miss, Dolphin **immediately draws the frame using the UberShader** (zero stutter!) while enqueueing the specialized shader onto background `AsyncShaderCompiler` worker threads.
   - On subsequent frames, once compilation finishes, Dolphin seamlessly switches to the fast specialized pipeline and persists it to disk (`ShaderCache`).

---

## 4. `AbstractGfx` Multi-API Backend (`VideoCommon/AbstractGfx.h`, `VideoBackends/`)

- `AbstractGfx` defines a clean, backend-agnostic RHI (`AbstractFramebuffer`, `AbstractPipeline`, `AbstractShader`, `AbstractTexture`, `AbstractStagingTexture`) implemented across **Vulkan**, **D3D12**, **D3D11**, **Metal**, **OpenGL**, and **Software** (`Source/Core/VideoBackends/`).
- **Texture Conversion & Decoding (`TextureDecoder_x64.cpp`, `TextureConverterShaderGen.{h,cpp}`):** Decodes GameCube/Wii tiled formats (`I4`, `I8`, `IA4`, `IA8`, `RGB565`, `RGB5A3`, `RGBA8`, `CMPR`/S3TC, `C4`/`C8`/`C14X2` palettes) on CPU SIMD or GPU compute shaders, and handles EFB-to-RAM/EFB-to-Texture copies (`FramebufferShaderGen`).

---

## 5. Nitro Console GPU Architecture Takeaway

Dolphin's **Hybrid UberShader + `AsyncShaderCompiler`** is the gold-standard solution for stutter-free emulation on Vulkan and D3D12, directly unifying the shader pipeline strategy across **PS3 (RPCS3 ShaderInterpreter)**, **PSP (PPSSPP ShaderWriter)**, and **GC/Wii (Dolphin Hybrid UberShaders)** inside `Nitro.Gfx`.
