# 12 — Software License & Code Reuse Audit (DuckStation)

**Audited Repository:** `https://github.com/stenzek/duckstation.git`  
**Audited Commit:** `db9e9802afde5bc69f81d604e4974e4b25055d81`  
**Audit Method:** Direct inspection of root `LICENSE`, SPDX headers across all 669 C/C++/ASM source files in `src/`, and `data/resources/thirdparty.html`.

---

## 1. Executive Legal Conclusion

**ZERO source code from DuckStation's `src/` tree may be copied, ported, or adapted into Nitro Console.**

DuckStation is **NOT** open-source under a permissive or standard copyleft license. Its root `LICENSE` file explicitly states that it is distributed under **two highly restrictive source-available licenses**:
1. **CC-BY-NC-ND-4.0** (Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International) — prohibits commercial use AND prohibits distributing adapted/derivative works.
2. **PolyForm-Strict-1.0.0** — prohibits distribution, modification, and creating derivative works entirely without separate copyright-holder authorization.

Consequently, DuckStation must be treated **strictly as an architectural research reference**. Nitro Console's PlayStation 1 hardware implementation must be written **100% clean-room** from documented PS1 hardware specifications (e.g., `psx-spx` / Nocash hardware documentation, MIPS R3000A ISA manuals, and hardware test ROMs).

---

## 2. Automated SPDX Audit of DuckStation `src/`

| SPDX License Identifier | File Count in `src/` | Key Subsystems Covered | Reuse Status for Nitro Console |
| :--- | :---: | :--- | :--- |
| **`CC-BY-NC-ND-4.0`** | **618** | Nearly all of `src/core/` (System, CPU core, Bus, DMA, GPU, SPU, CD-ROM, MDEC, Timers, Interrupts, GTE, PGXP, BIOS, PAD), `src/util/` (GPUDevice, D3D12/Vulkan/OpenGL/Metal, Audio, CDImage), `src/common/`, `src/duckstation-qt/` | **INCOMPATIBLE / DO NOT COPY.** No derivatives; non-commercial only. |
| **`PolyForm-Strict-1.0.0`** | **28** | **Entire JIT Recompiler** (`src/core/cpu_recompiler.{h,cpp}`, `cpu_recompiler_{x64,arm64,arm32,riscv64}.{h,cpp}`), `src/util/audio_matrix_decoder.{h,cpp}`, `src/duckstation-disctool/*`, `src/core-tests/{cpu_random_tests,gpu_hw_texture_cache_tests,muldiv_timing_tests}.cpp` | **STRICTLY PROHIBITED / DO NOT COPY OR DISTRIBUTE.** |
| **`Apache-2.0 WITH LLVM-exception`** | **2** | `src/common/thirdparty/SmallVector.{h,cpp}` (LLVM) | Permissive (obtain directly from upstream LLVM if needed, not via DuckStation). |
| **`CC0-1.0`** | **1** | `src/common/xorshift_prng.h` | Public domain dedication (trivial PRNG; easy to write independently). |
| **`LicenseRef-Qt-Commercial OR BSD-3-Clause`** | **2** | `src/duckstation-qt/flowlayout.{h,cpp}` | Irrelevant to Nitro Console (UI is not being redesigned). |
| **`NO_SPDX`** | **18** | Mostly `src/common/thirdparty/*` (`FollyFunction.h`, `StackWalker`, `aes`, `usb_key_code_data`), `src/core/mips_encoder.h` (from PCSX-Redux), and Windows `resource.h` files | Treat as restricted unless upstream license is independently verified; do not copy from DuckStation. |

---

## 3. Third-Party Dependencies Audit (`dep/` & `data/resources/thirdparty.html`)

While DuckStation's own source code is off-limits, several **independent upstream third-party libraries** used by DuckStation have permissive open-source licenses and are excellent candidates for Nitro Console to adopt **directly from their official upstream repositories** (preserving their required copyright notices and licenses):

| Library (Upstream) | Typical License | Role in Emulation | Recommended for Nitro Console? |
| :--- | :--- | :--- | :--- |
| **Xbyak** (`herumi/xbyak`) | BSD-3-Clause | x86-64 JIT assembler | **Yes** — ideal for Nitro's Windows x64 JIT emitter. |
| **D3D12 Memory Allocator (`D3D12MA`)** | MIT | DirectX 12 GPU memory allocator | **Yes** — ideal for `Nitro::Gfx::D3D12Device`. |
| **libchdr** (`rtissera/libchdr`) | BSD-3-Clause | Compressed Hunks of Data (`.chd`) disc reader | **Yes** — ideal for `Nitro::Media::OpticalDiscImage`. |
| **Shaderc / glslang / SPIRV-Cross / SPIRV-Tools** | Apache-2.0 / BSD | Runtime shader compilation & cross-compilation | **Yes** — ideal for cross-API D3D12/Vulkan shader pipeline. |
| **cubeb** (`mozilla/cubeb`) | ISC | Cross-platform low-latency audio output | **Optional** (native Windows WASAPI / XAudio2 may suffice). |
| **fmt** (`fmtlib/fmt`) | MIT | Fast string formatting & logging | **Yes** (or C++20 `std::format`). |
| **xxHash** (`Cyan4973/xxHash`) | BSD-2-Clause | Fast hashing for texture/shader/block caches | **Yes**. |
| **Zstandard (`zstd`) / zlib** | BSD-3-Clause / Zlib | Save-state and cache compression | **Yes**. |
| **Zydis** (`zyantific/zydis`) | MIT | x86-64 disassembler for JIT debugging | **Yes** (debug builds). |
| **rapidyaml** (`biojppm/rapidyaml`) | MIT | Fast YAML parser for game compatibility DB | **Yes**. |
| **SoundTouch** (`rspeyer/soundtouch`) | LGPL-2.1 | Audio time-stretching | **Caution** — LGPL requires dynamic linking or compliance; evaluate clean-room WSOLA or dynamic DLL if used. |
| **FFmpeg** | LGPL / GPL | Media capture | **Optional** — only if video recording is needed; watch GPL flags. |

---

## 4. Legal & Clean-Room Boundary Rules for Nitro Console

1. **Ideas vs. Expression:** Hardware specifications (MIPS R3000A opcodes, PS1 register addresses like `0x1F801810`, 1024×512 VRAM geometry, 44.1 kHz SPU math) and high-level computer science patterns (2-level PC lookup tables, VEH fastmem backpatching, intrusive event lists, dirty-rect tracking) are **unpatentable/uncopyrightable architectural principles and factual hardware behavior**. Copying DuckStation's C++ code, comments, data tables, or file structure is **copyright infringement** and is strictly forbidden.
2. **Firmware & DRM Compliance:** Nitro Console must **never** bundle, extract, or distribute Sony PlayStation BIOS ROMs or bypass copy protection/DRM. Users must supply their own legitimately dumped BIOS images via Nitro Console's firmware configuration interface.
3. **Attribution & Notices:** Any permissive upstream third-party library (`Xbyak`, `D3D12MA`, `libchdr`, `xxHash`, `shaderc`, etc.) integrated into Nitro Console must be pulled from its official upstream repository and listed in Nitro Console's `THIRD_PARTY_NOTICES.txt`.
