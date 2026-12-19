# 03 — GPU Architecture: RSX (NV47), Command FIFO & Shader Decompilation

**Research Subject:** RPCS3 (`rpcs3/Emu/RSX/*`)  
**Target GPU:** Sony/NVIDIA RSX "Reality Synthesizer" (NV47 / G70 Derivative, 500 MHz, 256 MB GDDR3)

---

## 1. Original PS3 RSX Hardware Architecture

Unlike the fixed-function PS1 GPU and PS2 GS, the PS3's **RSX** is a **programmable-shader GPU** (closely related to NVIDIA GeForce 7800 / NV47) fed by a memory-mapped DMA command buffer (**FIFO**) configured via `cellGcmSys` / `sys_rsx`:
- **Command FIFO (`RSXFIFO.{h,cpp}`, `rsx_methods.{h,cpp}`):** Ring buffer controlled by `PUT` (CPU write pointer) and `GET` (GPU read pointer) pointers in the RSX DMA control block (`RsxDmaControl`), supporting `JUMP`, `CALL`, `RET`, `NOP`, and NV47 method registers (`0x0000`–`0x1FFF`) for state changes, vertex arrays, draws, surface blits, and semaphore fences.
- **Programmable Shader Units:**
  - **Vertex Program (VP):** 512-instruction VLIW microcode (vector + scalar dual-issue, 16 input attributes, 16 temp regs, 468 float4 constants, hardware vertex texture fetch).
  - **Fragment Program (FP):** Unlimited-length microcode executed directly from VRAM/Main RAM (16/32-bit float precision `H0..H47` / `R0..R47`, texture sampling, `TEXKILL`, depth output, MRT up to 4 color targets).
- **Unified Memory Access (IOMMU / `rsx_iomap_table`):** RSX accesses both its **256 MB local GDDR3 VRAM** and **1 MB-page-mapped regions of Main XDR RAM** (`sys_rsx_context_iomap`).
- **ZCULL Occlusion Queries (`RSXZCULL.{h,cpp}`):** Hardware hierarchical Z-culling unit reporting visible pixel counts back to CPU/SPU for visibility culling and conditional rendering.

---

## 2. RPCS3's RSX Emulation Pipeline (`rsx::thread` → `RSXOffload` → `Vulkan` / `OpenGL`)

1. **RSX Command Puller (`rsx::thread`, `RSXThread.{h,cpp}`):**
   - Runs on its own dedicated host thread, polling `PUT != GET` in `RSXFIFO`.
   - Implements a **`flattening_helper` (`RSXFIFO.h:63`)** that strips redundant register writes and batches sequential small draws into unified host draw calls.
   - Tracks RSX internal state (`NV47` registers, `RSXVertexTypes`, `RSXFrameBuffer`, `RSXTexture`, `RSXDisplayEngine`) and handles `GCM` flip/VSync callbacks back to Lv2.
2. **Asynchronous DMA Offload (`RSXOffload.{h,cpp}`):**
   - Moves heavy CPU↔GPU texture uploads, memory-to-memory blits, and buffer unswizzling onto a helper worker thread so the RSX command puller stays unsaturated.
3. **Shader Decompilation & Translation (`rpcs3/Emu/RSX/Program/`):**
   - **Vertex Program Decompiler (`VertexProgramDecompiler.{h,cpp}`):** Decodes raw NV47 VP microcode words into an intermediate representation and emits **GLSL** (compiled to **SPIR-V** via `glslang` for Vulkan).
   - **Fragment Program Decompiler (`FragmentProgramDecompiler.{h,cpp}`):** Decodes NV47 FP microcode (handling big-endian 16-bit halfword-swapped instruction streams, FP16/FP32 aliasing, swizzles, saturation, and shadow/cubemap/2D/3D texture sampling) into **GLSL / SPIR-V**.
   - **Uber-Shader / `ShaderInterpreter` (`ShaderInterpreter.{h,cpp}`):** To eliminate first-time **shader compilation stutter**, RPCS3 can execute an asynchronous **GPU Shader Interpreter** (an uber-shader that interprets RSX VP/FP bytecode directly on the host GPU) while the real decompiled SPIR-V pipeline compiles in the background (`ProgramStateCache.{h,cpp}`)!
   - **Disk Pipeline & Shader Cache (`rsx_cache.h`):** Persists compiled SPIR-V and Vulkan pipeline caches to disk per title ID.
4. **Surface & Texture Cache (`RSX/Common/`, `RSX/VK/`, `RSX/GL/`):**
   - Tracks 256 MB VRAM + mapped Main RAM surfaces using host memory page-protection faults (`vm::page_protect`) so CPU writes to textures or GPU writes to readback buffers trigger exact synchronization (`Write Color Buffers` / `Read Color Buffers` / `Strict Rendering Mode`).
   - Primary backend is **Vulkan** (`RSX/VK/`, with MoltenVK on macOS) plus **OpenGL** (`RSX/GL/`) and **Null** (`RSX/Null/`).

---

## 3. Proposed Nitro Console PS3 GPU Implementation

1. **Promote Shader Decompiler & Async Uber-Shader Pattern to `Nitro::Gfx`:**
   - Modern programmable consoles (**PS3 RSX**, **Xbox 360 Xenos**, **Switch Maxwell**) all require **guest GPU microcode → IR → HLSL/SPIR-V decompilation** + **async background PSO compilation** + **persistent disk pipeline cache**. Building a shared `Nitro::Gfx::ShaderIr` & `AsyncPipelineCompiler` in the Universal Framework directly serves all three!
2. **PS3-Specific `Nitro.PS3::RsxEngine`:**
   - Implement clean-room NV47 FIFO puller (`PUT`/`GET`/`JUMP`/`CALL`), NV47 register state machine, VP/FP microcode decoders emitting `Nitro::Gfx::ShaderIr`, ZCULL tracker, and page-fault-coherent surface cache targeting `Nitro::Gfx::D3D12Device` / `VulkanDevice`.
