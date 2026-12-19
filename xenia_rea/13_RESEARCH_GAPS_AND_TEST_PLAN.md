# 13 — Research Gaps & Validation Test Plan (Xenia / Xbox 360)

## 1. Explicitly Unverified Areas Requiring Further Investigation

Per strict REA methodology, the following low-level implementation details were **not** exhaustively audited line-by-line in this pass and must be verified before coding `Nitro.Xbox360`:

1. **Exact VMX128 Compressed Vertex & Floating-Point Quirks (`cpu/ppc/ppc_emit_altivec.cc`):** Exact bit-packing formats for `vpkd3d128` / `vupkd3d128` (`D3DCOLOR`, `FLOAT16_4`, `DEC3N`), saturation rules, and non-Java-mode denormal flushing.
2. **Xenos 10 MB EDRAM ROV Tile Math & 7e3 Float Format (`gpu/d3d12/d3d12_render_target_cache.cc`, `dxbc_shader_translator_om.cc`):** Exact 80×16-sample tile addressing, 2×/4× MSAA sample offset tables, `k_2_10_10_10_FLOAT` (7e3) rounding/blending inside ROV pixel shaders, and gamma-curve resolve conversions.
3. **Xenos Hardware Tessellation & `MemExport` (`gpu/primitive_processor.cc`, `*_memexport.cc`):** Exact continuous/discrete/adaptive tessellation patch ordering and `eA`/`eM0`–`eM3` shader buffer writeback synchronization back to `SharedMemory`.
4. **HLE `xboxkrnl` / `xam` Thread Affinity & APC/DPC Semantics (`kernel/xthread.cc`, `kernel/xboxkrnl/`):** Exact Xbox 360 APC/DPC queuing order, TLS slot layout, and `KeWaitForMultipleObjects` timeout edge cases across 6 concurrent host threads.
5. **XMA2 Packet Framing & Looping (`apu/xma_context.cc`):** Exact bit-offset overlap handling across ring-buffer wraparounds and hardware sample-rate pitch shifts.

---

## 2. Independent Verification & Test Plan for `Nitro.Xbox360`

| Test Tier | Target Suite / Benchmark | Pass Criteria |
| :--- | :--- | :--- |
| **Tier 1: Xenon PowerPC64 & VMX128** | Xenia's BSD-3-Clause `ppc/testing/` instruction test suite (`*.s` / `.bin`) | 100% pass on `PowerPcFrontend` + `Vmx128Lifter` → `Nitro.Jit.HIR` → x64 backend |
| **Tier 2: HLE `xboxkrnl` & Concurrency** | Multi-threaded `XThread` + `XEvent`/`XMutant` + `lwarx`/`stwcx.` 6-thread stress tests | Zero deadlocks, exact NT status codes, verified 50 MHz `HostTimebase` accuracy |
| **Tier 3: Xenos Direct Shaders & EDRAM** | Open-source Xbox 360 homebrew / GPU trace captures (`trace_player`) | Pixel-accurate ROV EDRAM rendering, `vfetch`/`tfetch`/`memexport`, and zero text-shader compile spikes on D3D12 & Vulkan |
| **Tier 4: XMA Audio & XInput** | Multi-stream XMA2 loop/seek test + 4-player XInput test | Glitch-free 48 kHz 5.1/stereo audio at 5.33 ms cadence |
| **Tier 5: Session Isolation** | Launch Xbox 360 → Exit → Launch PS3/Xbox/GCWii → Relaunch Xbox 360 | Zero leaked 4 GB/512 MB virtual reservations, zero orphaned worker threads, clean `Xbox360Session` teardown |

---

## 3. Sequential Queue Status

- `[x]` **1. DuckStation (PlayStation 1)** — Completed (`duckstation_rea.zip`)
- `[x]` **2. PCSX2 (PlayStation 2)** — Completed (`pcsx2_rea.zip`)
- `[x]` **3. RPCS3 (PlayStation 3)** — Completed (`rpcs3_rea.zip`)
- `[x]` **4. PPSSPP (PlayStation Portable)** — Completed (`ppsspp_rea.zip`)
- `[x]` **5. Dolphin (GameCube / Wii)** — Completed (`dolphin_rea.zip`)
- `[x]` **6. xemu (Original Xbox)** — Completed (`xemu_rea.zip`)
- `[x]` **7. Xenia (Xbox 360)** — **Completed** (`xenia_rea.zip`)
- `[ ]` **8. Lichii (Nintendo Switch / TBD)** — **Final Repository in Queue** (`https://github.com/zortos293/Lichii.git`)
