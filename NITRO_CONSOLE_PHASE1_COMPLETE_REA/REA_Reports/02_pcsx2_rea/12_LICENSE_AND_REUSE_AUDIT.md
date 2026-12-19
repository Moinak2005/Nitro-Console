# 12 — Software License & Code Reuse Audit (PCSX2)

**Audited Repository:** `https://github.com/PCSX2/pcsx2.git`  
**Audited Commit:** `65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b`  
**Audit Method:** Inspection of root `COPYING.GPLv3`, automated SPDX header scan across all 834 C/C++ source files in `pcsx2/` and `common/`, and `3rdparty/` directory audit.

---

## 1. Executive Legal Conclusion

PCSX2 is licensed under the **GNU General Public License v3.0 or later (`GPL-3.0+`)** (with a small number of `GPL-2.0+` / `GPL-3.0-only` files).

- **Copyleft Impact:** GPL-3.0+ is a **strong copyleft** license. Incorporating or statically/dynamically linking PCSX2 source code into Nitro Console would legally require the **entire Nitro Console application** (including its existing C#/.NET application and all other console cores) to be distributed under GPL-3.0+ with full source code disclosure.
- **Directive for Nitro Console:** To keep Nitro Console an independent, flexibly licensed emulation system, **ZERO source code from `pcsx2/` or `common/` may be copied or ported into Nitro Console**. Treat PCSX2 strictly as an architectural research subject and implement `Nitro.PS2` **100% clean-room** from public PlayStation 2 hardware documentation (Sony EE/VU/GS/IOP manuals, `ps2dev/ps2sdk` public specifications, and hardware test suites).

---

## 2. Automated License Audit of `pcsx2/` and `common/`

| License Identifier | File Count | Scope | Reuse Status for Nitro Console |
| :--- | :---: | :--- | :--- |
| **`GPL-3.0+`** | **793** | Core emulator (`R5900`, `VU`/`microVU`, `MTVU`, `MTGS`, `GS`, `vtlb`, `Dmac`, `IOP`, `SPU2`, `IPU`, `CDVD`, `SIO`, `DEV9`, `VMManager`, `common/`) | **INCOMPATIBLE** (strong copyleft) unless Nitro Console itself becomes GPL-3.0+. Do not copy. |
| **`GPL-2.0+` / `GPL-3.0` / `GPL-3.0-only`** | **27** | Legacy/ported modules (including `qemu-usb` components) | **INCOMPATIBLE.** Do not copy. |
| **`MIT` / `BSD-3-Clause`** | **4** | Isolated utility headers | Verify individually or write independently; do not copy blindly. |
| **`NO_EXPLICIT_HEADER`** | **10** | Miscellaneous headers | Governed by repository root `COPYING.GPLv3`. Do not copy. |

---

## 3. Permissive Upstream Third-Party Libraries (`3rdparty/`)

Like DuckStation, PCSX2 relies on several **permissively licensed upstream libraries** that Nitro Console may legitimately adopt **directly from their official upstream repositories** (with required license notices in `THIRD_PARTY_NOTICES.txt`):
- **Xbyak** (BSD-3-Clause) — x86-64 JIT emitter.
- **D3D12 Memory Allocator (`D3D12MA`)** (MIT) — DirectX 12 GPU heap allocator.
- **libchdr** (BSD-3-Clause) — CHD disc container decompression.
- **cubeb** (ISC) — Cross-platform low-latency audio output.
- **Zydis** (MIT), **fmt** (MIT), **fast_float** (Apache-2.0/MIT), **RapidJSON** (MIT), **lzma** (Public Domain), **libzip** (BSD-3-Clause).
- **Avoid / Caution:** `soundtouch` (LGPL-2.1) and `freesurround` (GPL) carry copyleft obligations; evaluate clean-room DSP alternatives if non-GPL distribution is desired.

---

## 4. Firmware & DRM Compliance

- Nitro Console must **never** bundle, extract, or distribute Sony PS2 BIOS (`ROM`/`ROM1`/`ROM2`), MagicGate encryption keys, or DVD-Video decryption keys.
- All PS2 firmware must be legitimately user-supplied through Nitro Console's firmware settings interface.
