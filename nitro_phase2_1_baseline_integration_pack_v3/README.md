# Nitro Console — Phase 2.1 Baseline Integration Pack

This pack prepares the nine Phase 2 baseline documents for integration of the corrected Phase 2.1 engineering review.

## Why this is a local apply pack

The repository was readable through the connected GitHub integration, but write operations were rejected with HTTP 403 (`Resource not accessible by integration`) for both branch creation and file updates. No baseline file has been changed on GitHub by this pack.

## Included

- `apply_phase2_1_baseline_integration.py` — conservative, idempotent local integration helper.
- `BASELINE_INTEGRATION_GUIDE.md` — scope, decisions, validation checklist.

## How to use on Windows

1. Clone or open your existing `Nitro-Console` repository.
2. Copy `apply_phase2_1_baseline_integration.py` into the repository root (the folder containing `.git`).
3. Open PowerShell in that root folder.
4. Preview the changes first:

   ```powershell
   py .\apply_phase2_1_baseline_integration.py --root . 
   ```

5. Inspect the displayed diff. To apply after reviewing:

   ```powershell
   py .\apply_phase2_1_baseline_integration.py --root . --apply
   ```

6. Review the generated changes:

   ```powershell
   git diff --check
   git diff -- NitroConsole_Phase2_Validation
   ```

7. Commit and push only after reviewing the diff:

   ```powershell
   git add NitroConsole_Phase2_Validation
   git commit -m "docs: integrate Phase 2.1 architecture corrections"
   git push
   ```

The script creates a timestamped backup directory inside `NitroConsole_Phase2_Validation` before changing any files. It does not commit or push.

## Important

- This is a documentation integration, not implementation of `NitroCore`.
- The full C ABI implementation should be proved in M1 before console hardware work.
- M1–M3 are gates. Do not treat the nine documents as a frozen production specification until those gates pass.
- The corrected review's independent source audit verifies cited paths/symbols at pinned commits; it is not a re-run of the REA engine.
