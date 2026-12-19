# 13 — Research Gaps, Hardware Edge Cases & Validation Test Plan (PCSX2)

**Research Subject:** PCSX2 (`65c48e47a88588449ee24ee7e6b6ecf37b8c8b1b`)  
**Scope:** Areas requiring deeper verification, confirmed PS2 hardware quirks found in source code, `Nitro.PS2` validation test plan, and next-emulator research queue.

---

## 1. Research Gaps Requiring Deeper Verification Prior to Implementation

1. **Exact Non-IEEE R5900 FPU & VU0/VU1 Rounding/Clamping Rules (`pcsx2/FPU.cpp`, `pcsx2/VUops.cpp`, `x86/microVU_Clamp.inl`):** Exact bit-level behavior of `MADD.S`/`RSQRT.S`, sticky flags (`FCR31`), and VU `FMAC` overflow clamping (`±3.4028235e38`) must be validated against PS2 hardware test ELFs.
2. **Complete GS 4 MB eDRAM Swizzle Tables (`pcsx2/GS/GSTables.cpp`, `GSLocalMemory.cpp`):** Exact block/column lookup tables for all 10+ pixel/depth formats (`PSMCT32/24/16/16S`, `PSMT8/4/8H/4HL/4HH`, `PSMZ32/24/16/16S`) and CLUT storage modes (`CSM1`/`CSM2`).
3. **GS Hardware Texture Cache Heuristics (`pcsx2/GS/Renderers/HW/GSTextureCache.cpp`, `GSRendererHW.cpp`):** Exact conditions for detecting channel/texture shuffles, partial framebuffer clears, and palette-index draws without over-invalidating targets.
4. **DMAC MFIFO & Stall Control Edge Cases (`pcsx2/Vif1_MFIFO.cpp`, `Dmac.cpp`):** Exact wrap-around and `STADR` stall timing when EE writes to MFIFO concurrently with VIF1/GIF draining.
5. **CDVD Mechacon & MagicGate Protocols (`pcsx2/CDVD/`, `pcsx2/SIO/Memcard/`):** Exact S-command responses and 8 MB memory card page/ECC framing required by retail BIOS and Sony `libmc`/`libcdvd` IRX modules.
6. **PS1 Backward-Compatibility Mode (`pcsx2/ps2/pgif.{h,cpp}`, `CDVD/Ps1CD.{h,cpp}`):** Not needed inside `Nitro.PS2` since Nitro Console has a dedicated `Nitro.PS1` profile!

---

## 2. Confirmed PS2 Hardware Quirks Documented in PCSX2 Source

- **EE Timer `ZeroReturn` Quirk (`pcsx2/Counters.h:31`):** Tested on real PS2 hardware—the counter only resets to zero on target match if `TargetInterrupt` is also enabled.
- **GS `ZTE == 0` Hardware Bug (`pcsx2/GS/Renderers/HW/GSRendererHW.h:68`):** When `TEST.ZTE == 0`, real PS2 GS hardware blocks Z-buffer writes even if `ZBUF.ZMSK == 0`.
- **SIF0 Sub-QWC Junk Data Padding (`pcsx2/Sif.h:53-80`):** When the IOP sends fewer than 1 QWC (4 words) over SIF0, the remaining words are filled with residual bytes from the previous full quadword or EE/IOP DMA tags.
- **VU0 Mapping of VU1 `VI` Registers (`pcsx2/VU.h:73-74`):** VU0 memory maps VU1's 16-bit `VI` registers at 128-bit (`0x4xx0`) stride with upper 112 bits hardwired to zero.
- **EE High-Memory (>32 MB) Accesses (`pcsx2/MemoryTypes.h:44-50`):** Undocumented out-of-range DMA/memory reads return `0` and writes are silently discarded rather than raising bus errors.

---

## 3. Nitro Console (`Nitro.PS2`) Validation & Compatibility Test Plan

| Test Tier | Test Suite / Method | Verification Target | Pass Criteria |
| :--- | :--- | :--- | :--- |
| **Tier 1: Unit Tests** | Clean-room C++ GoogleTest suite | R5900 MMI/FPU clamping, 48-entry TLB, `SoftwareTlb` sign-bit routing, `SpscRingBuffer` stress test, `GsLocalMemory` swizzle round-trips | 100% pass; zero data races under ThreadSanitizer. |
| **Tier 2: Hardware Test ELFs** | `ps2autotests` (`cpu`, `fpu`, `mmi`, `vu`, `dmac`, `vif`, `gif`, `ipu`, `timers`, `intc`, `sif`) | Exact EE/VU/DMAC/GS register & pipeline behavior against real PS2 console golden logs | Interpreter and x64 JITs produce identical golden output. |
| **Tier 3: GS Golden Dump Runner** | Headless GS packet replay runner (analogous to `pcsx2-gsrunner`) | `Ps2GsSwRenderer` vs. `Ps2GsHwRenderer` (D3D12/Vulkan) visual parity on `DATE`, `AFAIL`, CLUTs, channel shuffles, and CRTC `PMODE` merge | Software oracle matches hardware; hardware renderer passes perceptual diff at 1× scale. |
| **Tier 4: BIOS & Commercial Smoke Suite** | Legitimate 4 MB PS2 BIOS cold boot + commercial titles exercising VU1/MTVU, IPU FMVs, SPU2 ADMA, 8 MB MemCard, and texture shuffles | Full boot, audio/video sync, save states, clean `NitroCore_DestroySession()` teardown | Zero leaks, stable 60/50 fps with MTVU/MTGS enabled. |

---

## 4. Next Emulator in Research Queue

- **Completed:** (1) DuckStation (PlayStation 1), (2) PCSX2 (PlayStation 2).
- **Next Up:** **RPCS3** (`https://github.com/RPCS3/rpcs3.git` — PlayStation 3, next in the user's list) or **PPSSPP** (`https://github.com/hrydgard/ppsspp.git` — PSP). We will proceed to **RPCS3 (PlayStation 3)** next to follow the exact repository order provided!
