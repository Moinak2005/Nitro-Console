#!/usr/bin/env python3
"""Guarded local integration for Nitro Console Phase 2.2 ratified decisions.

This script edits only the nine Phase 2 validation documents plus adds the
ratified decision log, canonical ABI headers, and test manifest. It creates a
new local branch and never commits or pushes.
"""
from __future__ import annotations
import argparse
import datetime as _dt
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

BASE_COMMIT = "c8afc688090b44a49639608a7de07d53a44af721"
BRANCH = "phase2-2-ratified-architecture"
DOCS = {
    "01": "NitroConsole_Phase2_Validation/01_ARCHITECTURE_VALIDATION.md",
    "02": "NitroConsole_Phase2_Validation/02_SHARED_CORE_DESIGN.md",
    "03": "NitroConsole_Phase2_Validation/03_CPU_EXECUTION_DESIGN.md",
    "04": "NitroConsole_Phase2_Validation/04_MEMORY_AND_BUS_DESIGN.md",
    "05": "NitroConsole_Phase2_Validation/05_GRAPHICS_AND_SHADER_DESIGN.md",
    "06": "NitroConsole_Phase2_Validation/06_CONSOLE_PROFILE_DESIGN.md",
    "07": "NitroConsole_Phase2_Validation/07_NATIVE_HOST_INTEGRATION.md",
    "08": "NitroConsole_Phase2_Validation/08_IMPLEMENTATION_FEASIBILITY.md",
    "09": "NitroConsole_Phase2_Validation/09_FINAL_MASTER_ARCHITECTURE.md",
}

ADDENDA = {
"01": r'''\n\n## Phase 2.2 Ratified — Architecture authority and evidence boundaries\n\nThis section records owner-ratified Phase 2.2 decisions and supersedes conflicting profile-loading, runtime-ownership, and milestone statements above. The decisions are architecture requirements; they do not establish implementation or test completion.\n\n- `NitroHostRuntime.dll` is loaded once per host process and is the sole owner of the public C ABI, session registry, profile-module loader/reference counts, process-wide capability state, and `ProcessExceptionDispatcher`/VEH registration.\n- A profile DLL is loaded on demand when a session needs that profile. Sessions of the same profile share one loaded module but have independent session contexts. Different profile modules may coexist for concurrent sessions. Unload occurs only after the profile's final session is destroyed and all calls/readers/callbacks capable of entering its code have quiesced.\n- The public host API is exported only by `NitroHostRuntime.dll`; profile DLLs expose a separate versioned internal function table. The existing C# UI/library/selector remain unchanged.\n- Source-symbol verification is evidence of source layout only. It is not evidence of Nitro implementation, accuracy, performance, legal clearance, or a successful REA rerun. Preserve `SOURCE_SYMBOLS_VERIFIED`, `CLAIM_NARROWED`, `NITRO_VALIDATION_PENDING`, `NITRO_SPIKE_REQUIRED`, and `HARDWARE_CROSS_CHECK_REQUIRED` as distinct statuses.\n\n### Ratified M1–M10 authority\n\nThe only authoritative implementation gates are in the Phase 2.2 ratified decision log: M1 public ABI/runtime/plugin-boundary PoC; M2 lifecycle stress; M3 same-profile and cross-profile multi-session isolation; M4 memory primitives plus minimum-Windows decision; M5 PS1 interpreter corpus; M6 CPU-only graphics; M7 audio/input; M8 legal PS1 homebrew boot; M9 JIT parity/performance; M10 hardware RHI/device-loss tests. M1–M3 are architecture sign-off; M4–M8 are the first PS1 software vertical slice. A design claim or compile-only header check is not a passed milestone.\n''',
"02": r'''\n\n## Phase 2.2 Ratified — Runtime ownership and shared-core boundary\n\n`NitroHostRuntime.dll` is the one process-lifetime native runtime. It owns the public host ABI exports, session-handle registry, profile-module loader/refcounts, process-wide capability discovery, and the single `ProcessExceptionDispatcher`/VEH registration. `NitroCore` is the shared C++20 service framework hosted by this runtime; it is not copied as a second process-wide runtime inside each profile DLL.\n\nProfile DLLs expose only the internal versioned `NitroProfileApiV1` function table (`NitroProfile_QueryApi`). The runtime adapts public host calls to the selected profile's per-session context. Profiles never own public `NitroSessionHandle` tokens and never install/remove VEH handlers. Same-profile sessions share the loaded module but retain separate session contexts. Different profile modules may be loaded simultaneously.\n\nThe lifecycle is: C# loads `NitroHostRuntime.dll` → `Nitro_Initialize` registers process-lifetime services → runtime loads a profile on demand → create session → stop/destroy session → release profile reference after all calls/readers quiesce → unload profile after its last session → `Nitro_Shutdown` → C# unloads the runtime. Do not perform runtime initialization in `DllMain`.\n\nPer-session resources (worker threads, memory views, GPU/audio resources, queues, profile contexts) are owned by session objects. Process-lifetime services (dispatcher, handle registry, module registry) are owned by the host runtime and are intentionally not session-local. `DestroySession` must establish quiescence before a profile module can be unloaded.\n\nThe dependency list above is a candidate inventory, not a blanket statement that every direct/transitive dependency is permissively licensed. Pin and audit each dependency's exact version, per-file notices, transitive dependencies, linking mode, and redistribution obligations under the five-layer legal review in document 08.\n''',
"03": r'''\n\n## Phase 2.2 Ratified — Host execution and profile boundaries\n\nThe shared host execution levels are: (1) scalar C++/guest interpreter reference; (2) mandatory x86-64 SSE2 baseline; (3) optional AVX2 only when both CPU feature bits and OS-enabled XCR0 state permit it. FMA3, BMI1/2, POPCNT, MOVBE, SSSE3, and SSE4.x are independent capabilities, not consequences of AVX2. Query the maximum CPUID leaf before reading feature leaves; execute XGETBV only after OSXSAVE is confirmed. Define guest-visible floating-point behavior per guest ISA and test optimized execution against the reference; FMA contraction is never enabled globally by assumption.\n\nThe Original Xbox execution spike must compare the x86 interpreter, custom x86-32-to-x86-64 JIT, WHPX, and MSHV against common workloads, correctness traces, determinism, reset behavior, MMIO/PIO exit counts, host prerequisites, and frame-time measurements. Keep the interpreter as bring-up/reference. Neither upstream WHPX source presence nor the host's virtualization features prove Nitro compatibility or performance.\n\nThe W^X policy remains: emit into writable/non-executable pages, transition to executable/read-only before execution, flush the instruction cache after emission/patching, invalidate with safe generation/epoch tracking, and reclaim only after no executing thread can remain in the code pages. Dual RW/RX mappings are optional and require separate mitigation review.\n\nProfile-specific decoders, architectural state, exceptions, and guest floating-point semantics remain inside each profile; the shared JIT toolkit provides host-side emitters and optional IR/compiler utilities only.\n''',
"04": r'''\n\n## Phase 2.2 Ratified — Guest memory versus host virtual memory\n\nKeep five address/resource concepts separate in design tables and code: (1) guest physical RAM/ROM/local store; (2) guest virtual address spaces and guest MMU/TLB/BAT/GMMU translations; (3) guest device apertures and MMIO/PIO windows; (4) host virtual reservations/mappings used to implement guest backing; and (5) host physical pages/commit and operating-system allocation granularity. A guest address range, a guest RAM capacity, and a host reservation size are not interchangeable values.\n\n`SharedMemorySection`, `VirtualAddressSpace`, alias views, dirty tracking, and `FaultInterceptor` are host implementation primitives. Exact guest maps, bus decode, endianness, access permissions, mirroring, reservation/exclusive-monitor behavior, and device windows are owned by the console profile. Do not present a host reservation size as a hardware fact.\n\nAny reservation granule or exclusive-monitor size in the console table remains provisional until supported by primary hardware documentation or a dedicated hardware cross-check. Emulator-source observations must be labelled as such.\n\nDecision 8 is deferred: no minimum Windows release is selected here. Resolve it at M4 before memory-API implementation. M1–M3 must not depend on `VirtualAlloc2` or `MapViewOfFile3`; M4 must test actual API availability, a separately validated fallback where feasible, and an explicit unsupported result otherwise.\n''',
"05": r'''\n\n## Phase 2.2 Ratified — Device-independent software frame path\n\n`SoftwareFramePresenter` accepts a CPU-owned frame buffer described by explicit pixel format, width, height, row pitch, and buffer-lifetime/ownership rules. The CPU renderer must be able to produce that frame without Vulkan, D3D12, a shader compiler, a GPU device, or a GPU upload. The host must provide a CPU presentation route for initial bring-up and GPU-device-loss scenarios. Uploading the CPU frame to a GPU texture is an optional fast path only; it is not the definition of the software fallback. A GDI/DIB route is an M6 prototype candidate.\n\nVulkan and D3D12 feature capabilities are queried independently. A multi-pass or alternate hardware path is acceptable only after profile-specific tests establish matching ordering, blending, depth, and framebuffer-feedback behavior. Otherwise select a validated software renderer or report the mode unsupported. Swapchain out-of-date/suboptimal conditions are not device loss; D3D12 device removal/reset must be handled separately.\n''',
"06": r'''\n\n## Phase 2.2 Ratified — Profile module/session lifetime and firmware evidence\n\nThe earlier single-profile-at-a-time wording is superseded. `NitroHostRuntime.dll` remains loaded once per process. The runtime loads each profile module on demand. Multiple sessions for one profile share its loaded module and have independent contexts; different profile modules may coexist when separate sessions require them. The runtime unloads a profile only after its last session is destroyed and every call, worker, callback, and fault reader that could enter profile code has quiesced. The product UI may still limit v1 to one active gameplay session.\n\nAll public host exports and public `NitroSessionHandle` values belong to `NitroHostRuntime.dll`. A profile DLL exports only `NitroProfile_QueryApi` and implements the internal versioned `NitroProfileApiV1` table. It must not register/remove VEH handlers or duplicate process-wide state.\n\n### Firmware/boot evidence ledger requirement\n\nThe boot matrix is an engineering hypothesis register until each row is cross-checked. Add, for every mandatory and optional asset: primary source/document and revision; exact asset format/size; whether required for boot, title compatibility, or optional presentation; user-supply/keys requirement; legal/redistribution status; confidence/status (`HARDWARE_CROSS_CHECK_REQUIRED`, `NITRO_VALIDATION_PENDING`, or documented verified basis); and the test fixture proving the boot path. Do not convert emulator implementation behavior into a primary hardware fact. Never bundle proprietary firmware, BIOS, keys, or commercial content.\n''',
"07": r'''\n\n## Phase 2.2 Ratified — Normative public host ABI and internal plugin ABI\n\nThe Phase 2.1 illustrative declarations and profile-export model are superseded for implementation by these canonical headers:\n\n- `native/include/nitro/nitro_core_abi.h` — public C ABI exported only by `NitroHostRuntime.dll`.\n- `native/include/nitro/nitro_profile_api.h` — internal versioned function-table ABI used between `NitroHostRuntime.dll` and a profile DLL. It is not exposed to the C# host.\n\nThe public API uses `NitroResult=int32_t`, opaque generation-safe `NitroSessionHandle=uint64_t` (zero invalid), explicit `__cdecl`, `extern "C"`, fixed-width scalar fields, pack-8, and size/version-prefixed structs. Major ABI mismatch is fatal; minor compatibility is append-only and feature-checked. Strings are UTF-8; inputs are borrowed only for a call unless copied. Every output write respects the caller's `struct_size`. C++ exceptions never cross the ABI.\n\nThe C# host loads the runtime once, checks `Nitro_GetAbiVersion`, calls `Nitro_Initialize`, and resolves public exports from that module only. It passes a stable profile ID (for example `Nitro.PS1`) to metadata probe/session creation. The runtime loads the requested profile, obtains its `NitroProfileApiV1` table, creates a per-session profile context, and returns an opaque runtime handle. Different profiles may be loaded concurrently.\n\n`Nitro_Shutdown` succeeds only when no session, module call, callback, or fault reader remains and the process dispatcher has been safely shut down. The host calls it before `NativeLibrary.Free`. `Nitro_DestroySession` returns success only after workers/callbacks/API calls/fault readers are quiescent and no profile code can be entered for that session. A callback may enqueue Stop/Destroy but cannot synchronously call either operation.\n\nConcurrency is defined as follows: metadata probing is session-independent; viewport/input/settings calls validate and enqueue ordered session commands; save/load are serialized synchronous ABI-v1 operations and must be called off the UI thread; Start/Pause/Stop/Destroy serialize through the session state machine; Destroy cannot race a same-handle operation. Never hold the global registry lock while invoking profile code or callbacks.\n''',
"08": r'''\n\n## Phase 2.2 Ratified — Comparative spikes, evidence and dependency governance\n\n### Original Xbox spike scope\n\nThe required comparison is x86 interpreter versus custom x86-32-to-x86-64 JIT versus WHPX versus MSHV. Use the same guest workload and device model. Record host OS/build and hypervisor prerequisites; reset-vector and big-real-mode correctness; guest-state equivalence; deterministic replay; MMIO/PIO/VM-exit counts for PFIFO/PIT/SMBus; save-state feasibility; and frame-time distributions. Interpreter remains the initial bring-up/reference path. WHPX/MSHV source or platform availability is not a Nitro result.\n\n### Dependency bill of materials\n\nThe dependency names in document 02 are candidates only. Before integration/distribution, maintain a pinned BOM containing project/version/commit, direct versus transitive status, root and per-file licenses/notices, modifications, static/dynamic link mode, generated-code/toolchain obligations, required notices/source-offer obligations, and redistribution decision. Do not classify a dependency as permissive solely from its repository-level license.\n\n### Evidence status boundary\n\nKeep `SOURCE_SYMBOLS_VERIFIED`, `CLAIM_NARROWED`, `NITRO_VALIDATION_PENDING`, `NITRO_SPIKE_REQUIRED`, and `HARDWARE_CROSS_CHECK_REQUIRED` distinct. REA reports and upstream source review do not imply Nitro's implementation, hardware correctness, benchmark results, or legal clearance. The original Xbox spike and all architecture-specific hardware claims remain unproven until their stated tests pass.\n''',
"09": r'''\n\n## Phase 2.2 Ratified — Authoritative runtime architecture and roadmap\n\nThis section supersedes conflicting single-profile loading statements, the pre-Phase-2.1 Phase 3A–3D roadmap, and any wording that describes untested decisions as validated. The baseline is **Phase 2.2 architecture ratified; implementation and validation pending**. Ratification is not a production freeze.\n\n### Runtime/module architecture\n\nThe existing C# UI, library, and console selector remain unchanged. C# loads one `NitroHostRuntime.dll` per process. This runtime exports the public host ABI, owns the session registry and profile-module reference counts, and owns the process-wide `ProcessExceptionDispatcher`. `NitroCore` is the shared C++20 service framework hosted by this runtime. Each console profile DLL implements a separate internal versioned `NitroProfileApiV1` interface and owns only console-specific and per-session state. The runtime loads profile modules on demand. Same-profile sessions share one module but have separate contexts; different profile modules may coexist. Unload follows final-session destruction plus full call/worker/callback/fault-reader quiescence. The UI may expose one gameplay session in v1 without constraining native concurrency tests.\n\n### CPU, memory and graphics constraints\n\nHost execution levels are scalar/interpreter reference, mandatory x86-64 SSE2, and optional AVX2 after CPU plus OS-state checks. FMA3 and other ISA features are detected independently. Guest decoders/semantics remain profile-specific. Host memory primitives are separate from guest physical/virtual maps and device windows. Minimum Windows release is deferred to M4. `SoftwareFramePresenter` is CPU-owned and GPU-API-independent; GPU upload is optional. Vulkan and D3D12 capabilities are discovered independently, and unverified semantic fallbacks are not permitted.\n\n### Authoritative M1–M10 roadmap\n\n1. M1 — Public ABI/runtime/profile boundary proof on Windows x64/MSVC and .NET; native/managed layout, exports, UTF-8, error buffers, callbacks, invalid inputs.\n2. M2 — 100-cycle warmed lifecycle and leak/resource trend check.\n3. M3 — Two same-profile sessions, then cross-profile concurrent sessions; stress handle registry, callback and VEH isolation, and unload safety.\n4. M4 — Choose minimum Windows release; test memory APIs/fallbacks, reservations, aliases, protections, dirty tracking, and teardown.\n5. M5 — Versioned PS1 interpreter/reference corpus.\n6. M6 — CPU-only deterministic frame presentation through the existing `HWND`, without Vulkan/D3D12/GPU dependency.\n7. M7 — Audio/input fixtures and metrics.\n8. M8 — First legal owned/homebrew PS1 boot; verify pacing, save-state round trip and clean teardown.\n9. M9 — SSE2/optional AVX2 JIT parity against interpreter corpus; benchmark target is named-workload-specific, not universal.\n10. M10 — Hardware RHI feature validation and safe device-loss/swapchain recovery.\n\nM1–M3 are architecture/runtime sign-off; M4–M8 establish the first PS1 software vertical slice; M9 validates optional JIT acceleration; M10 validates hardware RHI. `NitroConsole_TestManifest.md` is the required fixture/provenance register before M5–M10.\n\n### Evidence and sign-off\n\nThe nine documents are a ratified design baseline, not proof of working code. Do not describe M1–M10 as passed until their acceptance tests run and results are recorded. Keep evidence statuses and pinned upstream commit traceability intact. No source-symbol audit, compile-only header smoke test, or architecture review alone constitutes a Nitro validation pass.\n''',
}

REPLACEMENTS = {
"01": [(
    '> *"Only the selected console profile DLL is loaded into memory during an emulation session. Other profile DLLs remain installed but unloaded."*',
    '> *"NitroHostRuntime.dll is loaded once per process. Profile DLLs are loaded on demand; same-profile sessions share a module, different profiles may coexist, and a module is unloaded only after its final session and all callers/readers have quiesced."*')],
"02": [(
    'Every subsystem inside `NitroCore` is instantiated inside a scoped **`ConsoleSession`** object (zero static mutable globals) so that unloading a console profile DLL reclaims 100% of threads, virtual reservations, GPU handles, and audio streams.',
    'Per-session subsystems are owned by scoped `ConsoleSession` instances. Process-lifetime services (including the session registry and `ProcessExceptionDispatcher`) are owned once by `NitroHostRuntime.dll`; session teardown releases session resources before a profile module can be unloaded.'),
   ('- **Minimal Dependency Footprint:** `NitroCore` links only permissive upstream libraries (`Xbyak`/`AsmJit`, `VMA`, `DirectX-Headers`, `SPIRV-Tools`, `cubeb`, `zstd`, `libchdr`) and native Windows APIs (`Win32`, `WASAPI`, `XAudio2`, `D3D12`, `Vulkan-Loader`).',
    '- **Dependency candidates:** `Xbyak`/`AsmJit`, `VMA`, `DirectX-Headers`, `SPIRV-Tools`, `cubeb`, `zstd`, and `libchdr` are candidates, not pre-cleared dependencies. Audit pinned versions, per-file and transitive licenses, notices, and link/distribution obligations before adoption.')],
"05": [(
    '`SoftwareFramePresenter` (zero-copy staging texture upload so any console\'s **CPU software renderer** presents cleanly through the exact same `HWND` swapchain!)',
    '`SoftwareFramePresenter` (CPU-owned frame format/pitch/dimensions/lifetime contract; independent CPU presentation path, with optional GPU upload acceleration)')],
"06": [(
    '> **Profile Loading Rule:** *Only the selected console profile DLL is loaded into memory during an emulation session. Other profile DLLs remain installed but unloaded.*',
    '> **Profile Loading Rule (Phase 2.2):** *`NitroHostRuntime.dll` is loaded once per process. Profile DLLs are loaded on demand; same-profile sessions share a module, different profiles may coexist, and each profile is unloaded only after its final session and all callers/readers have quiesced.*')],
"07": [(
    '   - *Only the selected console profile DLL is loaded into memory during an emulation session. Other profile DLLs remain installed but unloaded.*\n   - C# loads `NitroCore.<Console>.dll` via `NativeLibrary.Load()`, binds function pointers once, creates a `NitroSessionHandle`, and calls `NativeLibrary.Free()` after `Nitro_DestroySession()` completes.',
    '   - C# loads `NitroHostRuntime.dll` once, calls `Nitro_Initialize`, and resolves the public exports from that runtime.\n   - The runtime loads profile DLLs on demand; same-profile sessions share one module with separate contexts, while different profile modules may coexist. The runtime unloads each profile only after its final session and all calls/readers have quiesced. C# calls `Nitro_Shutdown` before `NativeLibrary.Free` on the runtime.')],
"08": [(
    '1. **Spike 1 — Original Xbox CPU Execution Benchmark:** Build a minimal Cromwell BIOS + `nxdk` harness comparing **Windows `WHPX`** (measuring VM-exit rates on `PFIFO`/PIT/SMBus and `0xFFFFFFF0` big-real-mode reset) vs. a prototype **x86-32 JIT** before selecting `Nitro.Xbox`\'s default CPU backend.',
    '1. **Spike 1 — Original Xbox CPU Execution Benchmark:** Build a minimal legal Cromwell/homebrew harness comparing the **x86 interpreter**, prototype **x86-32-to-x86-64 JIT**, **WHPX**, and **MSHV** on the same guest workload. Record VM-exit/MMIO/PIO rates for `PFIFO`/PIT/SMBus, reset-vector and big-real-mode correctness, determinism, save-state behavior, host prerequisites, and frame-time distributions before selecting a default.')],
"09": [
    ('## 3. Summary of Validated Design Decisions', '## 3. Architecture Decisions Under Validation'),
    ('    subgraph PROFILES["8 Independent Console Hardware Profiles (Only 1 Loaded in Memory per Session)"]', '    subgraph PROFILES["Independent Console Profile Plugins (Loaded On Demand; Multiple May Coexist)"]'),
    ('**Status:** Architectural baseline, pending Phase 2.1 integration sign-off and M1–M3 validation. Not yet a frozen production specification.', '**Status:** Phase 2.1 baseline integrated; Phase 2.2 owner-ratified architecture decisions recorded. Implementation and M1–M10 validation remain pending; not a frozen production specification.')],
}

for key in ADDENDA:
    # Keep raw addenda readable in the script while writing normal Markdown newlines.
    ADDENDA[key] = ADDENDA[key].replace("\\n", "\n")


def git(root: Path, *args: str, check: bool = True) -> str:
    p = subprocess.run(["git", *args], cwd=root, text=True, capture_output=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed:\n{p.stdout}{p.stderr}")
    return p.stdout.strip()


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--allow-non-main", action="store_true",
                    help="allow starting from a non-main branch at the exact base commit")
    args = ap.parse_args()
    root = Path(args.repo_root).resolve()
    if not (root / ".git").exists() and not git(root, "rev-parse", "--is-inside-work-tree", check=False) == "true":
        print("ERROR: RepoRoot is not a Git worktree.", file=sys.stderr); return 2
    head = git(root, "rev-parse", "HEAD")
    if head != BASE_COMMIT:
        print(f"ERROR: Expected base commit {BASE_COMMIT}, found {head}. Fetch/pull the verified main snapshot or reconcile changes first.", file=sys.stderr); return 3
    branch_now = git(root, "branch", "--show-current")
    if branch_now != "main" and not args.allow_non_main:
        print(f"ERROR: Expected to start from local main, found branch '{branch_now}'. Use --allow-non-main only after confirming this branch is the approved base.", file=sys.stderr); return 4
    if git(root, "status", "--porcelain"):
        print("ERROR: Working tree is not clean. Commit/stash your changes before applying this integration.", file=sys.stderr); return 5
    if git(root, "branch", "--list", BRANCH):
        print(f"ERROR: Branch '{BRANCH}' already exists. Inspect it; this script will not overwrite it.", file=sys.stderr); return 6

    for rel in list(DOCS.values()) + [
        "nitro_console_phase2_2_readiness_pack/PHASE2_2_PROPOSED_DECISION_LOG.md",
    ]:
        if not (root / rel).is_file():
            print(f"ERROR: Required baseline file missing: {rel}", file=sys.stderr); return 7

    # Keep an exact, timestamped backup outside the repository.
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = Path.home() / "AppData" / "Local" / "Temp" / f"NitroConsole_Phase2_2_backup_{stamp}.zip"
    backup.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(backup, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in list(DOCS.values()) + ["nitro_console_phase2_2_readiness_pack/PHASE2_2_PROPOSED_DECISION_LOG.md"]:
            z.write(root / rel, rel)

    git(root, "switch", "-c", BRANCH)
    changed = []
    warnings = []
    for key, rel in DOCS.items():
        path = root / rel
        content = path.read_text(encoding="utf-8")
        before = content
        for old, new in REPLACEMENTS.get(key, []):
            if old in content:
                content = content.replace(old, new, 1)
            else:
                warnings.append(f"Expected wording not found in {rel}: {old[:100]!r}")
        marker = f"## Phase 2.2 Ratified —"
        if marker not in content:
            content = content.rstrip() + ADDENDA[key]
        if content != before:
            write_text(path, content)
            changed.append(rel)

    # Preserve the proposal record; add a separate ratified record.
    proposal_path = root / "nitro_console_phase2_2_readiness_pack/PHASE2_2_PROPOSED_DECISION_LOG.md"
    proposal = proposal_path.read_text(encoding="utf-8")
    if "Status:** Proposed decisions for owner review" not in proposal:
        warnings.append("Proposal log does not have the expected proposed-status line; it was left untouched.")
    ratified_log = Path(__file__).with_name("PHASE2_2_RATIFIED_DECISION_LOG.md").read_text(encoding="utf-8")
    write_text(root / "nitro_console_phase2_2_readiness_pack/PHASE2_2_RATIFIED_DECISION_LOG.md", ratified_log)
    write_text(root / "native/include/nitro/nitro_core_abi.h",
               (Path(__file__).resolve().parent / "include" / "nitro" / "nitro_core_abi.h").read_text(encoding="utf-8"))
    write_text(root / "native/include/nitro/nitro_profile_api.h",
               (Path(__file__).resolve().parent / "include" / "nitro" / "nitro_profile_api.h").read_text(encoding="utf-8"))
    write_text(root / "NitroConsole_Phase2_Validation/NitroConsole_TestManifest.md",
               (Path(__file__).resolve().parent / "NitroConsole_TestManifest.md").read_text(encoding="utf-8"))
    changed.extend([
        "nitro_console_phase2_2_readiness_pack/PHASE2_2_RATIFIED_DECISION_LOG.md",
        "native/include/nitro/nitro_core_abi.h",
        "native/include/nitro/nitro_profile_api.h",
        "NitroConsole_Phase2_Validation/NitroConsole_TestManifest.md",
    ])

    # A lightweight integration note ties source-of-truth files together.
    integration_note = """# Phase 2.2 Ratified Integration Notes\n\n- Owner-approved decisions: `nitro_console_phase2_2_readiness_pack/PHASE2_2_RATIFIED_DECISION_LOG.md`.\n- Public host ABI: `native/include/nitro/nitro_core_abi.h` (exports owned by `NitroHostRuntime.dll`).\n- Internal profile ABI: `native/include/nitro/nitro_profile_api.h` (`NitroProfile_QueryApi` only).\n- Fixture ledger: `NitroConsole_Phase2_Validation/NitroConsole_TestManifest.md`.\n- Decision 8 is deferred until M4. The minimum supported Windows release must be selected before M4 memory API implementation.\n- This branch contains documentation/contracts only. No M1–M10 milestone is marked passed, and no emulator profile implementation is claimed.\n""".replace("\\n", "\n")
    write_text(root / "nitro_console_phase2_2_readiness_pack/PHASE2_2_RATIFIED_INTEGRATION_NOTES.md", integration_note)
    changed.append("nitro_console_phase2_2_readiness_pack/PHASE2_2_RATIFIED_INTEGRATION_NOTES.md")

    diff_check = subprocess.run(["git", "diff", "--check"], cwd=root, text=True, capture_output=True)
    if diff_check.returncode != 0:
        print("WARNING: git diff --check reported issues:\n" + diff_check.stdout + diff_check.stderr)
    print("Created branch:", BRANCH)
    print("Backup:", backup)
    print("Changed/added files:")
    for item in changed: print("  -", item)
    if warnings:
        print("\nReview these non-fatal wording warnings:")
        for item in warnings: print("  -", item)
    print("\nNo commit or push was performed. Review with: git diff --check; git diff; git status")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(99)
