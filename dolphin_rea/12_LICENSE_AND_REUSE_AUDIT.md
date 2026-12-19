# 12 — License, Legal & Code Reuse Audit (Dolphin)

**Audited Repository:** `https://github.com/dolphin-emu/dolphin.git`
**Audited Commit:** `2a1bcd932f370a4f315ea4599426a4bc6c4a5661` (`2026-12-19`)

---

## 1. Repository License Classification

- **Primary License (Verified in `COPYING` and `LICENSES/`):** **GNU General Public License, version 2.0 or later (`GPL-2.0-or-later`)**, with `COPYING` explicitly noting that in aggregate the repository is compatible with **`GPL-3.0`** and uses per-file SPDX tags (`BSD-3-Clause`, `CC0-1.0`, `GPL-2.0-or-later`, `MIT`).
- **Copyleft Impact for Nitro Console:**
  - Dolphin's emulator core (`Source/Core/Core/`, `VideoCommon/`, `VideoBackends/`, `DiscIO/`, `AudioCommon/`) is **`GPL-2.0-or-later`** strong copyleft.
  - **Policy for Nitro Console:** **ZERO Dolphin GPL source code, JIT emitters, shader generators, DSP microcode HLEs, or IOS handlers may be copied or adapted into Nitro Console.**
  - All `Nitro.GCWii` components must be **independently engineered (clean-room)** from public IBM PowerPC 750CL documentation, open community GameCube/Wii hardware documentation (e.g., YAGCD / Wiibrew), and the high-level architectural patterns extracted in this REA.

---

## 2. Architectural Ideas vs. Copyrighted Implementation

| Permitted (Unprotectable Ideas / Public Specs) | Prohibited (Protected GPL-2.0+ Code) |
| :--- | :--- |
| Zero-singleton `ConsoleSession&` dependency-injection pattern | Copying `Core::System` or `Source/Core/Core/*` |
| Dual Physical + BAT-Mirrored Logical 4 GB virtual arena | Copying `Source/Core/Core/HW/Memmap.*` or `MMU.*` |
| VEH Fastmem JIT backpatching concept | Copying `Core/MemTools.*` or `PowerPC/Jit64/*` |
| Hybrid UberShader + `AsyncShaderCompiler` pattern | Copying `UberShader*`, `PixelShaderGen.*`, or `AsyncShaderCompiler.*` |
| Dual-Core FIFO sync barrier (`SyncGPUReason`) & HLE IOS IPC design | Copying `VideoCommon/Fifo.*`, `Core/IOS/*`, or `Core/HW/DSPHLE/*` |

---

## 3. Third-Party Ecosystem Audit (`Externals/` Directory)

| Upstream Library (Verified in `Externals/`) | Typical Upstream License | Nitro Console Compatibility |
| :--- | :--- | :--- |
| **VulkanMemoryAllocator (VMA)** | MIT | **Compatible** |
| **glslang** / **spirv_cross** | BSD-3-Clause / Apache-2.0 | **Compatible** |
| **cubeb** | ISC | **Compatible** |
| **fmt** / **imgui** / **picojson** / **pugixml** | MIT | **Compatible** |
| **lz4** / **libspng** / **bzip2** / **minizip-ng** | BSD-2 / BSD-3 / Zlib | **Compatible** |
| **mbedtls** | Apache-2.0 | **Compatible** (general crypto primitives, never shipping console keys) |
| **hidapi** | BSD-3 / HIDAPI | **Compatible** (controller/Wiimote HID) |
| **FFmpeg-bin** / **FreeSurround** / **LZO** / **libusb** | LGPL-2.1+ / GPL-2.0+ | **Caution** — LGPL requires dynamic linking; **LZO / GPL-only** components are incompatible with non-GPL builds |
| **mGBA** | MPL-2.0 | **Compatible** only as unmodified/file-level MPL-2.0 module with source availability |

---

## 4. DRM, IPL & Wii NAND Compliance

- **Zero Proprietary IPL or Wii Keys:** Nitro Console must **never** bundle GameCube IPL ROMs, Wii common keys, or copyrighted Nintendo IOS/NAND files.
- **Legitimate User-Supplied Workflow:** Like Dolphin, `Nitro.GCWii` should boot commercial games cleanly via HLE BS2 / HLE IOS, while allowing users to optionally import their own legally dumped GameCube IPL or Wii NAND backup if they want the original system menus/fonts.
