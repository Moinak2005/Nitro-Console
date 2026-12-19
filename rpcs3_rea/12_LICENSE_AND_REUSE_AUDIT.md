# 12 — License, Legal & Code Reuse Audit (RPCS3)

**Audited Repository:** `https://github.com/RPCS3/rpcs3.git`
**Audited Commit:** `ffbb3493f8d33e1fbabec40182d5292a3cdc69ef` (`2026-12-19`)

---

## 1. Repository License Classification

- **Primary License (Verified in root `LICENSE`):** **GNU General Public License Version 2, June 1991 (`GPL-2.0`)**.
- **Copyleft Impact:** `GPL-2.0` is a **strong copyleft** license. Linking or copying RPCS3 source code into Nitro Console would require releasing the entire combined work under `GPL-2.0`, and it is also incompatible with `GPL-3.0`-only code unless explicitly dual-licensed (`GPL-2.0-or-later`).
- **Policy for Nitro Console:** **ZERO RPCS3 source code, headers, tables, or shader decompiler code may be copied or adapted into Nitro Console.** All Nitro Console PS3 components (`Nitro.PS3`) must be **clean-room, independently engineered** from public hardware documentation (IBM Cell Broadband Engine Architecture, PowerPC ISA v2.02, Cell SPU ISA, NV40/G70 open documentation) and the high-level architectural principles extracted in this REA.

---

## 2. Architectural Ideas vs. Copyrighted Implementation

| Permitted (Unprotectable Ideas / Public Specs) | Prohibited (Protected Code / Assets) |
| :--- | :--- |
| Multi-view Guest+Sudo virtual memory aliasing pattern | Copying `rpcs3/Emu/Memory/vm.*` or `vm_reservation.h` |
| 128-byte atomic version-counter reservation table design | Copying RPCS3's `PPUTranslator`, `SPULLVMRecompiler`, or `SPUASMJITRecompiler` |
| Two-tier LLVM AOT + FastJIT compilation strategy | Copying `VertexProgramDecompiler` / `FragmentProgramDecompiler` / `ShaderInterpreter` |
| Async PSO compilation + Uber-Shader fallback concept | Copying RPCS3's Lv2 syscall handlers (`rpcs3/Emu/Cell/lv2/*`) or HLE modules (`Cell/Modules/*`) |
| Concept of user-supplied `PS3UPDAT.PUP` firmware loading | Extracting, bundling, or redistributing Sony `.sprx` firmware or encryption keys |

---

## 3. Third-Party Ecosystem Audit (`3rdparty/` Submodules)

*Note: Because the repository was inspected via a non-recursive shallow clone (`--depth 1`), individual `3rdparty/` submodule directories were unpopulated in the working tree; upstream licenses below reflect the well-known upstream licenses of the referenced libraries and must be verified at the exact pinned commit before any direct upstream adoption in Nitro Console.*

| Upstream Library (Referenced in `3rdparty/`) | Typical Upstream License | Nitro Console Compatibility |
| :--- | :--- | :--- |
| **LLVM** | Apache-2.0 with LLVM Exception | **Compatible** (ideal for `Nitro.Jit.Llvm` AOT/JIT) |
| **asmjit** | Zlib | **Compatible** (ideal for fast x64 JIT alongside Xbyak) |
| **glslang** | BSD-3-Clause / Apache-2.0 | **Compatible** (GLSL → SPIR-V compilation) |
| **GPUOpen (VMA / FSR)** | MIT | **Compatible** (Vulkan memory allocation & upscaling) |
| **cubeb** | ISC | **Compatible** (cross-platform audio backend) |
| **zstd** | BSD-3-Clause / GPL-2.0 dual | **Compatible** (under BSD-3-Clause for cache compression) |
| **zlib** | Zlib | **Compatible** |
| **yaml-cpp** / **unordered_dense** / **stblib** | MIT / Public Domain | **Compatible** |
| **FAudio** | Zlib | **Compatible** |
| **FFmpeg** | LGPL-2.1+ / GPL-2.0+ (build-dependent) | **Caution** — dynamic LGPL linking only (disable GPL codecs) or avoid |
| **SoundTouch** | LGPL-2.1 | **Caution** — dynamic LGPL linking required or use MIT/BSD resampler |

---

## 4. DRM, Firmware & Anti-Circumvention Compliance

- **No Key Bundling or DRM Bypass:** Nitro Console must **never** bundle PlayStation 3 cryptographic keys (`rpcs3/Crypto/key_vault`-style material), bypass active DRM/access controls, or redistribute Sony's `PS3UPDAT.PUP` or `.sprx` files.
- **Legitimate User-Supplied Workflow:** Nitro Console should expose a clean firmware-import interface where the user supplies their own legally obtained official `PS3UPDAT.PUP` and legally dumped, decrypted/user-owned title media, strictly matching standard legal emulation practice.
