# 01 — System Architecture Overview (Dolphin / GameCube & Wii)

**Research Subject:** Dolphin Emulator (`https://github.com/dolphin-emu/dolphin.git`)
**Audited Commit:** `2a1bcd932f370a4f315ea4599426a4bc6c4a5661` (`2026-12-19`)
**Target Consoles:** Nintendo GameCube (DOL-001) & Nintendo Wii (RVL-001)
**Primary License:** `GPL-2.0-or-later` (aggregate compatible with `GPL-3.0`, per-file SPDX tags)

---

## 1. Unified Two-Generation Hardware Architecture

GameCube (2001) and Wii (2006) share an unusually tight hardware lineage: the Wii's **Broadway** CPU and **Hollywood** GPU are direct clock-scaled, backward-compatible evolutions of the GameCube's **Gekko** and **Flipper**, extended with 64 MB of GDDR3 RAM (`MEM2`) and a dedicated ARM926EJ-S security/I/O co-processor (**Starlet**, running **IOS**). Dolphin models both consoles inside a single cohesive architecture parameterized by `SystemTimers::Mode` (`GC` vs. `Wii`).

| Hardware Subsystem | GameCube Spec | Wii Spec | Dolphin Emulation Strategy |
| :--- | :--- | :--- | :--- |
| **Main CPU** | IBM PowerPC 750CXe **Gekko** (486 MHz, Big-Endian, Paired Singles SIMD) | IBM PowerPC 750CL **Broadway** (729 MHz, Big-Endian, Paired Singles SIMD) | `Jit64` / `JitArm64` / `CachedInterpreter` / `Interpreter` (`Source/Core/Core/PowerPC/`) |
| **GPU** | ArtX/ATI **Flipper** (162 MHz, fixed-function TEV combiner, 2 MB EFB) | ATI **Hollywood** (243 MHz, same GX/TEV pipeline) | `VideoCommon` + `AbstractGfx` (Vulkan / D3D12 / D3D11 / Metal / GL) + **Hybrid UberShaders** + **JIT VertexLoader** |
| **Audio DSP** | 16-bit Macronix DSP (81 MHz) + 16 MB ARAM | 16-bit Macronix DSP + MEM2 DMA | Dual-mode: **`DSPHLE`** (AX/Zelda/GBA ucodes) OR **`DSPLLE`** (with DSP JIT recompiler) |
| **I/O Co-Processor** | None (direct EXI/SI/DI MMIO) | ARM926EJ-S **Starlet** running **IOS** | HLE **`IOS::EmulationKernel`** (`Source/Core/Core/IOS/`) via `WII_IPC` |
| **Memory** | 24 MB 1T-SRAM (`MEM1`) + 16 MB ARAM | 24 MB `MEM1` + 64 MB GDDR3 `MEM2` | Dual 4 GB virtual arenas (`m_physical_base` + `m_logical_base`) + VEH fastmem backpatching |
| **Timing** | 486 MHz CPU, `TIMER_RATIO = 12` (40.5 MHz TB) | 729 MHz CPU, `TIMER_RATIO = 12` (60.75 MHz TB) | Deterministic **`CoreTiming`** + optional **Dual-Core** CPU/GPU FIFO thread |

---

## 2. Why Dolphin's Architecture Is Transformative for Nitro Console

Dolphin introduces four battle-tested architectural principles that directly elevate Nitro Console's Universal Emulation Framework:

1. **Zero-Singleton Instance Ownership (`Core::System&`):** Every Dolphin subsystem (`MemoryManager`, `GPFifoManager`, `FifoManager`, `IOS::EmulationKernel`, `CoreTiming`) takes an explicit `Core::System& system` reference in its constructor rather than touching global state. This maps 1:1 to Nitro Console's requirement that only the selected console profile initializes per session and tears down with zero global leakage.
2. **Hybrid UberShaders + `AsyncShaderCompiler`:** Dolphin invented the **Hybrid UberShader** pattern (`UberShaderVertex`, `UberShaderPixel`)—rendering immediately with an interpretive GPU UberShader while specialized shaders compile asynchronously in the background, then hot-swapping seamlessly to specialized pipelines with **zero shader-compilation stutter**.
3. **Dual-View Physical + Logical 4 GB Fastmem (`m_physical_base` vs. `m_logical_base`):** Solves hardware MMU/BAT address translation without software TLB overhead on the hot path by projecting both physical and BAT-mapped logical views into separate 4 GB host virtual reservations.
4. **Unified Multi-Generation Profile Reuse:** Demonstrates how closely related console generations (GC + Wii, or PS1-in-PS2) can share a single hardware profile parameterized by clock/memory/co-processor flags without forcing unrelated consoles into a rigid template.
