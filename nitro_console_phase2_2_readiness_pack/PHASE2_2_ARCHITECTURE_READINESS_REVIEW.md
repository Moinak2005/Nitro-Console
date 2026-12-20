# Nitro Console — Phase 2.2 Architecture Consistency & Implementation Readiness Review

**Status:** Review completed; implementation readiness not yet granted  
**Reviewed branch snapshot:** `main` at `36c9b59e0f8d571eb6b596bbcf3f3241563cf3d3`  
**Phase 2.1 integration commit:** `ff5f1174c9289cf5ee556381ad65c2c40ee27b51`  
**Review date:** 2026-12-20  
**Scope:** Phase 2 baseline documents 01–09 and `nitro_console_phase2_1_engineering_review_corrected.md`

---

## 1. Executive decision

The Phase 2.1 corrections are present in the current `main` snapshot, and the nine baseline files contain the intended integration addenda. The corrected engineering review is also present in the repository.

However, the integrated documents are **not yet internally consistent enough to freeze as a production specification or begin full console implementation**. The highest-priority blockers are:

1. The ABI rules are written down, but the exact normative C declarations and complete structure layouts are still missing. The old illustrative ABI block remains in document 07 and conflicts with parts of the newer lifecycle prose.
2. The process-wide `ProcessExceptionDispatcher` has no unambiguous binary owner or DLL lifetime boundary. This must be resolved before multiple profile DLLs can safely share it.
3. Several earlier sections still retain AVX2-only or older GPU fallback wording that conflicts with the Phase 2.1 addenda.
4. The original master roadmap remains alongside M1–M10 and does not unambiguously define which gates permit architecture freeze versus the beginning of a PS1 vertical slice.

**Recommendation:** Treat Phase 2.2 as a consistency repair and specification-completion phase. Ratify a single ABI v1 header proposal, define the shared-runtime/profile-DLL binary layout, reconcile stale statements, then implement M1. Do not begin PS1 hardware implementation until M1–M3 pass.

This is a document-level review. It does not claim that Nitro code has been built, that M1 has passed, that hardware behavior has been validated, or that REA was re-run.

---

## 2. Review basis and limits

The review used the current remote `main` contents at the branch snapshot above:

- `01_ARCHITECTURE_VALIDATION.md`
- `02_SHARED_CORE_DESIGN.md`
- `03_CPU_EXECUTION_DESIGN.md`
- `04_MEMORY_AND_BUS_DESIGN.md`
- `05_GRAPHICS_AND_SHADER_DESIGN.md`
- `06_CONSOLE_PROFILE_DESIGN.md`
- `07_NATIVE_HOST_INTEGRATION.md`
- `08_IMPLEMENTATION_FEASIBILITY.md`
- `09_FINAL_MASTER_ARCHITECTURE.md`
- `nitro_console_phase2_1_engineering_review_corrected.md`

The corrected review says its 24 source-file/symbol citations were checked at pinned upstream commits, but it also explicitly says that upstream projects were not built or run and that REA itself was not re-run. This Phase 2.2 review preserves those limits. No emulator implementation, binary, firmware, or GPU validation was executed as part of this review.

---

## 3. Findings by priority

### BLOCKER B1 — ABI v1 is not yet a complete, executable contract

**Affected:** 07, 09, corrected engineering review 2D/2E  
**Evidence in the baseline:** Document 07 labels its old C declarations as illustrative/history, but the new Phase 2.1 section only lists required structure names and export categories. It does not provide the complete field layout or exact prototype for every export.

Specific inconsistencies and omissions:

- The old `Nitro_CreateSession` returns a handle directly, while the later contract says creation initializes `*out_session = NULL` before work. The normative signature is therefore not actually stated.
- The old declarations use incomplete/undeclared `NitroSessionConfig`, `NitroTitleInfo`, and `NitroPadState` structures. Their exact fields, sizes, alignment, and ownership rules are absent.
- The host-integration prose names `OnStateChanged`, but the old `NitroHostCallbacks` example does not contain that callback.
- `Nitro_DestroySession` is declared `void`, while the general rule says exports translate failures to `NitroResult`. Decide whether destruction can report failure and make the declaration consistent.
- `Nitro_GetAbiVersion` only returns one `uint32_t`; the version packing and major/minor negotiation semantics are not specified.
- UTF-8 output buffering is described, but the exact `Nitro_GetLastError` and title-metadata-probe signatures are not written down.
- Exact per-function thread-safety, state preconditions, nullability, buffer-size semantics, and error codes are not attached to prototypes.

**Required action:** Adopt or revise the accompanying `nitro_core_abi_v1_draft.h` as the single normative proposal. The draft uses a `uint64_t` session token, an `out_session` creation parameter, fixed-width result types, pack-8 structs, explicit `__cdecl`, and complete callback definitions. Treat it as a proposal until the project owner ratifies it and the C/C++/C# layout tests pass.

**Exit criterion:** One checked-in `nitro_core_abi.h` is compiled by both C and C++ translation units, exports are verified by name, and a C# test host successfully loads the stub DLL and validates all sizes/offsets and round trips.

### BLOCKER B2 — The process-wide dispatcher has no defined binary owner

**Affected:** 01, 02, 04, 06, 07, 09  
**Evidence in the baseline:** The documents require one host-lifetime `ProcessExceptionDispatcher`, but the load path names `NitroCore.<Profile>.dll` as the library loaded by C#. They do not say which loaded binary contains the dispatcher or how profile DLLs reach it.

This matters because a process-wide VEH handler cannot safely live inside a profile DLL that may be unloaded while another session still exists. It also must not be compiled as a separate static singleton into every profile DLL, because that could create multiple registrations and incompatible copies of process-wide state.

**Required action:** Specify a stable, process-lifetime native runtime module, for example `NitroHostRuntime.dll` (name is a proposal), which owns:

- the single VEH registration and `ProcessExceptionDispatcher`;
- the immutable range-snapshot publication and reader-quiescence protocol;
- session-handle validation/registry, if the proposed integer handle model is adopted;
- process-wide host CPU capability discovery and other genuinely process-wide facilities.

Profile DLLs should import a stable runtime interface and own only per-session/per-profile state. The runtime module must remain loaded until every session has been destroyed and all dispatcher readers have quiesced. Document which common services are in the persistent runtime versus which are profile-linked modules.

**Exit criterion:** A module/dependency diagram identifies every DLL, who loads it, who owns each singleton/process service, and the exact order for startup, profile load, session destroy, profile unload, and host shutdown.

### BLOCKER B3 — “Only one profile DLL loaded” wording conflicts with concurrent sessions

**Affected:** 01, 06, 07, 09, corrected engineering review 2A/2E  
**Evidence in the baseline:** The loading rule says only the selected profile DLL is loaded during an emulation session. M3 requires two simultaneous sessions, but the documents do not state whether those sessions may target different consoles.

**Required action:** Define the rule precisely:

- Per session, the session uses one profile module.
- Multiple sessions using the same profile may share one loaded module with independent `ConsoleSession` instances.
- If simultaneous sessions may use different profiles, each distinct active profile module must remain loaded until its own last session is destroyed.
- If Nitro intentionally supports only one active console session in the product, state that restriction explicitly and adjust M3 accordingly.

**Exit criterion:** M3's two-session test states whether it covers same-profile sessions, different-profile sessions, or both.

### HIGH H1 — Stale AVX2/FMA wording remains in earlier sections

**Affected:** 01, 02, 03, 05, 06, 09  
**Evidence:** The Phase 2.1 addenda define scalar/interpreter, SSE2 baseline, optional AVX2, and independently detected FMA/BMI capabilities. But earlier text still says:

- 01 Correction D still refers to “reusable x86-64/AVX2 emitters” as the shared host backend.
- 02's `Nitro.CpuJit` row still describes “x86-64/AVX2 emitter wrappers” without identifying SSE2 as the baseline.
- 03's PS2 row describes `128-bit XMM/YMM` as one unqualified strategy; YMM use must be capability-gated.
- 09's older Phase 3B roadmap still says “AVX2 Software GS” as though it were a required path.

**Required action:** Replace these with one consistent formulation: scalar/reference path; mandatory x86-64 SSE2 baseline; optional AVX2 only after CPUID + OSXSAVE/XCR0 validation; FMA3/BMI and other extensions detected independently. Use SIMD terminology in older sections only when clearly marked as optional/runtime-dispatched.

**Exit criterion:** Search all nine documents for `AVX2`, `FMA3`, `YMM`, `BMI`, and `SSE2`; each occurrence must be consistent with the three-level dispatch contract.

### HIGH H2 — `SoftwareFramePresenter` definition and fallback semantics still contradict

**Affected:** 05, 06, 09, corrected engineering review 2C  
**Evidence:** Document 05 Layer A still calls `SoftwareFramePresenter` a “zero-copy staging texture upload”. The authoritative Phase 2.1/engineering-review contract says it owns or consumes a CPU framebuffer and that uploading through a GPU swapchain is optional. A GPU upload cannot be the device-independent presentation route after GPU device loss.

The Xbox 360 row still names a native render-target EDRAM fallback when ROV/interlock is unavailable. The correction section later says such a fallback is acceptable only if ordering, blending, depth, and framebuffer-feedback semantics are proven. These statements should not read as an automatic guaranteed fallback.

**Required action:** Define `SoftwareFramePresenter` as a CPU-owned frame path with explicit pixel format, pitch, dimensions, and buffer lifetime. Separate CPU framebuffer production from optional GPU upload/presentation. Document a host-side CPU presentation route for bring-up/device-loss cases. Change every hardware fallback statement to “validated alternate hardware path, validated software path, or unsupported”; do not promise native render-target fallback unless its semantics pass the console-specific suite.

**Exit criterion:** No GPU device/shader is required to produce the CPU reference frame. The same diagnostic frame can be produced when the GPU renderer is disabled or unavailable.

### HIGH H3 — The old Phase 3A roadmap conflicts with M1–M10 sequencing

**Affected:** 09, 06, 08  
**Evidence:** Document 09 retains a Phase 3A bullet that groups ABI, session lifecycle, memory, scheduler, Vulkan/D3D12, audio, and a PS1 hardware/software GPU/SPU vertical slice. The Phase 2.1 addendum separately defines M1–M10, where M1–M3 are ABI/lifecycle/isolation, M4 memory, M5 interpreter, M6 software graphics, M7 audio/input, M8 first PS1 boot, M9 JIT, M10 hardware RHI.

**Required action:** Keep the phase names but rewrite the roadmap to make the gates authoritative:

1. **M1–M3:** ABI, DLL lifecycle, dispatcher/session isolation. No console hardware implementation.
2. **M4:** memory primitives and host OS support.
3. **M5–M7:** PS1 interpreter, CPU-only software graphics output, audio/input fixtures.
4. **M8:** first legal homebrew PS1 boot and controlled game execution.
5. **M9:** optional JIT/IR only after interpreter parity.
6. **M10:** Vulkan/D3D12 hardware renderer and recovery after the software path is stable.

Architecture sign-off after M1–M3 is different from completion of the first PS1 vertical slice after M4–M8. The docs must say this explicitly.

**Exit criterion:** Document 09 has one canonical milestone sequence and no earlier paragraph that implies full PS1 hardware implementation begins before M1–M3.

### HIGH H4 — Memory and reservation tables mix different levels of abstraction

**Affected:** 03, 04, 06  
**Evidence:** Document 04 labels its table “Physical RAM” but includes PS1 BIOS ROM and scratchpad in the same cell as RAM; other rows mix guest physical memory, local store, VRAM, device windows, and host virtual reservations. Document 03's reservation table contains fixed granule claims (PS3 128 B, Xbox 360 128 B/4–8 B, GC/Wii 32 B, Switch 64 B) without per-claim primary hardware evidence in the baseline.

**Required action:** Split the memory inventory into separate fields:

- guest DRAM/RAM;
- ROM/firmware regions;
- local stores/scratchpads/VRAM;
- guest physical address map and aliases;
- host virtual reservation/view sizes;
- device/MMIO windows;
- write-watch/dirty-page mechanism.

For exclusive-monitor granules, distinguish a host implementation granule from the guest-visible architectural reservation semantics. Mark each exact size as `HARDWARE_CROSS_CHECK_REQUIRED` until backed by a primary hardware document or a pinned implementation plus a clear claim scope. Do not use a host cache-line size as a proxy for guest semantics.

**Exit criterion:** Every memory-map and reservation-table entry identifies its address-space layer, source, confidence, and validation test.

### HIGH H5 — Firmware/boot claims are presented as exact but lack a per-profile evidence ledger

**Affected:** 01, 06, 08  
**Evidence:** Document 06 calls its matrix “exact” and assigns mandatory/optional assets and HLE/LLE boot routes, but the rows do not cite the title class, emulator behavior evidence, firmware version range, or validation fixture that supports each assertion. This is especially important for claims such as zero-firmware boot for particular content classes, required update packages, or exact ROM sizes.

**Required action:** Add columns for content type (homebrew/retail), required user-supplied artifact, optional artifact, supported version range, boot path, evidence reference, and validation status. Separate “documented by an upstream implementation”, “confirmed by primary hardware/documentation”, and “tested by Nitro”. Avoid calling values exact until the underlying evidence is recorded. Keep proprietary files/keys out of the repository.

**Exit criterion:** Each profile has at least one explicit boot path and a traceable dependency list; no commercial-title compatibility claim is implied by a firmware row alone.

### HIGH H6 — The evidence vocabulary is only partially propagated

**Affected:** 01, 08, 09  
**Evidence:** Document 01 adds the Phase 2.1 status vocabulary, but earlier tables still use older statuses such as `VERIFIED` for source patterns and `ADAPTABLE` without clearly stating Nitro validation status. Document 09 still has the heading “Summary of Validated Design Decisions”, which can be read as claiming Nitro-level validation even though the document says it is pre-implementation.

**Required action:** Add an explicit rule that `VERIFIED` means only the claim's stated source/hardware evidence was verified, not that Nitro implemented or tested it. Prefer separate fields for `source_status`, `nitro_status`, and `hardware_status`. Rename document 09's section 3 to “Architecture Decisions and Evidence Boundaries”.

**Exit criterion:** No heading or status label can be read as saying Nitro is validated when only an upstream symbol or architecture pattern was inspected.

### MEDIUM M1 — Original Xbox spike omits MSHV from its benchmark description

**Affected:** 03, 08, 09  
**Evidence:** Document 03 now compares interpreter, custom JIT, WHPX, and MSHV. Document 08's original “Spike 1” still describes WHPX versus x86-32 JIT only. Document 09's older roadmap also refers to x86 JIT versus WHPX/MSHV but does not state a shared workload/correctness matrix.

**Required action:** Keep the interpreter as bring-up/reference and compare all four candidates—interpreter, custom x86 JIT, WHPX, MSHV—where the host/build configuration supports them. Record build prerequisites, VM exits, MMIO/PIO counters, reset behavior, determinism, correctness, and frame-time results. No winner is assumed.

### MEDIUM M2 — M1–M10 tests refer to fixtures that do not yet exist as named artifacts

**Affected:** 01, 03, 05, 07, 08, 09  
**Evidence:** The acceptance gates refer to a named/versioned CPU/GTE corpus, deterministic diagnostic frames, an audio fixture, homebrew test apps, and per-feature hardware accuracy suites, but the baseline does not define their filenames, hashes, provenance, expected outputs, or license status.

**Required action:** Create a test-manifest document with stable fixture IDs, filenames/URLs or generation recipes, SHA-256 hashes, license/provenance, expected output/state, runner command, and pass tolerance. Diagnostic patterns can be generated in-repo; game/homebrew artifacts must have clear redistribution rights or remain user-supplied.

### MEDIUM M3 — Dependency claims are too broad to serve as a legal bill of materials

**Affected:** 02, 08  
**Evidence:** Document 02 says NitroCore links only permissive libraries but includes dependencies whose exact licenses and build/linking arrangements still need to be audited. Document 08 itself requires per-file and dependency-level auditing.

**Required action:** Replace “only permissive” with “candidate dependencies pending pinned-version/license review”. Add a dependency manifest with exact version/commit, license expression, static/dynamic use, modifications, notices, and distribution obligations. No code reuse or binary distribution should be cleared by a repository-level license label alone.

### MEDIUM M4 — Repository includes backup and tooling artifacts in the architecture tree

**Affected:** Current repository tree at reviewed `main` snapshot  
**Evidence:** The remote tree contains `NitroConsole_Phase2_Validation/_phase2_1_preintegration_backup_20261220_132146/` with nine duplicate baseline documents and a root-level `nitro_phase2_1_baseline_integration_pack_v3/` with the integration script and guides.

**Required action:** Keep one authoritative copy of each baseline document. The backup is already recoverable from Git history, so decide whether to retain it as a clearly marked archive or remove it in a separate repository-hygiene commit after verifying history. Move reusable maintenance scripts to a `tools/` or `scripts/` directory, or keep them outside the shipped source repository. Do not delete the corrected engineering review or original REA evidence.

---

## 4. File-by-file disposition

| File | Phase 2.2 action | Priority |
|---|---|---|
| 01 — Architecture validation | Propagate source/Nitro/hardware status separation; remove AVX2-only wording from Correction D; preserve source audit corrections. | High |
| 02 — Shared core | Update CPU emitter wording; define the stable runtime binary owner and dependency boundary. | Blocker / High |
| 03 — CPU execution | Mark XMM/YMM as runtime-dispatched; add primary evidence for exclusive-monitor claims; make Xbox candidate matrix consistent. | High |
| 04 — Memory & bus | Separate RAM/ROM/local-store/device map/host reservation; document OS API support and fallback. | High |
| 05 — Graphics & shader | Correct `SoftwareFramePresenter` definition; make every fallback explicitly semantics-validated. | High |
| 06 — Console profiles | Clarify concurrent profile loading semantics; make firmware/boot matrix evidence-backed; preserve Switch 1/2 separation. | High |
| 07 — Native host integration | Replace old illustrative API with exact normative ABI header and per-export contracts. | Blocker |
| 08 — Feasibility | Include MSHV in Xbox spike; narrow dependency-license statements; define measurable spike outputs. | Medium |
| 09 — Master architecture | Remove stale roadmap/AVX2 statements; distinguish M1–M3 architecture sign-off from M4–M8 PS1 vertical slice; rename “validated” heading. | High |

---

## 5. Proposed M1 ABI PoC implementation plan

M1 is a **stub interoperability test**, not an emulator. It should not implement guest CPU, GPU, firmware, timing, or memory semantics.

### M1-A — Ratify the ABI proposal

- Review `nitro_core_abi_v1_draft.h` in this pack.
- Confirm whether `NitroSessionHandle` should be a `uint64_t` token or retain an opaque pointer. The draft recommends `uint64_t` so stale/destroyed handles can be rejected by a stable runtime registry without dereferencing freed memory.
- Confirm callback fields, result constants, viewport shape, title metadata fields, and whether `DestroySession` returns a result.
- Freeze Windows x64 + `__cdecl` + pack-8 as v1's supported target.

### M1-B — Build the minimal native stub

- Create a `NitroHostRuntime`/stub DLL and export every v1 function.
- Compile the header in at least one C translation unit and one C++ translation unit using the supported MSVC x64 toolchain.
- Add `static_assert(sizeof(...))` and `static_assert(offsetof(...))` for every public structure.
- Inspect exports with `dumpbin /exports` (or an equivalent export-table inspection tool); confirm the names are undecorated and match the header.
- Do not yet load any real console profile or start emulation threads.

### M1-C — Build the C# interop test host

- Load the stub using `NativeLibrary.Load`.
- Resolve every required export by exact name.
- Use explicit Cdecl delegates/function pointers and keep callback delegates rooted for the entire registered lifetime.
- Compare `Marshal.SizeOf<T>()` and `Marshal.OffsetOf<T>()` with native-reported values.
- Round-trip non-default values for every public structure.
- Test UTF-8 strings, null inputs, output buffers of size 0/1/required-size, and required-byte reporting including the NUL terminator.
- Test callbacks originating from a native worker thread and confirm managed exceptions do not cross the native boundary.

### M1-D — Required negative cases

- ABI major mismatch.
- Struct shorter than the minimum known prefix.
- Larger append-only struct accepted without writing beyond caller size.
- Missing DLL and missing export.
- Null output handle initialization before create failure.
- Invalid session token and repeated destroy.
- Invalid state transitions (`Start` before `LoadTitle`, repeated `Pause`, `Stop` from stopped state), according to the ratified state table.
- UTF-8 output buffer truncation and exact required-byte count.

### M1 pass condition

Every test above passes on Windows x64; native and managed size/offset values match; no C++ or managed exception crosses the ABI; exports are stable; and all error paths leave the C# host responsive. M1 does not pass merely because the DLL loads.

---

## 6. Required decisions before implementation

Record explicit answers in the baseline or a dedicated decision log:

1. **Runtime DLL ownership:** Which binary owns `ProcessExceptionDispatcher` and is guaranteed to outlive profile DLLs?
2. **Multi-session policy:** Can different console profiles run in parallel, or is there only one active console session globally?
3. **Handle model:** Opaque pointer or `uint64_t` generation-safe token?
4. **ABI version representation:** Packed major/minor or a full `NitroAbiInfo` structure?
5. **Destroy contract:** Can `DestroySession` report a failure, and what failure states are recoverable?
6. **Callback model:** Which callbacks exist, which threads invoke them, and what is the shutdown ordering?
7. **API concurrency:** Which methods are safe to call concurrently and which are serialized by the host?
8. **Target OS baseline:** Minimum supported Windows version and fallback behavior for `VirtualAlloc2`/`MapViewOfFile3`.
9. **Graphics modes:** Is the CPU presenter available without a GPU device, and what exactly happens after device loss?
10. **Test fixtures:** Which lawful, redistributable or generated files comprise M5–M10 test corpora?

---

## 7. Phase 2.2 completion and release gates

Phase 2.2 is complete when:

- [ ] B1–B3 are resolved in the written architecture.
- [ ] H1–H6 are reconciled across the nine files.
- [ ] All old conflicting statements are removed or explicitly marked historical/non-normative.
- [ ] The ABI header is ratified and the M1 stub compiles as both C and C++.
- [ ] The host/runtime/profile DLL ownership diagram is checked in.
- [ ] The M1 test manifest and fixture-provenance format exist.
- [ ] The corrected source-audit status remains distinct from Nitro implementation validation.

**Architecture freeze rule:** Freeze the v2.1 baseline for implementation planning only after M1–M3 pass. M4–M8 then deliver the first PS1 software vertical slice; M9 and M10 extend it with JIT and hardware graphics. Full multi-console implementation remains out of scope until each profile has its own evidence-backed hardware plan and tests.

---

## 8. Repository notes

The current reviewed `main` snapshot contains the nine integrated documents, the corrected engineering review, the timestamped pre-integration backup folder, and the v3 integration helper pack. The backup and helper pack are not runtime dependencies. Keep them only if they are intentionally part of the project's documentation/tooling history; otherwise handle their relocation/removal in a separate, reviewable hygiene change. Do not mix that cleanup into ABI or architecture changes.
