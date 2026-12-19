# 09 — Console-Specific Components (Category 2 & Xbox 360-Specific Category 3)

Everything in this document is strictly unique to the **Microsoft Xbox 360** and must remain isolated inside Nitro Console's `Nitro.Xbox360` hardware profile—loaded **only** when the user launches an Xbox 360 title.

---

## 1. Category 2 — Xbox 360-Specific Hardware & OS Components

### A. IBM Xenon VMX128 Extensions (`src/xenia/cpu/ppc/`)
- **128-Register Vector File (`v[128]`):** Microsoft/IBM's custom extension to AltiVec with 128× 128-bit registers, 3D dot products (`vdot3fp`, `vdot4fp`), D3D compressed vertex unpacking (`vupkd3d128`), and specialized permute/shift instructions not found on PS3's standard 32-register VMX/AltiVec.
- **6-Thread SMT Topology:** 3 physical cores × 2 hardware threads with Xbox 360 thread affinity masks (`SetThreadProcessor` 0–5).

### B. ATI Xenos GPU Architecture (`src/xenia/gpu/`)
- **PM4 Command Packets (`command_processor.h`):** Exact ATI R500/Xenos `Type0`–`Type3` packet opcodes (`ME_INIT`, `INDIRECT_BUFFER`, `WAIT_REG_MEM`, `XE_SWAP`) and register table (`register_table.inc`).
- **96-Bit Xenos Unified Shader Microcode (`ucode.h`):** Parallel vector+scalar ALU slots, explicit `vfetch` / `tfetch` clauses, hardware tessellation (`primitive_processor.*`), and **MemExport** arbitrary buffer writes.
- **10 MB Tiled EDRAM (`render_target_cache.h`):** Exact 80×16-sample EDRAM tile addressing, 2×/4× hardware MSAA sample patterns, 7e3 floating-point render targets (`k_2_10_10_10_FLOAT`), predicated tiling, and EDRAM-to-RAM **Resolve** operations.
- **Xenos Tiled Texture Addressing (`texture_address.h`, `texture_info_formats.cc`):** Xbox 360 big-endian tiled/macro-tiled texture layouts (`CTX1`, `DXN`, `DXT3A`, `DXT5A`, `k_2_10_10_10`).

### C. Xbox 360 HLE Kernel & Container Formats (`src/xenia/kernel/`, `cpu/xex_module.*`)
- **Ordinal ABI (`xboxkrnl.exe`, `xam.xex`, `xbdm.xex`):** Exact integer ordinal mappings, big-endian NT kernel structs (`X_KTHREAD`, `X_DISPATCHER_HEADER`, `X_ANSI_STRING`), and `XexModule` XEX2 header + LZX decompression (`lzx.cc`).
- **Xbox 360 Media Formats:** `XEX2`, `XGD2`/`XGD3` `.iso`, and `STFS` (`LIVE`/`PIRS`/`CON`) digital content packages.

### D. Hardware XMA / XMA2 Audio Decoder (`src/xenia/apu/xma_*`)
- **256-Context XMA Register File (`xma_register_table.inc`):** Exact Xbox 360 XMA bit-stream packet framing, loop markers, and hardware ring-buffer doorbell semantics.

---

## 2. Xbox 360-Specific Category 3 — Console-Bound Optimizations

1. **Direct Xenos-to-DXBC / Xenos-to-SPIR-V Lowering (`dxbc_shader_translator*`, `spirv_shader_translator*`):** Bypasses intermediate text shaders completely by mapping Xenos ALU/fetch/memexport instructions directly to binary D3D12 DXBC and Vulkan SPIR-V opcodes.
2. **Dual-Mode EDRAM Emulation (ROV vs. Native Render Targets):** Uses D3D12 ROV / Vulkan Fragment-Shader-Interlock for pixel-accurate EDRAM tile aliasing, with a high-speed native render-target path supporting 2×/3× resolution scaling.
3. **VMX128-to-AVX2/FMA3 Lowering (`backend/x64/`):** Maps Xbox 360's ubiquitous `vdot3fp`/`vdot4fp` and 128-register vector arithmetic directly to host AVX2/FMA3 instructions while keeping hot vector slices in XMM/YMM registers.
4. **Deferred Multi-Threaded Command Lists (`deferred_command_list.*`):** Batches GPU state transitions and draw commands into tight ring buffers before submitting to D3D12/Vulkan queues.
