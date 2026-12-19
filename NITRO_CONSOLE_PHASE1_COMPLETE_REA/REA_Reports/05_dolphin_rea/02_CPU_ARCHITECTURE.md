# 02 — CPU Architecture & PowerPC JIT Emulation (Dolphin / GameCube & Wii)

## 1. Target CPU: IBM PowerPC 750CXe (Gekko) / 750CL (Broadway)

- **ISA & Endianness:** 32-bit **Big-Endian PowerPC** (Gekko @ 486 MHz, Broadway @ 729 MHz) extended with Nintendo/IBM's custom **Paired Singles (PS)** SIMD instructions and **Quantized Load/Store (`psq_l`/`psq_st`)** using 8 Graphics Quantization Registers (`GQR0`–`GQR7`).
- **Register File (`Source/Core/Core/PowerPC/PowerPC.h` — `PowerPCState`):**
  - `u32 pc`, `u32 gpr[32]` (`r1` = stack pointer), `u32 cr` (`ConditionRegister`), `u32 spr[1024]` (`LR`, `CTR`, `XER`, `HID0`–`HID4`, `WPAR`, `GQR0`–`GQR7`, `IBAT0`–`7`, `DBAT0`–`7`), `u32 sr[16]` (Segment Registers), `u32 msr`, `u32 fpscr`.
  - **Paired Singles Floating-Point (`ps0`, `ps1`):** Each of the 32 64-bit FPRs holds a pair of 32-bit floats (`u64 ps0`, `u64 ps1` stored as doubles internally for IEEE-754 precision compatibility), executing 2-wide float math (`ps_add`, `ps_madd`, `ps_merge00`, `ps_sum0`) per cycle.
- **Write Gather Pipe (`Source/Core/Core/HW/GPFifo.h`):**
  - A 32-byte (`GATHER_PIPE_SIZE = 32`) hardware burst buffer mapped via `WPAR` (almost universally at `GATHER_PIPE_PHYSICAL_ADDRESS = 0x0C008000`).
  - Games write vertices and GX display-list commands directly into the Gather Pipe (`FastWrite8/16/32/64`), which bursts 32-byte packets straight into the GPU FIFO when full.

---

## 2. Execution Backends (`Source/Core/Core/PowerPC/`)

Dolphin supports four interchangeable `CPUCoreBase` backends selectable at runtime:
1. **`Interpreter/`:** Cycle-accurate reference interpreter for debugging and verification.
2. **`CachedInterpreter/`:** Pre-decoded instruction-handler arrays for platforms without JIT permissions.
3. **`Jit64/` (`Jit.{h,cpp}`, `Jit64_Tables.cpp`, `Jit_Integer.cpp`, `Jit_FloatingPoint.cpp`, `Jit_Paired.cpp`, `Jit_LoadStore*.cpp`, `Jit_Branch.cpp`, `Jit_SystemRegisters.cpp`):** Primary x86-64 dynamic recompiler.
4. **`JitArm64/`:** Native AArch64 dynamic recompiler sharing `JitCommon/` and `PPCAnalyst`.

### Key `Jit64` Optimization Techniques
- **Static Block Analysis (`PPCAnalyst.{h,cpp}`):** Analyzes each PowerPC basic block before codegen to compute live-register ranges, dead Condition Register (`CR`) flag writes, carry (`XER.CA`) liveness, and FPU rounding/precision requirements—eliminating huge amounts of unnecessary flag computation.
- **Dedicated GPR & FPR/Paired-Single Register Caches (`Jit64/RegCache/`):** Keeps hot PowerPC GPRs in x64 registers and maps `ps0`/`ps1` paired singles directly into 128-bit **XMM** registers (using SSE2/AVX/FMA3 for `ps_madd` and `ps_msub`).
- **Fastmem Load/Store Backpatching (`Core/MemTools.{h,cpp}`):**
  - `Jit64` optimistically emits a single direct big-endian load/store (`movbe` or `mov` + `bswap`) indexed off `m_logical_base` (or `m_physical_base`).
  - If the guest address hits MMIO (`0xCC00xxxx`), the Write Gather Pipe (`0xCC008000`), or an unmapped BAT page, a host page fault (Windows VEH / POSIX `SIGSEGV`) triggers **`BackPatch()`**, which rewrites the offending JIT instruction site in place to call the slow MMIO/MMU trampoline—eliminating future traps at that PC permanently!
- **Inlined Gather Pipe Writes:** Writes to `0x0C008000` bypass general MMIO and append directly to `GPFifoManager`'s linear staging buffer, flushing only when `FastCheckGatherPipe()` sees ≥ 32 bytes.

---

## 3. Custom Audio DSP CPU (`Source/Core/Core/DSP/`)

GameCube and Wii also contain a programmable 16-bit **Macronix DSP** (81 MHz) with Harvard architecture (IRAM/IROM + DRAM/DROM) and an ADPCM hardware accelerator (`DSPAccelerator.{h,cpp}`).
- Dolphin provides both **`DSPHLE`** (high-level reimplementation of Nintendo's standard AX, Zelda, Card, and GBA microcodes) and **`DSPLLE`** (a full cycle-level DSP emulator with its own **`Core/DSP/Jit/`** dynamic recompiler) for games using custom audio microcodes (e.g., Factor 5's *Rogue Squadron* series).

---

## 4. Nitro Console CPU Takeaways

- **VEH Fastmem Backpatching** is a major optimization over static branch-checked fastmem: the first MMIO hit at a PC patches the JIT site to a slow handler, keeping 99% of RAM loads/stores branchless at 1 instruction.
- **Static Flag/CR Liveness (`PPCAnalyst`)** is reusable across both Dolphin (PowerPC 750) and RPCS3/Xenia (PowerPC64) inside Nitro's PowerPC JIT frontend.
