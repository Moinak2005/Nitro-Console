# 02 — CPU Architecture: Cell PPU, 6× SPUs, MFC & LLVM/AsmJit Recompilers

**Research Subject:** RPCS3 (`rpcs3/Emu/CPU/*`, `rpcs3/Emu/Cell/{PPU*,SPU*,MFC*}`)  
**Target Processors:** IBM/Sony/Toshiba Cell Broadband Engine (1× Dual-Thread PPU + 6× SPUs)

---

## 1. Power Processing Unit — Cell PPU (`rpcs3/Emu/Cell/PPUThread.{h,cpp}`, `PPUOpcodes.h`)

The PPU is a **64-bit Big-Endian PowerPC** processor (PowerPC 970 / Cell PPE variant) with VMX/AltiVec 128-bit SIMD:
- **Register File (`ppu_thread`, `PPUThread.h:168-180`):**
  - `gpr[32]` (`u64`): 32 × 64-bit General-Purpose Registers.
  - `fpr[32]` (`f64`): 32 × 64-bit IEEE-754 Floating-Point Registers + `FPSCR`.
  - `vr[32]` (`v128`): 32 × 128-bit VMX/AltiVec Vector Registers + `VSCR`.
  - `cr` (`cr_bits`, 32 individual condition bits / 8 × 4-bit fields), `LR` (Link), `CTR` (Count), `XER`, `CIA` (Current Instruction Address).
- **ABI & Function Descriptors (`ppu_func_opd_t`):** Uses PowerPC64 ELF v1 ABI with big-endian Official Procedure Descriptors (`{be_t<u32> addr, be_t<u32> rtoc}`), though PS3 user-space pointers are 32-bit effective addresses.
- **PPU Execution Backends:**
  1. **Interpreter (`PPUInterpreter.{h,cpp}`):** Reference decoder/executor for debugging and uncompiled paths.
  2. **LLVM Recompiler (`PPUAnalyser.{h,cpp}`, `PPUTranslator.{h,cpp}`):** Statically analyzes entire ELF/PRX executables into functions (`PPUFunction`), translates PowerPC64 + AltiVec instructions into LLVM IR (inheriting `CPUTranslator` in `Emu/CPU/CPUTranslator.{h,cpp}`), optimizes via LLVM passes, emits native x86-64/ARM64 machine code, and caches compiled object files on disk (`cache_utils.hpp`).

---

## 2. Synergistic Processing Units — 6× Cell SPUs (`rpcs3/Emu/Cell/SPUThread.{h,cpp}`, `RawSPUThread.{h,cpp}`)

The PS3 exposes **6 usable SPUs** (managed via Lv2 SPU thread groups or RawSPU slots at `RAW_SPU_BASE_ADDR = 0xE0000000`, `SYS_SPU_THREAD_BASE_LOW = 0xF0000000`):
- **Architecture:** Pure **128-bit SIMD RISC** with **128 × 128-bit unified registers** (`gpr[128]`), **256 KB private Local Store** (`SPU_LS_SIZE = 0x40000`), no data cache, and no direct access to Main RAM!
- **Explicit Software-Managed DMA (`MFC`, `rpcs3/Emu/Cell/MFC.{h,cpp}`):**
  - SPUs move data between their 256 KB Local Store and 256 MB Main RAM exclusively via **Memory Flow Controller (MFC)** channel commands (`MFC_GET`, `MFC_PUT`, `MFC_GETL`/`MFC_PUTL` scatter-gather DMA lists, `MFC_BARRIER`, `MFC_FENCE`, `MFC_SNDSIG`).
  - **Lock-Line Atomic Reservations (`MFC_GETLLAR`, `MFC_PUTLLC`, `MFC_PUTLLUC`):** Hardware 128-byte cache-line LL/SC primitives enabling lock-free synchronization between PPU (`lwarx`/`stwcx.`) and all 6 SPUs (`SPU_EVENT_LR` Lock-Line Reservation Lost event).
- **Channels & Mailboxes (`SPUThread.h:40-99`):** 32-bit SPU channels (`rdch`/`wrch`) handle Inbound/Outbound Mailboxes (`SPU_RdInMbox`, `SPU_WrOutMbox`, `SPU_WrOutIntrMbox`), Signal Notification Registers (`SNR1`/`SNR2`), Decrementer timer (`SPU_WrDec`/`SPU_RdDec`), and Event Status/Masking.
- **SPU Execution Backends:**
  1. **Interpreter (`SPUInterpreter.{h,cpp}`):** Accurate fallback using exact hardware LUTs (`spu_frest_*`, `spu_frsqest_*` in `SPUThread.h:31-34`).
  2. **AsmJit Recompiler (`SPUASMJITRecompiler.{h,cpp}`):** Low-latency on-the-fly x64 JIT using **AsmJit** (`3rdparty/asmjit`).
  3. **LLVM Recompiler (`SPULLVMRecompiler.cpp` + `SPUAnalyser.{h,cpp}`):** High-throughput LLVM IR compiler translating SPU chunks/trampolines (`spu_function_t`) into AVX2/AVX-512/NEON host SIMD code and caching them on disk.

---

## 3. Multicore Host Threading & Synchronization (`rpcs3/Emu/CPU/CPUThread.{h,cpp}`)

- Every PPU thread (up to `id_count = 100`), SPU thread, and the RSX thread inherits from `cpu_thread` and runs on a **dedicated host OS thread**.
- Atomic state flags (`bs_t<cpu_flag>`: pause, stop, wait, debug, preempt) and futex/wait primitives coordinate thread suspension, save states, and Lv2 scheduler priorities without a global interpreter lock.
- **Critical Host Challenge:** Because x86-64/ARM64 are **little-endian** while Cell PPU/SPU are **big-endian**, RPCS3's `CPUTranslator` emits hardware `BSWAP`/`MOVBE`/`PSHUFB` instructions at memory boundaries while keeping scalar/vector registers in native host order inside compiled functions.

---

## 4. Proposed Nitro Console PS3 CPU Implementation

1. **Extend `Nitro::Jit` with an LLVM Backend (`Nitro::Jit::LlvmCompiler`):** Alongside the lightweight `Xbyak` JIT used for PS1/PS2, add an optional **LLVM** (Apache-2.0 with LLVM exception) AOT/JIT compiler module with disk object caching—directly serving **PS3 (PPU + SPU)**, **Xbox 360 (Xenon)**, and **Switch (ARM64)**.
2. **Universal Big-Endian & Atomic Reservation Helpers:** Add `Nitro::Endian` (`be_t<T>`) and `Nitro::Memory::ReservationTable` (128-byte cache-line LL/SC tracking) to the Universal Framework (reusable for PS3, GameCube/Wii, and Xbox 360).
3. **PS3-Specific `Nitro.PS3` Core:** Implement clean-room `CellPpuCore` (PPC64 + VMX), `CellSpuCore` (128×128b + 256 KB Local Store + MFC DMA/Channels), and `HostThreadScheduler` mapping Cell threads to Windows threads.
