# Phase 2.1 Baseline Integration — Scope and Technical Decisions

This guide accompanies `apply_phase2_1_baseline_integration.py`.

## Documents covered

| File | Integration |
|---|---|
| `01_ARCHITECTURE_VALIDATION.md` | Correct xemu WHPX evidence, Lichii core-count nuance, and source-vs-Nitro validation status. |
| `02_SHARED_CORE_DESIGN.md` | Process-lifetime VEH dispatcher, RCU/epoch reclamation, standard presenter/capability names, host CPU baseline. |
| `03_CPU_EXECUTION_DESIGN.md` | Scalar/interpreter, SSE2 baseline, optional AVX2; independent FMA/BMI feature checks; W^X; corrected WHPX source path. |
| `04_MEMORY_AND_BUS_DESIGN.md` | Process-wide range routing, safe callback-context reclamation, DLL-unload barrier, Windows API support constraints. |
| `05_GRAPHICS_AND_SHADER_DESIGN.md` | Semantics-preserving shader fallbacks, renderer tiers, CPU frame path, device-loss distinction, accuracy tests. |
| `06_CONSOLE_PROFILE_DESIGN.md` | Runtime-dispatched PS2 software GS and Switch 1/Switch 2 source interpretation. |
| `07_NATIVE_HOST_INTEGRATION.md` | Fixed-width C ABI, calling convention, packing, struct versioning, UTF-8 ownership, callback and lifecycle rules. |
| `08_IMPLEMENTATION_FEASIBILITY.md` | Corrected WHPX candidate status, additional technical spikes, per-file licensing caution. |
| `09_FINAL_MASTER_ARCHITECTURE.md` | Pre-implementation status and M1–M10 gated roadmap. |

## Key decisions

1. **VEH lifetime:** `active_calls` alone is not enough to prove safety. Use a reviewed RCU/epoch or hazard-pointer protocol. A profile DLL cannot unload until workers, exported calls, and fault readers are quiescent.
2. **CPU features:** Three execution levels: reference scalar/interpreter, mandatory x86-64 SSE2, optional AVX2. FMA3 and BMI extensions are detected independently. Floating-point parity is guest-specific.
3. **W^X:** Code pages are writable/non-executable during emission and executable/read-only when run. Invalidation/reclamation must account for executing threads. Dual-mapped RW/RX is not the strict default W^X policy.
4. **Graphics:** Vulkan and D3D12 are probed separately. INT64 cannot be generally lowered to INT32. A fallback is allowed only when guest-visible semantics are tested.
5. **ABI:** `NitroResult` is `int32_t`; structures use size/version prefixes and append-only compatibility. Exports have explicit calling convention and visibility. Host callbacks cannot synchronously destroy their own session.
6. **xemu:** The pinned commit has a conditional WHPX backend under `target/i386/whpx/`. Nitro-specific integration remains a benchmark question.
7. **Milestones:** M1–M3 prove ABI/session/VEH lifecycle before implementing console hardware. M5 onward starts the PS1 vertical slice.

## Manual review still required

The script does not claim to freeze the specification. After applying:
- Review all cross-document references and headings.
- Confirm the complete ABI header compiles as C and C++ and C# layout tests pass in M1.
- Review the VEH reader/reclamation design with concurrency tests; the document cannot prove the implementation race-free.
- Run `git diff --check`.
- Keep Phase 1 REA report duplicates until hashes prove there are no unique files.
