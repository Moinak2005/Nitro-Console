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
    ├── x86-64 / AVX2 / FMA3 Emitter Utilities (Xbyak / AsmJit)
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

Because xemu's `accel/meson.build` builds `mshv` (not a dedicated `accel/whpx/` directory), Nitro Console must evaluate all three x86 execution options before committing:

| Approach | Advantages | Technical Risks & Costs | Feasibility |
| :--- | :--- | :--- | :--- |
| **1. x86 Interpreter** | 100% deterministic, zero OS/BIOS virtualization dependencies, trivial debugging & save-states | Too slow for 733 MHz Pentium III + SSE commercial games | `VERIFIED` (Reference/Bring-up only) |
| **2. Custom x86-32 → x86-64 JIT** (`Nitro.Jit.IR` / `HIR`) | Works on **every** Windows PC (even with Hyper-V/VT-x disabled), deterministic MMIO/UMA dirty-page interception without VM-exit overhead, clean save-states | High engineering effort: x87 80-bit FPU precision, x86 EFLAGS parity, segmented/protected-mode transitions, self-modifying code | `NEW_IMPLEMENTATION` / `UNPROVEN` |
| **3. Windows Virtualization (`WHPX` / `MSHV`)** | Native silicon execution of x86 + x87 + SSE + paging; minimal CPU code complexity | Requires Hyper-V/WHPX enabled by user; VM-exit latency on high-frequency MMIO/PIO traps (`PFIFO`, `SMBus`, `PIT`); big-real-mode `0xFFFFFFF0` reset quirks; harder deterministic debugging | `UNPROVEN` (Must benchmark first) |

**Decision Gate:** Build the **x86 Interpreter** first for Cromwell/hardware bring-up, then run a 2-week **Phase 2 Spike** measuring VM-exit frequency and frame times under `WHPX` vs. a prototype x86-32 JIT before selecting the production default for `Nitro.Xbox`.

---

## 4. Configurable `ExclusiveMonitorFramework` (Replacing Fixed 128-Byte `ReservationTable`)

To respect architectural differences across multicore consoles, `Nitro.Sync` provides a **templated/configurable reservation framework** (`NEW_IMPLEMENTATION`) parameterized per architecture:

| Console Profile | Granule Size | Semantics & Invalidation Rule | Host Implementation Strategy |
| :--- | :--- | :--- | :--- |
| **PS3 (Cell PPU + 6× SPU)** | **128 Bytes** (exact cache line) | `lwarx`/`stwcx.` + `MFC_GETLLAR`/`PUTLLC`; cross-core write invalidates line & raises `SPU_EVENT_LR` (`0x400`) | Version-counter array indexed by `addr >> 7` + atomic CAS + futex event wakeup |
| **Xbox 360 (Xenon 6 SMT)** | **128 Bytes** (or 4/8B exact CAS) | `lwarx`/`stwcx.`, `ldarx`/`stdcx.` across 6 host threads | Direct x86-64 `LOCK CMPXCHG` / `LOCK CMPXCHG16B` with ABA protection where needed |
| **GameCube / Wii (Gekko/Broadway)** | **32 Bytes** (single-core) | `lwarx`/`stwcx.` reservation cleared on context switch / interrupt | Lightweight per-CPU reservation address/value pair (zero cross-thread atomics needed!) |
| **Switch (ARMv8-A 4 Cores)** | **64 Bytes** (ERG, 8–2048B arch spec) | `LDXR`/`STXR`/`LDAXR`/`STLXR`/`CLREX`; pair-exclusive (`LDXP`/`STXP`) | Per-core exclusive-monitor table + `LOCK CMPXCHG16B` matching ARMv8 exclusive semantics |
