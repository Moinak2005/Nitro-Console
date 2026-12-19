# 02 — CPU Architecture & Custom HIR Compiler (Xenia / Xbox 360)

## 1. Target CPU: IBM Xenon (3-Core / 6-Thread PowerPC64 + VMX128)

- **ISA & Register File (`src/xenia/cpu/ppc/ppc_context.h` — `PPCContext_s`):**
  - 64-bit **Big-Endian PowerPC** (3.2 GHz, 3 physical cores × 2 SMT hardware threads = 6 concurrent threads).
  - **GPRs:** `uint64_t r[32]` (`0x20`), `lr` (`0x10`), `ctr` (`0x18`), `cr0`–`cr7`, `xer`.
  - **FPRs:** `double f[32]` (`0x120`) + `fpscr`.
  - **VMX128 (`vec128_t v[128]` at `0x220`):** Microsoft/IBM's custom extension expanding standard AltiVec's 32 vector registers to **128× 128-bit vector registers** with specialized 3D dot-product (`vdot3fp`, `vdot4fp`), compressed vertex unpack (`vupkd3d128`), and permute instructions.
  - **128-Byte Atomic Reservations:** Standard PowerPC `lwarx`/`stwcx.`, `ldarx`/`stdcx.` synchronizing across all 6 hardware threads.

---

## 2. Xenia's Custom HIR Compiler Pipeline (`src/xenia/cpu/`)

Xenia's CPU compiler is one of the cleanest custom JIT compilers in emulation engineering, cleanly decoupled into **Frontend → HIR → Modular Optimization Passes → Machine Backend**:

### Stage 1: Static Function Scanning & PPC-to-HIR Lifting (`src/xenia/cpu/ppc/`)
- `ppc_scanner.cc`: Scans `.xex` code sections (`xex_module.cc`) to discover function boundaries, jump tables, and branch targets.
- `ppc_frontend.cc` + `ppc_hir_builder.cc` + `ppc_emit_{alu,altivec,control,fpu,memory}.cc`: Translates PowerPC64 + VMX128 instructions into Xenia's **High-Level IR (`src/xenia/cpu/hir/`: `Block`, `Instr`, `Value`, `HIRBuilder`, `opcodes.inl`)**.

### Stage 2: Modular Optimization Passes (`src/xenia/cpu/compiler/passes/`)
Every pass is a small, testable unit operating over HIR:
1. `ControlFlowAnalysisPass` & `ControlFlowSimplificationPass`
2. `ContextPromotionPass` (promotes repeated `PPCContext` struct loads/stores into SSA virtual registers)
3. `ConstantPropagationPass` & `ValueReductionPass`
4. `SimplificationPass` & `MemorySequenceCombinationPass` (merges adjacent byte/word loads & byte-swaps)
5. `DataFlowAnalysisPass` & `DeadCodeEliminationPass` (strips unused CR/XER flags and dead VMX lanes)
6. `RegisterAllocationPass` & `ValidationPass` & `FinalizationPass`

### Stage 3: Native x86-64 Codegen (`src/xenia/cpu/backend/x64/`)
- Lowers optimized HIR directly to x86-64 machine code using **Xbyak** (mapping VMX128 operations to SSE4.1/AVX/FMA3 and big-endian memory loads to `movbe` / `bswap`).
- Compiled functions are stored in an executable `CodeCache` (`backend/code_cache.h`) indexed by `EntryTable` (`cpu/entry_table.h`) for fast indirect calls and `blr` returns.
- **Multicore Execution:** Each Xbox 360 guest thread (`XThread`) runs on a **native host OS thread** with its own `PPCContext`, achieving true 6-thread parallelism on modern host CPUs.

---

## 3. Nitro Console CPU Architecture Takeaway

Xenia's **Custom HIR + Modular Pass Pipeline** completes Nitro Console's JIT spectrum:
- **Simple/Legacy Consoles (PS1, PS2, PSP, GC/Wii):** Lightweight linear `Nitro.Jit.IR` for instant compile times.
- **Heavy 64-Bit Multicore Consoles (PS3, Xbox 360, Switch):** Either **SSA-style `Nitro.Jit.HIR`** (Xenia's fast-compiling, zero-bloat custom pass architecture) or **`Nitro.Jit.Llvm`** (for disk-cached AOT). Furthermore, Xbox 360 (`Xenon`), PS3 (`Cell PPU`), and GameCube/Wii (`Gekko/Broadway`) can **share Nitro's core PowerPC instruction decoder and HIR lifter**, isolating only VMX128, Cell/PPU, and Paired-Singles extensions per console!
