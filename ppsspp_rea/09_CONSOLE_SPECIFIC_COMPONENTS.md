# 09 — Console-Specific Components (Category 2 & PSP-Specific Category 3)

Everything in this document is strictly unique to the **Sony PlayStation Portable** and must remain isolated inside Nitro Console's `Nitro.PSP` hardware profile—initialized **only** when the user launches a PSP title.

---

## 1. Category 2 — PSP-Specific Hardware & OS Components

### A. Allegrex CPU Extensions & VFPU Coprocessor (`Core/MIPS/MIPS.h`, `MIPSVFPUUtils.h`)
- **Allegrex MIPS32R2 Extensions:** `bitrev`, `max`, `min`, `wsbh`, `wsbw`, `seb`, `seh`, `rotr`, `madd`/`msub`.
- **VFPU (COP2):** 128 single-precision float registers (`v[128]`) addressed via PSP's unique **matrix/column/row encoding** (`M000`–`M700`), paired with the 3-register hardware prefix state machine (`vpfxs` source, `vpfxt` target, `vpfxd` destination write-mask/saturation) and 8 hardwired prefix constants (`0, 1, 2, 1/2, 3, 1/3, 1/4, 1/6`).
- **Media Engine (`MeCore`):** Optional second Allegrex core with isolated 2 MB eDRAM address space for POPS / ME homebrew.

### B. Graphics Engine (GE) Hardware Pipeline (`GPU/GPUState.h`, `GPU/ge_constants.h`)
- **256-Register Command Set (`GEState::cmdmem[256]`):** Exact PSP GE opcodes (`PRIM`, `BEZIER`, `SPLINE`, `BBOX`, `JUMP`/`CALL`/`RET`, `SIGNAL`/`FINISH`, `VTYPE`, `TMODE`, `CLUT`).
- **PSP-Specific Geometry & Rasterization Quirks:**
  - 8-bone hardware skinning & 8-weight morphing.
  - Hardware **Bezier & Spline** patch tessellation (`SplineCommon`).
  - Through-mode (`GE_VTYPE_THROUGH`) screen-space coordinates.
  - 2 MB eDRAM VRAM mirroring (`0x04000000`–`0x047FFFFF`), swizzled texture tile layout, `GE_BLENDMODE_ABSDIFF`, color-test, and arbitrary VRAM format reinterpretation (`ReinterpretFramebuffer`).

### C. PSP HLE Operating System & NID Tables (`Core/HLE/`)
- **PSP-Specific Module & NID ABI:** Exact 32-bit SHA-1 NIDs for `ThreadManForUser`, `sceGe_user`, `sceDisplay`, `sceCtrl`, `IoFileMgrForUser`, `sceUmdUser`, `sceAudio`, `sceSasCore`, `sceAtrac3plus`, `sceMpeg`, `scePower`, `sceUtility`, `sceNetAdhoc*`.
- **Cooperative/Preemptive `sceKernelThread` Semantics:** Exact PSP thread priority levels, wait-queue wakeup order, and callback dispatch (`sceKernelCheckCallback`).
- **PSP System Dialogs (`Core/Dialog/`):** Save-data utility, message dialog, OSK, and ad-hoc connection UI hooks.

### D. PSP Audio & Media Codecs (`Core/HW/SasAudio.h`, `sceAtrac`, `sceMpeg`)
- **SAS 32-Voice Synthesizer:** VAG/ADPCM + PCM + noise + ATRAC3 voices, PSP-specific ADSR curve modes (`SasADSRCurveMode`), and `SasReverb` presets.
- **PSP Media Containers & Codecs:** `UMD` (`disc0:`), `Memory Stick` (`ms0:`), `CSO`/`ZSO` compressed ISOs, `PBP` (`EBOOT.PBP`), `PMF` (PSM/H.264/ATRAC3+ movie streams), and `ATRAC3` / `ATRAC3+` audio decoding.

### E. PSP Wireless Ad-Hoc Emulation (`proAdhoc.*`)
- PSP's proprietary Wi-Fi Ad-Hoc matching/PDP/PTP protocol (`sceNetAdhocMatching`, `sceNetAdhocctl`).

---

## 2. PSP-Specific Category 3 — Console-Bound Optimizations

1. **Static VFPU Prefix Folding (`IRCompVFPU.cpp`):** Tracks `vpfxs`/`vpfxt`/`vpfxd` statically within basic blocks to fold swizzles, constants, negations, and write-masks directly into host SSE/AVX vector ops instead of interpreting prefix bitmasks at runtime.
2. **VFPU Vector Dot-Product Fast-Paths (`X64VfpuDot.h`):** Lowers PSP's ubiquitous 3D matrix-vector multiply (`vtfm3`/`vtfm4`, `vdot`) directly to x86 SSE4.1 `dpps` / AVX FMA3 sequences.
3. **PSP C-Library Function Replacement (`ReplaceTables.cpp`):** Detects standard PSP SDK routines (`memcpy`, `memset`, `sinf`, `cosf`, `strcpy`) via `blockShadow` hooks and executes native host SIMD equivalents.
4. **Hardware-Accelerated Bezier/Spline Tessellation & Depth Rasterizer (`SplineCommon`, `DepthRaster`):** Accelerates PSP's curved-surface primitives and CPU depth-buffer readbacks (used for lens flares in games like *Syphon Filter* and *Daxter*) without stalling the GPU pipeline.
