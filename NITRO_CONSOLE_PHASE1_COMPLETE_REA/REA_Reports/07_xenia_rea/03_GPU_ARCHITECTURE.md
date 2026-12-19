# 03 — GPU Architecture, Direct Binary Shader Translation & EDRAM (Xenia / Xbox 360)

## 1. Target GPU: ATI Xenos (500 MHz Unified-Shader Architecture + 10 MB EDRAM)

ATI **Xenos** (2005) was the first mainstream GPU to introduce **unified shaders** (48 scalar/vector ALUs executing both vertex and pixel microcode) and a separate **10 MB on-die EDRAM** daughter die containing dedicated hardware logic for MSAA, blending, alpha test, and depth/stencil compare:

- **Command Stream (`src/xenia/gpu/command_processor.{h,cc}`, `packet_disassembler.*`):**
  - Consumes ATI **PM4 packets** (`ExecutePacketType0`..`Type3`: `ME_INIT`, `INDIRECT_BUFFER`, `WAIT_REG_MEM`, `REG_RMW`, `MEM_WRITE`, `COND_WRITE`, `EVENT_WRITE`, `INTERRUPT`, `XE_SWAP`) from a ring buffer in 512 MB shared RAM.
- **Unified Shader Microcode (`src/xenia/gpu/ucode.{h,cc}`):**
  - 96-bit VLIW ALU instructions (parallel vector + scalar ops), explicit Vertex Fetch (`vfetch`) and Texture Fetch (`tfetch`) clauses, hardware tessellation (`primitive_processor.*`), and **MemExport** (shaders writing arbitrary computed buffers straight back to 512 MB RAM).
- **10 MB EDRAM & Resolve (`src/xenia/gpu/render_target_cache.{h,cc}`):**
  - Games never render directly to 512 MB RAM; they render tiled color + depth targets into the 10 MB EDRAM (often using multi-tile predication for 720p+ MSAA) and issue an explicit **EDRAM Resolve** packet copying the finished image into 512 MB RAM (`shared_memory.*`) for texturing or `XE_SWAP` display scanout.

---

## 2. Direct Binary Shader Translation (`dxbc_shader_translator*` & `spirv_shader_translator*`)

Instead of generating GLSL/HLSL text strings and running a slow text compiler at runtime, Xenia translates Xenos microcode **directly into binary host GPU bytecode**:

1. **Shared Microcode Decoder (`shader_translator.{h,cc}`):**
   - Walks Xenos control-flow, ALU, `vfetch`, `tfetch`, and `memexport` instructions and invokes virtual emitter callbacks.
2. **Direct DXBC Binary Emitter (`dxbc_shader_translator.{h,cc}`, `*_alu.cc`, `*_fetch.cc`, `*_memexport.cc`, `*_om.cc`):**
   - Emits **D3D12 DXBC binary bytecode directly in memory**—bypassing `fxc.exe`/HLSL parsing completely for blazingly fast D3D12 PSO creation!
   - Includes `*_om.cc` (Output Merger) implementing **EDRAM color/depth blending directly inside pixel shaders via D3D12 Rasterizer Ordered Views (ROV)**!
3. **Direct SPIR-V Binary Emitter (`spirv_shader_translator.{h,cc}`, `*_alu.cc`, `*_fetch.cc`, `*_memexport.cc`, `*_rb.cc`, `spirv_builder.*`):**
   - Emits **Vulkan SPIR-V binary words directly in memory**—bypassing `glslang` parsing completely—with `*_rb.cc` handling Vulkan render-backend / fragment-shader-interlock EDRAM emulation.
4. **Reference Shader Interpreter (`shader_interpreter.{h,cc}`):**
   - Built-in CPU/reference Xenos microcode interpreter for debugging and correctness validation.

---

## 3. Shared Memory, Render Target Cache & Dual Backends (`gpu/d3d12/`, `gpu/vulkan/`)

- **Shared Memory (`shared_memory.{h,cc}`, `d3d12_shared_memory.*`, `vulkan_shared_memory.*`):**
  - Mirrors the entire 512 MB Xbox 360 RAM as a sparse/paged GPU `ByteAddressBuffer` / `VkBuffer` using **page-level write-watch traps** (`Memory` protection callbacks) so Xenos `vfetch`, `tfetch`, and `memexport` can read/write arbitrary physical addresses directly on the GPU!
- **EDRAM Render Target Cache (`d3d12_render_target_cache.*`, `vulkan_render_target_cache.*`):**
  - Supports two modes:
    1. **ROV / Fragment-Shader-Interlock Mode (Pixel-Accurate):** Maps the entire 10 MB EDRAM as a single `ByteAddressBuffer` / storage buffer so arbitrary EDRAM tile aliasing (e.g., reading a depth buffer as color or overlapping tiles) works with 100% hardware accuracy.
    2. **Host Render-Target Mode (High Speed):** Maps standard EDRAM targets to native D3D12/Vulkan render targets with resolution scaling.
- **Deferred Command Recording (`deferred_command_list.*` / `deferred_command_buffer.*`) & Pipeline Cache (`pipeline_cache.*`):**
  - Minimizes driver overhead and caches compiled PSOs to disk.

---

## 4. Nitro Console GPU Architecture Takeaway

Xenia's **Direct Binary SPIR-V / DXBC Emission** + **512 MB GPU `SharedMemory` Mirror** + **ROV ByteAddressBuffer EDRAM Emulation** is a masterclass for `Nitro.Gfx`:
- Emitting binary SPIR-V directly from `Nitro.Gfx::ShaderIR` (without text GLSL round-trips) dramatically slashes shader stutter across PS3, Xbox 360, Original Xbox, and Switch.
- Mirroring guest UMA RAM into a paged GPU `ByteAddressBuffer` with OS write-watch invalidation directly unifies UMA GPU memory handling across **Xbox 360, Original Xbox, and PS3**.
