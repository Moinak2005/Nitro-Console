# 12 — License, Legal & Code Reuse Audit (PPSSPP)

**Audited Repository:** `https://github.com/hrydgard/ppsspp.git`
**Audited Commit:** `50d1ddced94712bf6d2819c9be2a027bdb86a6c2` (`2026-12-19`)

---

## 1. Repository License Classification

- **Primary License (Verified in `LICENSE.TXT` and source headers):** **GNU General Public License, version 2.0 or later (`GPL-2.0-or-later`)**, alongside the BSD-3-Clause-compatible **PSPSDK copyright notice** (for PSP SDK defines/constants/headers).
- **Permissive Component Exception (Verified in `Common/GPU/thin3d.h`):** `Common/GPU/thin3d.*` carries an explicit **MIT license** header (`MIT licensed, by Henrik Rydgård 2014`).
- **Copyleft Impact for Nitro Console:**
  - All `Core/`, `GPU/`, `Core/MIPS/`, and `Core/HLE/` source code is **`GPL-2.0-or-later`** (strong copyleft). **Zero GPL-licensed PPSSPP code may be copied or adapted into Nitro Console.**
  - All `Nitro.PSP` emulation components must be **independently engineered (clean-room)** from public MIPS32R2 documentation, community PSP hardware specifications (e.g., open PSPSDK documentation), and the architectural principles extracted in this REA.
  - Because `Common/GPU/thin3d.h` is MIT-licensed, its standalone design ideas (or even MIT-licensed code if copyright notices are preserved and decoupled from GPL dependencies) are legally permissive—though Nitro Console is already designing its own unified `Nitro.Gfx` Vulkan/D3D12 RHI.

---

## 2. Architectural Ideas vs. Copyrighted Implementation

| Permitted (Unprotectable Ideas / Public Specs) | Prohibited (Protected GPL-2.0+ Code) |
| :--- | :--- |
| Two-stage Linear IR JIT separating ISA quirks from x64 codegen | Copying `Core/MIPS/IR/*` or `Core/MIPS/x86/X64IRJit.*` |
| Flat `blockShadow` masked PC-to-block lookup table pattern | Copying `Core/MemMap.*` or `Core/HLE/ReplaceTables.*` |
| Dynamic JIT vertex-format unpacker pattern | Copying `GPU/Common/VertexDecoder*` |
| Bitfield `ShaderId` fixed-function shader generator pattern | Copying `VertexShaderGenerator.*` / `FragmentShaderGenerator.*` |
| Zero-BIOS NID-linked HLE kernel & fractional `usToCycles` timing | Copying `Core/HLE/*`, `Core/CoreTiming.*`, or `Core/HW/SasAudio.*` |

---

## 3. Third-Party Ecosystem Audit (`ext/` Directory)

| Upstream Library (Verified in `ext/`) | Typical Upstream License | Nitro Console Compatibility |
| :--- | :--- | :--- |
| **glslang** / **SPIRV-Cross** | BSD-3-Clause / Apache-2.0 | **Compatible** (ideal for `Nitro.Gfx` shader translation) |
| **vma** (Vulkan Memory Allocator) | MIT | **Compatible** (ideal for Vulkan backend) |
| **libchdr** | BSD-3-Clause | **Compatible** (shared CHD disc reader for PS1, PS2, PSP) |
| **zstd** / **zlib** / **libdeflate** / **snappy** | BSD-3-Clause / Zlib / MIT | **Compatible** (CSO/ZSO/save-state compression) |
| **xxhash** / **cityhash** / **rapidjson** / **pugixml** / **stb** | BSD-2 / MIT / Public Domain | **Compatible** |
| **FFmpeg** (`ext/ffmpeg`) | LGPL-2.1+ / GPL-2.0+ (build-dependent) | **Caution** — dynamic LGPL build only (no GPL codecs) or Windows Media Foundation for H.264 |
| **libkirk** (`ext/libkirk`) | GPL-2.0+ / crypto routines | **Do NOT copy** — never bundle proprietary PSP DRM keys or bypass active DRM |
| **xbrz** (`ext/xbrz`) | GPL-3.0 | **Incompatible** with non-GPL proprietary builds — write independent MIT/clean-room scaling shaders |

---

## 4. DRM & Firmware Compliance

- **Zero Proprietary Firmware Required:** Because PSP commercial games run cleanly on a 100% HLE kernel, `Nitro.PSP` requires **no Sony BIOS or firmware dump** to boot titles.
- **No Key Bundling or DRM Circumvention:** Nitro Console must never ship proprietary decryption keys (`libkirk` keys) or bypass active DRM—only loading legally user-dumped, decrypted/homebrew PSP media.
