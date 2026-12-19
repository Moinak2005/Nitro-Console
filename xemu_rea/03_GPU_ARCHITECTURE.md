# 03 — GPU Architecture & NV2A Rendering Pipeline (xemu / Original Xbox)

## 1. Target GPU: NVIDIA NV2A (GeForce 3 / NV20 Derivative @ 233 MHz)

The Original Xbox's **NV2A** bridges the fixed-function era (PS2/PSP/GC) and the programmable-shader era (PS3/Xbox 360): it combines **programmable Vertex Shaders** with NVIDIA's **8-stage Register Combiners + 4-stage Texture Shaders** on a **Unified Memory Architecture (UMA)** sharing 64 MB of DDR RAM with the CPU.

### Modular Hardware Register Blocks (`hw/xbox/nv2a/`)
xemu faithfully models each NV2A MMIO subsystem inside the 16 MB BAR0 region (`0xFD000000`–`0xFDFFFFFF`):

| Block | Verified Source File | Hardware Responsibility |
| :--- | :--- | :--- |
| **PMC** | `pmc.c` | Master Control & top-level NV2A interrupt aggregation (`nv2a_update_irq`) |
| **PFIFO** | `pfifo.c` | DMA push-buffer command processor (channels, `RAMHT`/`RAMFC`/`RAMIN` context tables, `DMAObject` resolution) |
| **PGRAPH** | `pgraph/pgraph.c`, `methods.h.inc` | Core 2D/3D graphics engine (Kelvin 3D class `0x0097`, surface blits, vertex/pixel state) |
| **PFB** | `pfb.c` | Framebuffer memory controller & hardware tiled-memory pitch/address regions |
| **PCRTC** | `pcrtc.c` | Display scanout address, VBlank timing, and video-encoder field counter |
| **PTIMER** | `ptimer.c` | High-resolution GPU clock & alarm interrupts |
| **PRAMDAC / PVIDEO / PBUS** | `pramdac.c`, `pvideo.c`, `pbus.c` | Display PLLs, YUV hardware video overlay, bus bridge |

---

## 2. PFIFO Command Processing & Dedicated PGRAPH Thread

1. The Xbox game (via Direct3D 8 linked into the `.xbe`) writes Kelvin 3D method packets into a DMA push-buffer in shared 64 MB RAM and advances the `PFIFO` `PUT` pointer.
2. `pfifo.c` runs a dedicated puller thread consuming methods from `GET` to `PUT`, resolving `DMAObject` descriptors (`nv_dma_load` / `nv_dma_map`), and forwarding 3D methods into `PGRAPH` (`pgraph/pgraph.c`).
3. **UMA Surface Coherence (`pgraph/surface.h`, `pgraph/vk/surface.c`, `surface-compute.c`):**
   - Because CPU and NV2A share the exact same 64 MB RAM, games freely write textures, render targets, and depth buffers from the CPU or read back GPU render targets directly from RAM.
   - xemu tracks cached host GPU surfaces keyed by physical RAM address, format, swizzle (`swizzle.c`), and tiling (`PFB`), using **CPU memory dirty-tracking** and GPU compute shaders (`surface-compute.c`) for fast format conversion and deswizzling.

---

## 3. NV2A Shader Translation Pipeline (`hw/xbox/nv2a/pgraph/glsl/`)

NV2A requires translating **two distinct programmable/configurable stages** into modern GLSL/SPIR-V:

1. **Vertex Stage (`vsh.c`, `vsh-prog.c`, `vsh-ff.c`, `vsh_regs.h`):**
   - **Programmable Mode (`vsh-prog.c`):** Decompiles NV2A's 128-bit VLIW vertex shader microcode (up to 136 instructions, parallel MAC + ILU ops, 192 constant registers, 16 vertex inputs) into GLSL.
   - **Fixed-Function Mode (`vsh-ff.c`):** Generates GLSL matching NV2A's fixed-function T&L, lighting, fog, and texgen when vertex programs are disabled.
2. **Geometry & Primitive Emulation (`geom.c`):**
   - Emulates legacy NV2A primitives unsupported natively by modern Vulkan/GL core profiles (e.g., `QUADS`, `QUAD_STRIP`, `POLYGON`, `LINE_LOOP`, flat-shading conventions, and point sprites).
3. **Fragment Stage — Register Combiners & Texture Shaders (`psh.c`, `psh_regs.h`):**
   - Translates NV2A's **4 Texture Shader stages** (dot-product bump mapping, dependent texture reads, shadow-map depth compares, 3D/cubemap lookups) and **8-stage Register Combiners** (`AB + CD` mux/dot-product combiner math + final combiner + specular/fog + alpha test) into optimized GLSL.
4. **Host Backends (`pgraph/vk/` & `pgraph/gl/`):**
   - **Vulkan Backend (`pgraph/vk/`):** `renderer.c`, `shaders.c`, `glsl.c`, `draw.c`, `blit.c`, `command.c`, `surface.c`, `surface-compute.c`, `texture.c`, `vertex.c`, `reports.c` (occlusion/zpass queries), `display.c`.
   - **OpenGL Backend (`pgraph/gl/`):** Legacy fallback backend sharing the exact same `pgraph/glsl/` code generators.

---

## 4. Nitro Console GPU Architecture Takeaway

NV2A sits directly on the evolutionary bridge between **GameCube/Wii GX TEV** and **PS3 NV47 RSX** (both NVIDIA architectures!). Inside `Nitro.Gfx`:
- NV2A's `PFIFO` push-buffer, `DMAObject` model, swizzled surfaces, and 128-bit VLIW vertex shaders share strong architectural kinship with PS3's RSX.
- NV2A's 8-stage Register Combiners share the same **state-hashed `ShaderWriter` → SPIR-V + `AsyncShaderCompiler`** pipeline already built for PSP and GC/Wii—requiring zero new core abstractions in `Nitro.Gfx`.
