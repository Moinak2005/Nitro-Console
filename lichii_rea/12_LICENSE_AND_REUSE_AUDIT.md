# 12 — License, Legal & Code Reuse Audit (Lichii + 8-Repo Summary)

**Audited Repository:** `https://github.com/zortos293/Lichii.git`
**Audited Commit:** `2dada099e81b03c0686a6c0da1da1135a43d3d1b` (`2026-12-19`)

---

## 1. Repository License Classification

- **Primary License (Verified in `LICENSE.txt` and SPDX headers):** **GNU General Public License, Version 3 (`GPL-3.0-or-later`)**, with legacy yuzu/Eden files carrying `GPL-2.0-or-later` / `GPL-3.0-or-later` SPDX headers and bundled/third-party licenses cataloged in `LICENSES/`.
- **Copyleft Impact:** `GPL-3.0-or-later` is a **strong copyleft** license. **ZERO Lichii / yuzu / Eden GPL source code (`src/core/`, `src/video_core/`, `src/shader_recompiler/`, `src/audio_core/`) may be copied or adapted into Nitro Console.**
- **Permissive Upstream Note (`Dynarmic` & `externals/`):**
  - Upstream **Dynarmic** (ARMv8 JIT library) is independently licensed under **`0BSD`** (permissive), and upstream libraries like `FidelityFX-FSR`/`FidelityFX-SDK` (MIT), `libopus` (BSD-3-Clause), `cubeb` (ISC), `zstd` (BSD-3-Clause), `lz4` (BSD-2-Clause), and `VulkanMemoryAllocator` (MIT) are permissive—always obtain them directly from their clean upstream repositories with full license/notice compliance rather than copying GPL-wrapped forks.
  - Avoid GPL/LGPL-entangled builds of `FFmpeg` (use Windows Media Foundation / dynamic LGPL only if needed).

---

## 2. DRM, Keys & Firmware Compliance

- **Zero Bundled Keys or Firmware:** Nitro Console must **never** bundle Nintendo Switch cryptographic keys (`prod.keys`, `title.keys`), decrypt protected titles without user-owned keys, circumvent active DRM/TPM, or ship copyrighted Horizon OS firmware/fonts.
- **Legitimate User-Supplied Workflow:** Support open-source `libnx` homebrew (`NRO`/`NSO`) out of the box, and require users to legitimately supply their own dumped console keys and firmware archives for their own legally dumped titles.

---

## 3. Master 8-Repository License Matrix

| # | Emulator | Target Console | Verified License | Code Reuse Policy for Nitro Console |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **DuckStation** | PlayStation 1 | `CC-BY-NC-ND-4.0` + `PolyForm-Strict-1.0.0` | **Strict Clean-Room** (Zero code reuse) |
| 2 | **PCSX2** | PlayStation 2 | `GPL-3.0-or-later` | **Strict Clean-Room** (Zero code reuse) |
| 3 | **RPCS3** | PlayStation 3 | `GPL-2.0` | **Strict Clean-Room** (Zero code reuse) |
| 4 | **PPSSPP** | PlayStation Portable | `GPL-2.0-or-later` (`thin3d` MIT) | **Strict Clean-Room** (Zero GPL code reuse) |
| 5 | **Dolphin** | GameCube / Wii | `GPL-2.0-or-later` (GPL-3.0 aggregate) | **Strict Clean-Room** (Zero code reuse) |
| 6 | **xemu** | Original Xbox | `GPL-2.0` (QEMU; mixed `LGPL-2.0+`) | **Strict Clean-Room** (Use Windows `WHPX` API) |
| 7 | **Xenia** | Xbox 360 | **`BSD-3-Clause`** (Permissive) | **Independent Preferred** (Permissive w/ attribution; audit `third_party/`) |
| 8 | **Lichii** | Nintendo Switch | `GPL-3.0-or-later` | **Strict Clean-Room** (Zero GPL code reuse; upstream `0BSD` Dynarmic permissive) |
