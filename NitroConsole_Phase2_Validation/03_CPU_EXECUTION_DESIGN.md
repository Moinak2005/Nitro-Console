# 03 — CPU Execution & Synchronization Design

**Purpose:** Define Nitro Console's modular CPU execution toolkit (interpreters, linear IR JIT, SSA HIR JIT, LLVM AOT, and virtualization evaluation) while keeping **every guest processor's decoding, architectural state, and execution semantics strictly independent**.

---

## 1. Corrected 3-Layer Nitro JIT & Execution Framework

Instead of forcing 8+ radically different CPUs through one monolithic pipeline (`NOT_RECOMMENDED`), `Nitro.CpuJit` provides **composable building blocks** that each console profile opts into selectively:

```text
Nitro CPU Execution Framework
├── Layer 1: Independent CPU-Specific Frontends (Owned by Each Console Profile)
│   ├── MIPS: R3000A (PS1) | R5900 + VU0/VU1 (PS2) | Allegrex + VFPU (PSP)
│   ├── PowerPC: Gekko/Broadway + Paired Singles (GC/Wii) | Cell PPU (PS3) | Xenon + VMX128 (Xbox 360)
│   ├── Asymmetric SIMD: Cell SPU (PS3 — completely independent ISA & 256 KB LS)
│   ├── ARM: ARMv8-A AArch64/AArch32 + NEON (Switch)
│   └── x86: Pentium III 32-bit IA-32 + SSE (Original Xbox)
│
├── Layer 2: Optional Reusable IRs & Compilers (Shared in NitroCore)
│   ├── Linear IR (Nitro.Jit.IR): Fast compile, delay-slot/prefix folding, BlockShadow lookup
│   ├── SSA HIR (Nitro.Jit.HIR): 13-pass optimizing compiler (ContextPromotion, ConstProp, DCE, RegAlloc)
│   ├── LLVM AOT Service (Nitro.Jit.Llvm): Disk-cached whole-module AOT for immutable 64-bit binaries
│   └── Direct / Specialized Paths: Dedicated microVU JIT (PS2), DSP JITs (GC/Wii, Xbox), Reference Interpreters
│
└── Layer 3: Shared Host Execution Infrastructure (Shared in NitroCore)
    ├── HostCpuCapabilities + x86-64 SSE2 baseline emitter; optional AVX2 and independently gated FMA3/BMI extensions (Xbyak / AsmJit)
    ├── Executable CodeCache Manager (W^X allocation, invalidation, patch sites)
    └── Configurable ExclusiveMonitorFramework (Architecture-specific LL/SC & atomic semantics)
```

---

## 2. Per-Processor Execution Strategy & Feasibility

| Console / Processor | Primary Execution Strategy | Reference Fallback | Feasibility | Key Architectural Boundary |
| :--- | :--- | :--- | :--- | :--- |
| **PS1 — R3000A + GTE** | Linear `Nitro.Jit.IR` → x64 + `BlockShadow` | Cycle-accurate Interpreter | `ADAPTABLE` | GTE COP2 fixed-point math & stalls stay inside `Nitro.PS1` |
| **PS2 — EE (R5900) + IOP** | Linear `Nitro.Jit.IR` (128-bit XMM/YMM) → x64 | Interpreter | `ADAPTABLE` | Non-IEEE-754 FPU clamping & 128-bit MMI stay inside `Nitro.PS2` |
| **PS2 — VU0 / VU1** | Dedicated **microVU** x64 JIT (bypasses generic IR) | VU Interpreter | `NEW_IMPLEMENTATION` | Dual Upper/Lower VLIW + `XGKICK` requires a specialized VU recompiler |
| **PS3 — Cell PPU** | Independent PPU frontend → **LLVM AOT Disk Cache** (primary) or `Nitro.Jit.HIR` | PPU Interpreter | `ADAPTABLE` | PPU static ELF/PRX AOT is decoupled from SPU dynamic LS execution |
| **PS3 — 6× Cell SPUs** | **Separate SPU pipeline**: SPU frontend → Fast x64 JIT (transient LS overlays) + cached LLVM blocks | SPU Interpreter | `ADAPTABLE` | 256 KB Local Store hashing, `frest`/`frsqest` LUTs, and MFC channels are strictly SPU-only |
| **PSP — Allegrex + VFPU** | Linear `Nitro.Jit.IR` (static VFPU prefix folding) → x64 + `BlockShadow` | `IRInterpreter` / Interpreter | `ADAPTABLE` | `vpfxs`/`vpfxt`/`vpfxd` prefix state machine is strictly `Nitro.PSP` |
| **GC/Wii — Gekko/Broadway** | Independent PPC750 frontend + `PowerPcAnalyst` → x64 + VEH `FastmemBackpatcher` | Interpreter | `ADAPTABLE` | Paired Singles (`ps0`/`ps1` in XMM doubles) & `GQR0`–`7` stay inside `Nitro.GCWii` |
| **Xbox — Pentium III (x86)** | **Under Evaluation (See Section 3):** Custom x86 JIT vs. `WHPX`/`MSHV` | x86 Interpreter | `UNPROVEN` | Do NOT lock into WHPX prior to Phase 2 benchmark spike |
| **Xbox 360 — Xenon (6 SMT)** | Independent PPC64/VMX128 frontend → **13-Pass `Nitro.Jit.HIR`** → x64/AVX2 | Interpreter | `ADAPTABLE` | 128-reg VMX128 & 6-thread native host execution |
| **Switch — Cortex-A57 (0–3)** | Independent AArch64/NEON frontend → `Nitro.Jit.HIR` (or clean upstream `0BSD` Dynarmic) + AOT Precompile | Interpreter | `ADAPTABLE` | Strictly 4 cores (`0..3`) for Tegra X1; Switch 2 (6 cores) excluded |

*Note on PowerPC Reuse:* While GC/Wii, PS3 PPU, and Xbox 360 Xenon all descend from IBM PowerPC, **they do NOT share one monolithic CPU core**. Only pure utility helpers (e.g., CR/XER flag-liveness analysis, big-endian `movbe` helpers) may be shared; each profile implements its own decoder, register file, SIMD extension (Paired Singles vs. VMX vs. VMX128), and exception/MMU model.

---

## 3. Original Xbox CPU Evaluation: Interpreter vs. x86 JIT vs. Virtualization (`UNPROVEN`)

The pinned xemu commit contains a conditional WHPX backend under `target/i386/whpx/` as well as MSHV support. Nitro Console must evaluate the interpreter, custom x86 JIT, WHPX, and MSHV independently before committing:

| Approach | Advantages | Technical Risks & Costs | Feasibility |
| :--- | :--- | :--- | :--- |
| **1. x86 Interpreter** | 100% deterministic, zero OS/BIOS virtualization dependencies, trivial debugging & save-states | Too slow for 733 MHz Pentium III + SSE commercial games | `VERIFIED` (Reference/Bring-up only) |
| **2. Custom x86-32 → x86-64 JIT** (`Nitro.Jit.IR` / `HIR`) | Works on **every** Windows PC (even with Hyper-V/VT-x disabled), deterministic MMIO/UMA dirty-page interception without VM-exit overhead, clean save-states | High engineering effort: x87 80-bit FPU precision, x86 EFLAGS parity, segmented/protected-mode transitions, self-modifying code | `NEW_IMPLEMENTATION` / `UNPROVEN` |
| **3. Windows Virtualization (`WHPX` / `MSHV`)** | Native silicon execution of x86 + x87 + SSE + paging; minimal CPU code complexity | Requires Hyper-V/WHPX enabled by user; VM-exit latency on high-frequency MMIO/PIO traps (`PFIFO`, `SMBus`, `PIT`); big-real-mode `0xFFFFFFF0` reset quirks; harder deterministic debugging | `UNPROVEN` (Must benchmark first) |

**Decision Gate:** Build the **x86 Interpreter** first for Cromwell/hardware bring-up. Then benchmark WHPX, MSHV, and a prototype x86-32 JIT using the same guest workload, device model, VM-exit/MMIO/PIO counters, correctness tests, determinism checks, host prerequisites, and frame-time measurements before selecting the production default for `Nitro.Xbox`.

---

## 4. Configurable `ExclusiveMonitorFramework` (Replacing Fixed 128-Byte `ReservationTable`)

To respect architectural differences across multicore consoles, `Nitro.Sync` provides a **templated/configurable reservation framework** (`NEW_IMPLEMENTATION`) parameterized per architecture:

| Console Profile | Granule Size | Semantics & Invalidation Rule | Host Implementation Strategy |
| :--- | :--- | :--- | :--- |
| **PS3 (Cell PPU + 6× SPU)** | **128 Bytes** (exact cache line) | `lwarx`/`stwcx.` + `MFC_GETLLAR`/`PUTLLC`; cross-core write invalidates line & raises `SPU_EVENT_LR` (`0x400`) | Version-counter array indexed by `addr >> 7` + atomic CAS + futex event wakeup |
| **Xbox 360 (Xenon 6 SMT)** | **128 Bytes** (or 4/8B exact CAS) | `lwarx`/`stwcx.`, `ldarx`/`stdcx.` across 6 host threads | Direct x86-64 `LOCK CMPXCHG` / `LOCK CMPXCHG16B` with ABA protection where needed |
| **GameCube / Wii (Gekko/Broadway)** | **32 Bytes** (single-core) | `lwarx`/`stwcx.` reservation cleared on context switch / interrupt | Lightweight per-CPU reservation address/value pair (zero cross-thread atomics needed!) |
| **Switch (ARMv8-A 4 Cores)** | **64 Bytes** (ERG, 8–2048B arch spec) | `LDXR`/`STXR`/`LDAXR`/`STLXR`/`CLREX`; pair-exclusive (`LDXP`/`STXP`) | Per-core exclusive-monitor table + `LOCK CMPXCHG16B` matching ARMv8 exclusive semantics |

---

## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes conflicting host-ISA, Xbox-backend, and code-cache statements earlier in this document.

### HostCpuCapabilities and execution levels
Use three execution levels:
1. **Reference:** scalar C++ and guest interpreter.
2. **Baseline native:** x86-64 SSE2, without AVX/FMA/BMI assumptions.
3. **Optimized native:** AVX2 where CPU and OS support are both confirmed.

FMA3, BMI1, BMI2, POPCNT, MOVBE, SSSE3, and SSE4.x are independent feature flags. Query the maximum CPUID leaf before reading feature leaves. Execute XGETBV only after OSXSAVE is confirmed. AVX/AVX2 requires the relevant CPU feature bits and XCR0 XMM/YMM state; FMA3 must be checked independently.

FMA contraction can change guest-visible floating-point rounding. Define precision, rounding, NaN, denormal, and saturation behavior per guest CPU. Compare interpreter and JIT state on a named deterministic corpus; require exact parity where the guest semantics require it. Do not promise blanket bit-identical floating-point output across all host paths.

### W^X code-cache rules
Emit into writable, non-executable pages; transition to executable/read-only before running; flush the instruction cache after emission or patching. Invalidate blocks with generation/epoch tracking, unlink jump-table references safely, and reclaim pages only after no execution thread can still be inside them. Dual-mapped RW/RX memory is an optional optimization requiring separate security/mitigation review, not the default strict W^X policy.

### Original Xbox backend correction
The pinned xemu source contains a conditional WHPX implementation under `target/i386/whpx/`, in addition to MSHV. WHPX is therefore a real candidate, not an absent upstream backend. Keep the interpreter as bring-up/reference, then compare WHPX, MSHV, and a custom x86-32-to-x86-64 JIT using common guest workloads, correctness, MMIO/PIO exit counts, determinism, host prerequisites, and frame-time measurements. The spike decides Nitro feasibility; source presence alone does not.
