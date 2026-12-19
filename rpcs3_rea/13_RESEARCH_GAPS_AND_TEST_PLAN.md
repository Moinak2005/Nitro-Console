# 13 — Research Gaps & Validation Test Plan (RPCS3 / PlayStation 3)

## 1. Explicitly Unverified Areas Requiring Further Investigation

Per strict REA methodology, the following details were **not** exhaustively audited at the line-by-line implementation level in this pass and must be verified before coding `Nitro.PS3`:

1. **Exact PPU LLVM IR Lowering Details (`rpcs3/Emu/Cell/PPUTranslator.cpp`):** Calling conventions between compiled PPU functions, TOC (`r2`) preservation across PRX module boundaries, and exact handling of self-modifying/JIT-in-guest code (e.g., Java/Lua JITs inside PS3 games).
2. **SPU Floating-Point Edge Cases (`SPUInterpreter.cpp`, `SPULLVMRecompiler.cpp`):** Exact bit-level behavior of SPU extended-range single-precision floats (`fma`, `fnms`, `dfma`), denormal flushing, and `frest`/`frsqest` LUT accuracy requirements across sensitive physics engines (e.g., Havok, Bullet, Naughty Dog ICE).
3. **RSX NV47 Register & Microcode Errata (`RSX/Program/FragmentProgramDecompiler.cpp`, `RSX/VK/VKDraw.cpp`):** Exact NV47 register bitfields for MRT blending, 16-bit vs. 32-bit depth formats (`D24S8` vs. `D16`), MSAA resolve quirks, and conditional rendering (`FIFO::interrupt_hint::conditional_render_eval`).
4. **Exact Lv2 Syscall & `cellSpurs` Edge Semantics (`Cell/lv2/sys_spu.cpp`, `Cell/Modules/cellSpurs.cpp`):** Priority inheritance in `sys_lwmutex`, SPU thread group preemption/scheduling quotas, and exact `cellSpurs` job-chain memory barriers.
5. **Pinned Third-Party Submodule Licenses:** Because `3rdparty/*` submodules were not recursively checked out in the shallow clone, verify each upstream library's exact license file and NOTICE requirements before integrating any upstream dependency into Nitro Console.
6. **Save-State Thread-Checkpoint Atomicity (`savestate_utils.cpp`):** Exact barrier protocol used to pause 6+ concurrent SPU threads and an async RSX thread mid-DMA without deadlocking on `vm::g_reservations` or Lv2 mutexes.

---

## 2. Independent Verification & Test Plan for `Nitro.PS3`

| Test Tier | Target Suite / Benchmark | Pass Criteria |
| :--- | :--- | :--- |
| **Tier 1: CPU & Atomic Correctness** | Open-source PS3 homebrew & `ps3autotests` (PPU/VMX, SPU ISA, `GETLLAR`/`PUTLLC` contention tests) | 100% pass on both PPU/SPU interpreters and LLVM/FastJIT backends; zero ABA failures under 6-thread stress |
| **Tier 2: Lv2 Kernel & VFS** | `ps3autotests` (`sys_ppu_thread`, `sys_lwmutex`, `sys_event`, `sys_spu`, `cellFs`) | Exact return codes (`CELL_OK` / `CELL_*` error codes) and wake ordering matching hardware behavior |
| **Tier 3: RSX & Shader Fidelity** | PSL1GHT / `rsxgl` homebrew demos & vertex/fragment microcode test roms | Pixel-accurate output on Vulkan and D3D12; zero frame drops > 2 ms during async Uber-Shader fallback |
| **Tier 4: Timing & Audio Sync** | 79.8 MHz timebase drift test + `cellAudio` 256-sample 48 kHz tone/ring-buffer test | < 0.1% clock drift over 30 minutes; zero audio underruns across 0.5×–2.0× clock-scale sweeps |
| **Tier 5: Session Isolation** | Launch PS3 → Exit → Launch PS1/PS2 → Relaunch PS3 inside Nitro Console | 0 MB leaked virtual address space, 0 orphaned worker threads, clean `SessionRegistry` teardown |

---

## 3. Sequential Queue Status

- `[x]` **1. DuckStation (PlayStation 1)** — Completed (`duckstation_rea.zip`)
- `[x]` **2. PCSX2 (PlayStation 2)** — Completed (`pcsx2_rea.zip`)
- `[x]` **3. RPCS3 (PlayStation 3)** — **Completed** (`rpcs3_rea.zip`)
- `[ ]` **4. PPSSPP (PlayStation Portable)** — **Next in Queue** (`https://github.com/hrydgard/ppsspp.git`)
- `[ ]` **5. Dolphin (GameCube / Wii)**
- `[ ]` **6. xemu (Original Xbox)**
- `[ ]` **7. Xenia (Xbox 360)**
- `[ ]` **8. Lichii (Nintendo Switch / TBD)**
