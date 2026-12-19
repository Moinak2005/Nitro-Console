# 02 — CPU Architecture, Execution Engine & JIT Recompiler

**Research Subject:** DuckStation (`src/core/cpu_*.{h,cpp}`, `src/core/gte*.{h,cpp}`)  
**Target CPU:** LSI Logic CW33300 (MIPS R3000A, MIPS-I 32-bit RISC, Little-Endian)

---

## 1. Target CPU Architecture & ISA (`src/core/cpu_types.h`)

The PlayStation 1 CPU is a 32-bit MIPS R3000A running at **33.8688 MHz** with fixed 32-bit instruction words (`CPU::INSTRUCTION_SIZE = 4`), no hardware FPU (COP1 absent), no MMU/TLB (fixed virtual-to-physical segment mapping), and two active coprocessors:
- **COP0 (System Control Coprocessor):** Exception handling (`SR`, `CAUSE`, `EPC`, `BadVAddr`, `PRID`, hardware breakpoint registers `BPC`, `BDA`, `DCIC`, `BDAM`, `BPCM`). Supports kernel/user mode bit (`SR.KUc`) and cache isolation (`SR.IsC`).
- **COP2 (GTE — Geometry Transformation Engine):** Fixed-point 3D vector/matrix math co-processor (`src/core/gte.{h,cpp}`, `gte_types.h`) with 32 data registers and 32 control registers stored directly inside `CPU::State::gte_regs` (`src/core/cpu_core.h:110`) so JIT backends can index them via short immediate offsets from the CPU state base pointer.

### 1.1 Register File & Pipeline Quirks (`CPU::State`, `src/core/cpu_core.h`)
- **32 GPRs (`r0`–`r31`):** `r0` (`zero`) is hardwired to `0`. Plus `HI` and `LO` for 32×32→64-bit multiply (`MULT`/`MULTU`) and 32÷32 divide (`DIV`/`DIVU`). Note: `Registers::r` allocates `Reg::count + 1` entries (`cpu_types.h:236`) so a dummy slot absorbs unused load-delay writes branchlessly.
- **Branch Delay Slots:** Tracked via `pc`, `npc`, `current_instruction_in_branch_delay_slot`, `next_instruction_is_branch_delay_slot`, and `branch_was_taken`.
- **Load Delay Slots:** MIPS-I loads (`LW`, `LH`, `LB`, `LWL`, `LWR`, `MFC0`, `MFC2`, etc.) do not make their result visible to the immediately following instruction. DuckStation models this explicitly via `load_delay_reg`, `load_delay_value`, `next_load_delay_reg`, and `next_load_delay_value`.
- **Asynchronous Execution Stalls:** `gte_completion_tick` and `muldiv_completion_tick` track hardware pipeline latency for GTE commands and multiply/divide units relative to `pending_ticks`, stalling the CPU only if a subsequent instruction reads the result before completion.
- **On-Chip Scratchpad & I-Cache:**
  - **1 KB Scratchpad:** `CPU::SCRATCHPAD_SIZE = 0x400` at `0x1F800000`–`0x1F8003FF` (`cpu_core.h:30-33`).
  - **4 KB Instruction Cache:** Direct-mapped, 256 lines × 16 bytes (`ICACHE_LINES = 256`, `ICACHE_LINE_SIZE = 16`, `ICACHE_WORDS_PER_LINE = 4`), controlled by `CacheControl` register at `0xFFFE0130` (`cpu_core.h:43-54`).

---

## 2. Instruction Decoding & Interpreter Architecture (`src/core/cpu_core.cpp`)

- **Bitfield Decoding (`CPU::Instruction`):** A 32-bit union (`cpu_types.h:164-215`) exposing I-type (`op`, `rs`, `rt`, `imm`), J-type (`target`), R-type (`rs`, `rt`, `rd`, `shamt`, `funct`), and Coprocessor (`cop_n`, `CommonOp()`, `Cop0Op()`, `Cop2Index()`) bitfields.
- **Interpreter Loop (`CPU::Execute`):**
  1. Checks `pending_ticks < downcount` and polls pending interrupts (`CheckForInterrupts`).
  2. Fetches instruction (`FetchInstruction<icache_enabled>()`) — checking I-Cache tags for KUSEG/KSEG0 or reading uncached bus for KSEG1.
  3. Advances `pc`/`npc`, commits prior `load_delay_reg`, and dispatches via switch on `Instruction::op` and `InstructionFunct`.
  4. Exceptions (`AdEL`, `AdES`, `IBE`, `DBE`, `Syscall`, `BP`, `RI`, `CpU`, `Ov`, `INT`) flow through `CPU::RaiseException()` (`cpu_core.cpp:361`), updating `CAUSE` (including `BD` branch-delay bit), `EPC`, shifting `SR` mode stack, and jumping to `0x80000080` (normal) or `0xBFC00180` (BEV=1).
- **TTY / BIOS Syscall Hooking:** `HandleA0Syscall`, `HandleWriteSyscall`, `HandlePutcSyscall`, and `HandlePutsSyscall` (`cpu_core.cpp:771-811`) optionally intercept BIOS stdout calls for developer logging without altering guest semantics.

---

## 3. Code Cache & Dynamic Recompiler (JIT) Architecture

DuckStation's JIT is split cleanly into two layers:
1. **Block Management & Dispatch (`CPU::CodeCache`, `src/core/cpu_code_cache.{h,cpp}`, `cpu_code_cache_private.h`):**
   - **Two-Level Code Lookup Table (`CodeLUTArray`):** 65,536 top-level pointers (`LUT_TABLE_COUNT = 0x10000`) each indexing 16,384 word-aligned PC entries (`LUT_TABLE_SIZE = 0x10000 / 4`). Maps any 32-bit guest PC to native host code in O(1) without hashing.
   - **Near & Far Code Buffers:** Separates hot block bodies (near code) from slow-path stubs/thunks (`RECOMPILER_FAR_CODE_CACHE_SIZE = 4 MB` or `16 MB`, `cpu_code_cache.cpp:64-67`) to keep host I-cache density high.
   - **Block Representation (`CodeCache::Block`):** Stores `pc`, instruction count `size`, `host_code` pointer, `BlockState` (`Valid`, `Invalidated`, `NeedsRecompile`, `FallbackToInterpreter`), `BlockFlags` (`SpansPages`, `IsUsingICache`, `NeedsDynamicFetchTicks`, `IsVWaitIdleLoop`), `PageProtectionMode` (`WriteProtected`, `ManualCheck`, `Unprotected`), and up to 2 direct `exit_links` for **block linking** (patching direct jumps between compiled blocks without returning to the dispatcher).
   - **Self-Modifying Code (SMC) Handling:** Each compiled RAM block registers in a per-4KB-page linked list (`next_block_in_page`) and marks the page in `Bus::g_bus.ram_code_bits`. Writing to a code page triggers either OS page-fault write protection (`PageFaultHandler`) or manual page-bit checks, invoking `InvalidateBlocksWithPageIndex()`.

2. **Target-Independent Frontend + Target-Specific Backends (`CPU::Recompiler`, `src/core/cpu_recompiler.{h,cpp}`):**
   - **Notice on License:** `src/core/cpu_recompiler*.{h,cpp}` are licensed under **PolyForm-Strict-1.0.0** (see `12_LICENSE_AND_REUSE_AUDIT.md`). Only architectural concepts—never code—may inform Nitro Console.
   - **Pre-Pass Liveness & Constant Analysis:** Before emitting host machine code, `CodeCache` computes per-instruction `InstructionInfo` (`RI_LIVE`, `RI_USED`, `RI_LASTUSE`, branch/load-delay flags) so the recompiler knows when a guest register can be renamed, discarded, or kept in a host register.
   - **Register Allocator (`HostRegAlloc`):** Tracks 16 host registers on x64/ARM32 (`NUM_HOST_REGS = 16`) or 32 on ARM64/RISC-V (`NUM_HOST_REGS = 32`), distinguishing `HR_MODE_READ`, `HR_MODE_WRITE` (dirty), `HR_CALLEE_SAVED`, and special allocations (`HR_TYPE_CPU_REG`, `HR_TYPE_TEMP`, `HR_TYPE_LOAD_DELAY_VALUE`, `HR_TYPE_MEMBASE`).
   - **Constant Propagation:** `m_constant_regs_valid` and `m_constant_regs_dirty` fold known immediate values (e.g., `LUI` + `ORI`/`ADDIU` address construction) directly into native immediates.
   - **Branch Delay Slot Swapping (`SWAP_BRANCH_DELAY_SLOTS = true`):** When safe (`TrySwapDelaySlot`), emits the delay-slot instruction *before* the branch comparison to eliminate redundant branch state tracking.
   - **Load Delay Emulation (`EMULATE_LOAD_DELAYS = true`):** Tracks pending load delays across compiled instructions, flushing only when needed (`FLUSH_LOAD_DELAY`).
   - **Multi-Architecture Backends:**
     - `X64Recompiler` (`cpu_recompiler_x64.{h,cpp}`) using **Xbyak**
     - `ARM64Recompiler` (`cpu_recompiler_arm64.{h,cpp}`) using **VIXL**
     - `ARM32Recompiler` (`cpu_recompiler_arm32.{h,cpp}`) using **VIXL**
     - `RISCV64Recompiler` (`cpu_recompiler_riscv64.{h,cpp}`) using **Biscuit**

### 3.1 Fastmem & Dynamic Load/Store Backpatching
- **Optimistic Inline Emission:** For memory loads/stores, the JIT emits a single native memory access relative to the 4 GB `fastmem_base` arena (`[RBP/RBX + guest_addr]`).
- **Exception-Driven Backpatching (`HandleFastmemException` / `BackpatchLoadStore`):** If a guest load/store accesses unmapped memory, MMIO registers (`0x1F801xxx`), or Scratchpad (`0x1F800xxx`), the OS raises a hardware page fault caught by `PageFaultHandler`. `CPU::CodeCache` looks up the faulting host PC in `fastmem_backpatch_info` (`LoadstoreBackpatchInfo`), generates a slow-path thunk in the far code buffer (`CompileLoadStoreThunk`, optionally with inline scratchpad fast-path), and patches the faulting instruction site to jump to the thunk. Subsequent executions never fault again.

---

## 4. PGXP — Parallel/Precision Geometry Transform Pipeline (`src/core/cpu_pgxp.{h,cpp}`)

PS1 games suffer from severe polygon jitter and affine texture warping because the GTE outputs integer 16-bit screen coordinates (`SXY0/1/2`). DuckStation implements **PGXP** by attaching shadow floating-point `(x, y, z, value, flags)` structs (`CPU::PGXPValue`, `cpu_core.h:56-74`) to GPRs, COP0, GTE registers, and RAM words.
- GTE hooks (`GTE_RTPS`, `GTE_NCLIP`, `GTE_MVMVA`, `GTE_GPF_GPL`) compute sub-pixel floating-point coordinates and perspective depth `Z`.
- CPU load/store/ALU hooks (`CPU_LW`, `CPU_SW`, `CPU_ADD`, etc.) propagate `PGXPValue` alongside 32-bit integer values, validating `value == psxval` to detect stale data.
- When the GPU draws a polygon, `CPU::PGXP::GetPreciseVertex()` retrieves the sub-pixel `(x, y, w)` coordinates for perspective-correct, jitter-free hardware rendering.

---

## 5. Proposed Nitro Console CPU Implementation

1. **Universal JIT Infrastructure (C++20):** Build a clean-room IR/emitter framework (or backend-agnostic register allocator + block cache + 2-level PC LUT + `VirtualAlloc`/VEH fastmem backpatching on Windows x64 using MIT/BSD-licensed **Xbyak** or **AsmJit**).
2. **PS1 R3000A Profile:** Implement a clean-room MIPS-I decoder, COP0/GTE interpreter (as the reference/fallback oracle), and x64 JIT lowering pass supporting load-delay tracking, branch-delay slot swapping, I-Cache simulation, and optional PGXP shadow tracking.
3. **Single-Core Deterministic Execution:** Because the PS1 has a single CPU core, Nitro Console's PS1 CPU runs on one dedicated emulation thread without multicore guest synchronization overhead (leaving multicore guest sync to PS3/Xbox 360/Switch profiles).
