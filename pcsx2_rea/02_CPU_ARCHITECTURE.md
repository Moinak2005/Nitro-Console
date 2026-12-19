# 02 — CPU & Vector Unit Architecture (R5900, IOP R3000A, VU0/VU1 & JITs)

**Research Subject:** PCSX2 (`pcsx2/R5900*`, `pcsx2/R3000A*`, `pcsx2/VU*`, `pcsx2/MTVU*`, `pcsx2/x86/*`, `pcsx2/arm64/*`)  
**Target Processors:** Emotion Engine (MIPS R5900), IOP (MIPS R3000A), Dual Vector Units (VU0 & VU1)

---

## 1. Emotion Engine — MIPS R5900 (`pcsx2/R5900.{h,cpp}`, `MMI.cpp`, `FPU.cpp`, `COP0.cpp`)

The EE runs at **294.912 MHz** (`PS2CLK = 294912000`) and implements a custom **MIPS-III/IV** superset with **128-bit MultiMedia Instructions (MMI)**:
- **Register File (`cpuRegisters`, `pcsx2/R5900.h:112-138`):**
  - **32 × 128-bit GPRs (`GPR_reg`):** Accessed as 32/64-bit for standard MIPS-III integer ops and full 128-bit (`u128`/`s128`, 4×32, 8×16, 16×8) for MMI SIMD ops (`PADDW`, `PMULTH`, `LQ`, `SQ`, `PCPYLD`, etc.).
  - **Dual 64-bit `HI`/`LO` (`HI`, `LO` are 128-bit `GPR_reg`s):** Holds primary (`HI0`/`LO0`) and secondary (`HI1`/`LO1`) multiply/divide pipelines (`MULT1`/`DIV1`).
  - **Shift Amount Register (`sa`):** Dedicated funnel-shift register for `QFSRV`.
  - **COP0 (`CP0regs`):** Full **48-entry joint TLB** (`struct tlbs` with `PageMask`, `EntryHi`, `EntryLo0`, `EntryLo1`, including PS2's `S` bit for mapping the 16 KB Scratchpad), Performance Counters (`PERFregs`: `PCCR`, `PCR0`, `PCR1`), and Level-1/Level-2 exception state (`EXL`, `ERL`, `BEV`, `DEV`, `EIE`).
  - **COP1 FPU (`fpuRegisters`):** 32 × 32-bit **non-IEEE-754** single-precision floats (`fpr[32]`) plus a dedicated **32-bit FPU Accumulator (`ACC`)** for `MADD.S`/`MSUB.S`. PS2 FPU hardware has **no NaN/Infinity** (clamps to `±3.4028235e38`), flushes denormals to zero, and truncates toward zero—critical for accurate emulation (`iFPU.cpp`, `iFPUd.cpp`).
  - **COP2 (VU0 Macro Mode):** Direct EE instruction interface to VU0's 32 × 128-bit `VF` and 32 × 16-bit `VI` registers (`COP2.cpp`).

### 1.1 EE Recompiler (`pcsx2/x86/iR5900*.{h,cpp}`, `iCore.{h,cpp}`, `iMMI.cpp`, `iFPU.cpp`, `BaseblockEx.{h,cpp}`)
- **Block Lookup (`BaseblockEx`):** 2-level PC lookup table + fast block hashing and range invalidation when self-modifying code or DMA overwrites executable RAM.
- **Static Analysis Pass (`iR5900Analysis.{h,cpp}`):** Performs per-block register liveness, constant propagation, and sign-extension tracking (eliminating redundant 32→64-bit sign extensions on 64-bit hosts).
- **128-bit Host SIMD Mapping:** Maps R5900 128-bit GPRs and MMI operations directly onto host x86-64 XMM registers (SSE4.2/AVX2) via PCSX2's custom emitter (`common/emitter/x86emitter.h`) and ARM64 NEON via VIXL (`pcsx2/arm64/`).
- **Non-IEEE FPU Clamping:** Emits fast SSE `minss`/`maxss` clamping helpers when `FPU` overflow/underflow accuracy is required by specific games.

---

## 2. Vector Units — VU0 & VU1 (`pcsx2/VU.h`, `pcsx2/x86/microVU*.{h,cpp,inl}`)

Each Vector Unit is a **64-bit VLIW (2 × 32-bit instructions/cycle: Upper FMAC + Lower FDIV/EFU/IALU/Load-Store/Branch)** 4-wide single-precision floating-point co-processor:
- **VU0:** 4 KB Micro Memory + 4 KB Data Memory; operates in **Macro Mode** (COP2 instructions inline on EE) or **Micro Mode** (autonomous VLIW programs).
- **VU1:** 16 KB Micro Memory + 16 KB Data Memory; adds the Elementary Function Unit (**EFU**: `P` register for `ESQRT`, `ERSQRT`, `ESIN`, `EATAN`) and **`XGKICK`** (streams vertex/GS packets directly from VU1 Data Memory to **GIF Path 1**).
- **Hardware Pipelines (`VU.h:80-186`):** Explicit latency tracking for `fmacPipe` (4-cycle FMAC + `MAC`/`STATUS`/`CLIP` flag pipeline), `fdivPipe` (7/13-cycle `Q` register), `efuPipe` (`P` register), and `ialuPipe` (`VI` integer branch-delay quirks).

### 2.1 `microVU` Dynamic Recompiler (`pcsx2/x86/microVU.{h,cpp,inl}`)
Because VU programs are tiny (4 KB / 16 KB) and executed thousands of times per frame, `microVU` uses a specialized **program-level recompiler**:
- **MicroProgram Hashing & Quick-Lookup (`microProgManager`):** Caches entire VU microprograms (`microProgram::data[mProgSize]`) indexed by `startPC`, tracking exact `microRegInfo` pipeline state (`lpState`) across block boundaries so flag/FMAC latencies are statically resolved at compile time (`microVU_Analyze.inl`, `microVU_Flags.inl`).
- **Flag & Branch Optimization:** Avoids computing `MAC`/`STATUS`/`CLIP` flags unless statically proven live before the next flag-reading instruction (`FCGET`, `FSGET`, `FMAND`).
- **XMM Register Allocation (`microVU_Alloc.inl`):** Keeps hot `VF01`–`VF31` vectors and `ACC` live in host XMM registers throughout inner vertex-transform loops.

### 2.2 Multi-Threaded VU1 — `MTVU` (`pcsx2/MTVU.{h,cpp}`)
- Offloads VU1 micro-execution and `VIF1` unpacking onto a dedicated host CPU thread (`VU_Thread`) fed by a **16 MB SPSC lock-free ring buffer**.
- Synchronization (`WaitVU()`, `semaXGkick`) triggers only when the EE reads back VU1 memory/registers, hits a VIF1 stall, or requires a GS `SIGNAL`/`FINISH`/`LABEL` interrupt (`mtvuInterrupts`).

---

## 3. I/O Processor — IOP R3000A (`pcsx2/R3000A.{h,cpp}`, `pcsx2/x86/iR3000A.{h,cpp}`)

- Runs at **36.864 MHz** (`PSXCLK`, exactly `PS2CLK / 8` in PS2 mode; switches to 33.8688 MHz in PS1 backward-compatibility mode).
- Executes MIPS-I code (with its own x86-64/ARM64 JIT `psxRec` and interpreter `psxInt`) to drive IOP modules (IRX drivers for SPU2, CDVD, PAD/SIO2, USB, DEV9) and communicate with EE over `SIF0`/`SIF1`/`SIF2`.
- Emulated sequentially on the EE thread in time-sliced bursts (`psxNextDeltaCounter` / `iopEventTest()`).

---

## 4. Proposed Nitro Console PS2 CPU/VU Implementation

1. **Reuse Universal JIT Framework:** Share `Nitro::Jit::CodeCache`, `VirtualMemoryArena` (VEH fastmem), and the `Xbyak` x64 emitter built for `Nitro.PS1`.
2. **Modular PS2 Execution Engines (C++20):**
   - `Nitro::PS2::R5900Cpu`: Clean-room MIPS-III/IV + 128-bit MMI + non-IEEE FPU interpreter & x64 JIT (mapping 128-bit GPRs to XMM/YMM).
   - `Nitro::PS2::VuEngine`: Program-caching VLIW JIT for VU0/VU1 with static flag-liveness elimination and an optional `MtVuWorker` thread using Nitro's universal SPSC ring buffer.
   - `Nitro::PS2::IopCpu`: Reuses clean-room MIPS-I decoder/JIT patterns from `Nitro.PS1`'s R3000A core, wired to the PS2 IOP bus and 8:1 clock divider.
