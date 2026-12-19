# 02 — CPU Architecture & IR-Based JIT Emulation (PPSSPP / PlayStation Portable)

## 1. Target CPU: Sony Allegrex (MIPS32R2 + VFPU) & Media Engine

### A. Main CPU (`Core/MIPS/MIPS.h` — `MIPSState`)
- **ISA:** 32-bit little-endian **MIPS32 Release 2** with Allegrex-specific extensions (`bitrev`, `max`, `min`, `wsbh`, `wsbw`, `seb`, `seh`, `ext`, `ins`, `rotr`, `madd`/`msub`).
- **Register File (`MIPSState` in `Core/MIPS/MIPS.h`):**
  - **GPRs:** `u32 r[32]` (`$zero` through `$ra`), plus `pc`, `lo`, `hi`.
  - **FPU (COP1):** `float f[32]` / `u32 fi[32]`, `fcr31`, cached `fpcond` (`fcr31 & (1 << 23)`), and `FCR0_VALUE = 0x00003351`.
  - **VFPU (COP2):** `float v[128]` / `u32 vi[128]` — **128 single-precision float registers** organized as **8 banks of 4×4 matrices** (`M000`–`M700`), addressable as scalars, 2/3/4-element column or row vectors, or full 4×4 matrices!
  - **VFPU Control & Prefix State (`vfpuCtrl[16]`):** Hardware prefix registers (`VFPU_CTRL_SPREFIX`, `VFPU_CTRL_TPREFIX`, `VFPU_CTRL_DPREFIX`) apply per-lane swizzle, absolute value (`VFPUPrefixAbs`), negation (`VFPUPrefixNegate`), inline constants (`vfpuPrefixConstants[8]`: `0, 1, 2, 1/2, 3, 1/3, 1/4, 1/6`), saturation (`VFPUPrefixSat`), and write-masking (`VFPUPrefixWriteMask`) to the *immediately following* VFPU instruction.
  - **COP0:** `cop0[32]` and `cop0Control[32]` (minimal usage under HLE kernel, since games run in user mode).
  - **Predictable Linear Struct Layout:** `MIPSState` packs `r[32]`, `f[32]`, `v[128]`, `t[16]` (IR temps at index 192), `vfpuCtrl[16]` (208), `vt[16]` (224), and `pc`/`lo`/`hi`/`fcr31` (241+) contiguously so JIT backends address every register via a single base pointer (`RBP`/`R14`) + compact signed 8/16-bit displacement.

### B. Media Engine (`Core/MIPS/MeCore.{h,cpp}`)
- A second MIPS32R2 Allegrex core without VFPU, running in its own isolated address space (`Memory::CreateMESpace()`).
- In PPSSPP, commercial PSP games bypass LLE ME execution via HLE codecs (`MediaEngine`, `SasAudio`), while `MeCore` runs slice-interleaved behind the main CPU via `CoreTiming` for PS1-on-PSP (`POPS`) audio and ME homebrew.

---

## 2. Two-Stage IR-Based Dynamic Recompiler (`Core/MIPS/IR/` → `Core/MIPS/x86/`)

PPSSPP's crown jewel is its **portable two-stage IR JIT**—a major architectural step beyond DuckStation's direct MIPS→x64 emitter and PCSX2's monolithic x64 emitter:

### Stage 1: MIPS Frontend → Linear `IROp` Stream (`Core/MIPS/IR/`)
- **Files:** `IRFrontend.{h,cpp}`, `IRInst.{h,cpp}`, `IRCompALU.cpp`, `IRCompBranch.cpp`, `IRCompFPU.cpp`, `IRCompLoadStore.cpp`, `IRCompVFPU.cpp`.
- **What Stage 1 Solves Once for All Host CPUs:**
  1. **Eliminates MIPS Branch Delay Slots:** Delay-slot instructions are reordered/emitted cleanly before the branch IR op.
  2. **Resolves VFPU Prefix State Statically:** Whenever `vpfxs`/`vpfxt`/`vpfxd` precedes a VFPU op in the same basic block, `IRFrontend` folds the swizzle, negate, constant, and write-mask directly into simplified vector `IROp`s—avoiding runtime prefix checks on the hot path.
  3. **Target-Independent Optimization Passes (`IRPassSimplify.{h,cpp}`, `IRAnalysis.{h,cpp}`):** Constant propagation, dead-store elimination, redundant move/prefix removal, and load/store base+offset folding.
- **Portable Fallback (`IRInterpreter.{h,cpp}`):** On platforms without JIT permission (e.g., non-jailbroken iOS), the exact same optimized `IROp` blocks execute in a fast threaded `IRInterpreter` (using specialized `OI*` ops).

### Stage 2: Native Backend Lowering (`Core/MIPS/x86/X64IRJit.{h,cpp}`)
- **Files:** `X64IRJit.{h,cpp}`, `X64IRAsm.cpp`, `X64IRCompALU.cpp`, `X64IRCompBranch.cpp`, `X64IRCompFPU.cpp`, `X64IRCompLoadStore.cpp`, `X64IRCompSystem.cpp`, `X64IRCompVec.cpp`, `X64IRRegCache.{h,cpp}`, `X64VfpuDot.h`.
- **Register Allocation (`X64IRRegCache`):** Maps hot MIPS GPRs to host x64 GPRs and packs 4-element VFPU vectors (`v[i..i+3]`) directly into **128-bit XMM registers** (SSE4.1/AVX/FMA3 for dot products via `X64VfpuDot.h`).
- **Multi-Architecture Parity:** Identical backend directories exist for `ARM64/`, `ARM/`, `RiscV/`, and `LoongArch64/`, all consuming the same `IRFrontend`.

---

## 3. O(1) Block Dispatch via `blockShadow` & Function Replacement (`Core/MemMap.h`, `Core/HLE/ReplaceTables.h`)

- **Block Shadow (`Memory::blockShadow`):** PPSSPP allocates a parallel `u32` array matching guest instruction addresses (`blockShadow + (pc & BLOCK_SHADOW_ENTRY_MASK)`).
  - Entry `0` = uncompiled block.
  - Non-zero entry = direct JIT block handle/index (or `BLOCK_SHADOW_HOOK_NO_JIT = 1` for replacement hooks).
  - **Why It Matters:** Looking up a compiled block at an indirect jump (`jr $ra`) requires a **single masked array load**—faster than a hash table and simpler than a 2-level page LUT.
- **Native Function Replacement (`ReplaceTables.{h,cpp}`):** `blockShadow` also enables transparent HLE replacement of common hot guest C-library routines (`memcpy`, `memset`, `sinf`, `cosf`, `strlen`) directly with native host C++/SIMD implementations.

---

## 4. Nitro Console CPU Architecture Takeaway

PPSSPP validates the **IR-first JIT design** for Nitro Console:
- Consoles sharing MIPS/ARM/PPC families can share a lightweight **Nitro Linear IR (`Nitro.Jit.IR`)** with reusable constant-folding, dead-code elimination, and x64 register allocation—avoiding duplicating backend emitters across PS1, PS2, PSP, and future cores.
- The `blockShadow` flat lookup table is an ideal optional fast-path for consoles with ≤ 256 MB executable address spaces (PS1, PS2, PSP).
