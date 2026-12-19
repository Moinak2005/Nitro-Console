# 02 — CPU Architecture & ARMv8-A Dynarmic JIT (Lichii / Nintendo Switch)

## 1. Target CPU: ARM Cortex-A57 (ARMv8-A AArch64 / AArch32)

- **Core Configuration (`src/core/hardware_properties.h`):**
  - `BASE_CLOCK_RATE = 1'020'000'000` (1.02 GHz default).
  - `CNTFREQ = 19'200'000` (19.2 MHz ARMv8 generic timer `CNTPCT_EL0`).
  - `NUM_CPU_CORES = 6` (Switch 1 titles use cores `0..3` — 3 game cores + 1 OS core; Lichii extends `NUM_CPU_CORES` to 6 so experimental Switch 2 / NX2 job systems can spawn workers on cores `0..5` while Switch 1 titles leave `4..5` idle).
  - `NUM_WATCHPOINTS = 4` (Cortex-A57 hardware debug watchpoints).
- **Register File:**
  - **AArch64:** 31× 64-bit GPRs (`X0`–`X30`), `SP`, `PC`, `NZCV` flags, `TPIDR_EL0` / `TPIDRRO_EL0` (thread-local storage pointers heavily used by Horizon OS), `FPCR`/`FPSR`, and **32× 128-bit NEON/ASIMD vector registers (`V0`–`V31`)**.
  - **AArch32:** Supported for legacy 32-bit Switch titles (`arm_dynarmic_32.{h,cpp}`).

---

## 2. Pluggable ARM Execution Backends (`src/core/arm/`)

Lichii abstracts CPU execution behind `Core::ARM_Interface` (`arm_interface.h`) with three execution backends:

1. **Dynarmic JIT (`src/dynarmic/` + `src/core/arm/dynarmic/arm_dynarmic_64.{h,cpp}`, `arm_dynarmic_32.{h,cpp}`):**
   - Primary backend on x86-64 Windows/Linux/macOS.
   - Translates AArch64/AArch32 basic blocks into Dynarmic's **SSA IR** (`IR::Block`), runs optimization passes (constant propagation, dead-code elimination, NEON vector lowering, identity removal), and emits **x86-64 + AVX2/FMA3/BMI2** machine code via Xbyak.
   - **AOT Module Pre-Compilation (Commit `2dada099`):** Compiles mapped AArch64 executable modules ahead of time on x64 before guest startup to eliminate in-game JIT compilation stutter!
   - **Exclusive Monitor (`dynarmic_exclusive_monitor.{h,cpp}`, `exclusive_monitor.{h,cpp}`):** Emulates ARMv8 Load-Exclusive / Store-Exclusive (`LDXR`/`STXR`, `LDAXR`/`STLXR`, `CAS`) atomics across all 6 concurrent host CPU threads using lock-free compare-and-swap / reservation lines.
2. **NCE — Native Code Execution (`src/core/arm/nce/`):**
   - On ARM64 hosts (Android/Apple Silicon), executes 64-bit Switch guest code **natively** on host ARMv8 silicon, trapping only `SVC` supervisor calls and `MRS CNTPCT_EL0` via signal handlers (`SIGSEGV`/`SIGILL`).
3. **Hypervisor (`src/core/arm/hypervisor/`):**
   - Hardware-assisted virtualization path on supported ARM64 platforms.

---

## 3. Nitro Console CPU Architecture Takeaway

Lichii confirms that Nitro Console's **`Nitro.Jit.HIR`** (already designed for Xbox 360 and PS3) + **`ReservationTable`** (128-byte LL/SC atomics) generalizes directly to **ARMv8-A AArch64**:
- Only a new clean-room **AArch64 + NEON Frontend** is needed to lift ARMv8 instructions into `Nitro.Jit.HIR`, reusing the exact same SSA optimization passes, x64 Xbyak/AsmJit backend, and AOT module pre-compilation cache already built for PowerPC64!
- Furthermore, Dynarmic's own upstream repository is permissively licensed (`0BSD` / `BSD-3-Clause` — audited in Doc 12), making clean-room or permissively licensed ARMv8 JIT integration straightforward for Windows x64.
