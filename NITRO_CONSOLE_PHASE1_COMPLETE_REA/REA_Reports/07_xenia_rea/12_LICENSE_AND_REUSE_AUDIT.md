# 12 — License, Legal & Code Reuse Audit (Xenia)

**Audited Repository:** `https://github.com/xenia-project/xenia.git`
**Audited Commit:** `95a5c3ee250f80c3b9d139658649d9ffb6db3eec` (`2026-02-18`)

---

## 1. Repository License Classification

- **Primary License (Verified in root `LICENSE`):** **BSD 3-Clause License** (`Copyright (c) 2015, Ben Vanik. All rights reserved.`).
- **Legal Significance:** Unlike DuckStation (`CC-BY-NC-ND-4.0` / `PolyForm-Strict`), PCSX2 (`GPL-3.0+`), RPCS3 (`GPL-2.0`), PPSSPP (`GPL-2.0+`), Dolphin (`GPL-2.0+`), and xemu (`GPL-2.0`), **Xenia is permissively licensed (`BSD-3-Clause`)**!
- **Reuse Conditions (if any BSD-3-Clause components were ever referenced or adapted):**
  1. Preserve the full copyright notice, list of conditions, and disclaimer in source and binary distributions.
  2. Do not use Ben Vanik's or the project's name to endorse derived products without written permission.
  3. **Audit individual `third_party/` dependencies separately**—BSD-3-Clause covers Xenia's own code (`src/xenia/`), NOT copyleft third-party libraries like `FFmpeg` or `binutils`.
- **Recommended Strategy for Nitro Console:** Continue building Nitro Console's Universal Framework and `Nitro.Xbox360` **independently** so the entire codebase maintains uniform C++20 abstractions, naming, and zero external coupling—while knowing that studying or selectively adapting permissive BSD-3-Clause utilities (e.g., reference test harnesses or register tables, with full BSD-3 attribution) carries no copyleft contamination risk.

---

## 2. Third-Party Ecosystem Audit (`third_party/` Directory)

| Upstream Library (Verified in `third_party/`) | Typical Upstream License | Nitro Console Compatibility |
| :--- | :--- | :--- |
| **DirectX-Headers** / **FidelityFX-CAS & FSR** | MIT | **Compatible** |
| **DirectXShaderCompiler (DXC)** | NCSA / Apache-2.0 w/ LLVM Exception | **Compatible** |
| **Vulkan-Headers** / **VulkanMemoryAllocator** / **SPIRV-Tools** | Apache-2.0 / MIT | **Compatible** |
| **glslang** / **capstone** / **fmt** / **cxxopts** / **cpptoml** / **SDL2** | BSD / MIT / Zlib | **Compatible** |
| **FFmpeg** (`third_party/FFmpeg`) | LGPL-2.1+ / GPL-2.0+ (build-dependent) | **Caution** — dynamic LGPL build only (disable GPL codecs) for XMA1/XMA2 decoding |
| **binutils** (`third_party/binutils*`) | GPL-3.0 | **Incompatible** with non-GPL builds (used only for optional disassembler tools) |

---

## 3. Firmware, Keys & DRM Compliance

- **Zero Proprietary Firmware Required:** Xenia proves that commercial Xbox 360 titles boot cleanly via a 100% HLE `xboxkrnl` + `xam` kernel with **zero Microsoft BIOS, hypervisor, or NAND dumps**.
- **No DRM Circumvention:** Nitro Console must never bundle Xbox 360 retail cryptographic keys or bypass live Xbox Live DRM; it should only load legitimately user-dumped, decrypted/standard `.xex`, `.iso`, and `STFS` packages.
