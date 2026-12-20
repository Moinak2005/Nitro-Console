# Nitro Console — Phase 2.2 Ratified Correction Pack

This pack converts the owner-approved Phase 2.2 decisions into a guarded, reviewable local correction pass for the existing nine Phase 2 documents. It preserves the existing C# UI/library/console-selector architecture.

## Ratified scope

- Decisions **1–7 and 9–10 are ratified**.
- Decision **8 is deferred until M4**. The v1 minimum Windows release must be selected before M4 memory-API implementation.
- `NitroHostRuntime.dll` is the one process-lifetime runtime owner and the only DLL exporting the public host C ABI.
- `NitroCore` is the shared native C++20 service framework hosted by that runtime.
- Console profile DLLs are plugins. Same-profile sessions share one loaded module but have independent session contexts; different profiles may be loaded concurrently.
- The internal profile boundary is a separate versioned C ABI function table (`NitroProfileApiV1`).
- CPU-only software frame production and presentation are mandatory for M6; GPU upload/Vulkan/D3D12 are optional paths.

## Apply the correction pass

1. Extract this pack to a folder **outside** the repository.
2. In PowerShell, move to your local `Nitro-Console` repository root and confirm the worktree is clean:

   ```powershell
   git status --short
   git checkout main
   git pull --ff-only origin main
   git rev-parse HEAD
   ```

   The script expects base commit `c8afc688090b44a49639608a7de07d53a44af721`. Stop if your `main` is at a different commit; do not force it back.

3. Run the wrapper using the path where you extracted this pack:

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
   & "C:\path\to\nitro_console_phase2_2_ratified_pack\apply_phase2_2_ratified.ps1" -RepoRoot "C:\path\to\Nitro-Console"
   ```

4. The script refuses a dirty worktree or an existing target branch, creates `phase2-2-ratified-architecture`, backs up the nine baseline documents and proposal log under the current user's `AppData\Local\Temp`, applies guarded wording edits plus authoritative addenda, and leaves all changes uncommitted. It never pushes or modifies `main`.
5. Review the output:

   ```powershell
   git diff --check
   git status --short
   git diff
   ```

   Review the complete diff before committing and pushing the new branch yourself.

## Files in this pack

- `PHASE2_2_RATIFIED_DECISION_LOG.md` — owner-ratified decisions and M1–M10 acceptance gates.
- `include/nitro/nitro_core_abi.h` — canonical public C ABI v1 header for `NitroHostRuntime.dll`.
- `include/nitro/nitro_profile_api.h` — internal versioned profile function-table ABI.
- `NitroConsole_TestManifest.md` — fixture provenance and expected-output register.
- `apply_phase2_2_ratified.py` — guarded local integration implementation.
- `apply_phase2_2_ratified.ps1` — PowerShell wrapper.

## Validation boundary

The script was exercised on a temporary fixture repository using the same expected wording and file layout. Both headers also passed compile-only C and C++ smoke checks with `clang-cl` targeting Windows x64. This is **not** an MSVC build, .NET interop test, DLL export test, runtime test, or M1 pass. No GitHub files were changed by preparing this pack, and no commit/push is performed by the script.
