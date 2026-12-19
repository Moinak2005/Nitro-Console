# 09 — Console-Specific Components (Category 2 & PS3-Specific Category 3)

Everything in this document is strictly unique to the **PlayStation 3 hardware and CellOS software stack** and must remain isolated inside Nitro Console's `Nitro.PS3` hardware profile—loaded **only** when the user launches a PS3 title.

---

## 1. Category 2 — PS3-Specific Hardware & OS Components

### A. Cell Broadband Engine — PPU (PowerPC64 + VMX/AltiVec)
- **ISA & Register Model (`PPUThread.h`, `PPUOpcodes.h`):**
  - 64-bit Big-Endian PowerPC ISA v2.02 with 32× 64-bit GPRs, 32× 64-bit FPRs, 32× 128-bit VMX/AltiVec vector registers (`v128`), Condition Register (`CR` 8×4-bit fields), Link Register (`LR`), Count Register (`CTR`), `XER`, `FPSCR`, and `VSCR`.
  - Official Procedure Descriptors (`ppu_func_opd_t { addr, rtoc }`) used for indirect calls and PRX dynamic linking.
  - Cell-specific memory barrier (`eieio`, `lwsync`, `sync`) and cache-line reservation instructions (`lwarx`/`stwcx.`, `ldarx`/`stdcx.`).

### B. Cell Broadband Engine — 6× SPUs & MFC (`SPUThread.h`, `SPUOpcodes.h`, `MFC.h`)
- **Non-Standard Asymmetric Architecture:**
  - 6 usable Synergistic Processing Units (out of 8 on-die), each with a completely separate **SPU ISA** (128× 128-bit unified registers—no scalar GPR/FPR split), executing strictly out of a private **256 KB Local Store** (`SPU_LS_SIZE = 0x40000`).
  - **SPU Floating-Point Quirks:** Single-precision floats use an extended exponent range (no NaN/Inf, denormals flushed to zero, truncation rounding) and hardware reciprocal/rsqrt estimate tables (`spu_frest_*`, `spu_frsqest_*` LUTs).
  - **Memory Flow Controller (MFC):** Asynchronous DMA engine (`MFC_PUT_CMD`, `MFC_GET_CMD`, list transfers `MFC_GETL`/`MFC_PUTL`, tag masks, barriers `MFC_BARRIER_CMD`, atomic lock-line `MFC_GETLLAR_CMD`/`MFC_PUTLLC_CMD`, signal notifications `MFC_SNDSIG_CMD`) and channel/mailbox queues (`SPU_RdInMbox`, `SPU_WrOutMbox`, `SPU_WrOutIntrMbox`).
  - **Raw SPU vs. SPU Thread Groups:** Dual programming models (`RAW_SPU_BASE_ADDR = 0xE0000000` vs. `SYS_SPU_THREAD_BASE_LOW = 0xF0000000`).

### C. RSX "Reality Synthesizer" (NVIDIA NV47 / G70 Derivative)
- **Command Processor (`RSXFIFO.h`, `RSXThread.h`):**
  - NV47 push-buffer FIFO methods (`NV4097_*`, `NV3089_*`, `NV0039_*`), DMA context objects, IOIF address translation (mapping main XDR RAM into RSX's 256 MB GDDR3 address space).
- **Programmable Shader Microcode (`RSX/Program/`):**
  - **Vertex Program (VP):** 128-bit VLIW instructions (parallel vector + scalar ops), 468 constant slots, 16 vertex attribute inputs.
  - **Fragment Program (FP):** 128-bit instructions with FP16/FP32 half-precision register aliasing (`R0` overlaps `H0`/`H1`), texture shadow/cubemap/3D fetch quirks, and NV47-specific fog/alpha/sRGB rules.
- **ZCULL & Tile/Z-Compression:**
  - Hardware hierarchical depth culling (`zcull_ctrl`) and occlusion query feedback read back by the PPU/SPUs (`FIFO::interrupt_hint::zcull_sync`).
- **Tiled / Swizzled Memory Layouts:**
  - NV47 morton-swizzled textures and hardware-tiled render targets requiring console-specific address deswizzling and write-color-buffer readback handling.

### D. CellOS Lv2 Kernel ABI & System Modules (`Cell/lv2/`, `Cell/Modules/`)
- **1024-Slot Syscall ABI (`lv2.cpp`):** Exact PS3 syscall numbers, error codes (`CELL_*`), and big-endian kernel struct layouts.
- **PRX/SPRX Dynamic Linker & NID Resolution (`sys_prx.*`):** PS3 exports functions by 32-bit SHA-1-truncated **Name Identifiers (NIDs)** rather than plain symbol strings.
- **PS3 System Libraries:** `cellGcmSys` (RSX userspace driver), `cellAudio` (256-sample 48 kHz shared-memory mixer), `cellSpurs` (SPU task scheduler), `cellFs`, `cellPad`, `cellSysutil`, `sceNp*`, plus hybrid LLE loading of user-supplied `/dev_flash/sys/external/*.sprx`.

### E. PS3 Media, Firmware & Specialized Peripherals
- `PUP` firmware unpacker, `PARAM.SFO` (`PSF`), `SELF`/`SPRX` container parsing (using legitimate user-supplied keys/dumps), trophy (`TRP`) handling, and PS3-specific USB/BT peripherals (`GunCon3`, `Buzz`, `Skylander`/`Dimensions`/`Infinity` portals).

---

## 2. PS3-Specific Category 3 — Console-Bound Optimizations

1. **SPU Giga-Block / Function Analysis (`SPUAnalyser.cpp`):** Because SPU code is loaded into a tiny 256 KB Local Store and frequently overwritten by `cellSpurs` overlays, SPU recompilation requires fast Local-Store content hashing and overlapping-code invalidation unique to Cell's LS model.
2. **SPU SIMD-to-x86 AVX/SSE Lowering:** Direct mapping of SPU 128-bit shuffle (`shufb` → `pshufb`), fused multiply-add (`fma` → FMA3), and bit-select (`selb`) instructions to host x86-64 AVX2/FMA3/AVX-512 intrinsics.
3. **RSX FIFO Command Flattening (`FIFO::flattening_helper`):** Collapses redundant NV47 state-register writes and consecutive tiny draw calls before submitting to Vulkan/D3D12.
4. **RSX Fragment-Program Half-Precision & Exact-Float Modes:** Console-specific shader decompiler flags handling NV47 NaN/Inf/FP16 saturation behavior that modern PC GPUs otherwise diverge from.
5. **PPU Static-CFG AOT Compilation (`PPUAnalyser.cpp`):** Exploits the fact that PS3 `EBOOT.BIN` and `.sprx` code sections are immutable once relocated, enabling whole-module LLVM optimization prior to first frame.
