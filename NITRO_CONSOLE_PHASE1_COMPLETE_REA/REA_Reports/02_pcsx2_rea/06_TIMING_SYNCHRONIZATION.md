# 06 — System Timing, Clock Ratios & Multi-Threaded Synchronization

**Research Subject:** PCSX2 (`pcsx2/Common.h`, `pcsx2/R5900.cpp`, `pcsx2/R3000A.cpp`, `pcsx2/Counters.cpp`, `pcsx2/MTGS.cpp`, `pcsx2/MTVU.cpp`)  
**Target Console:** Sony PlayStation 2

---

## 1. Coupled Hardware Clock Hierarchy (`pcsx2/Common.h:8-10`)

The PS2 derives its core clocks from a unified frequency tree:
- **Emotion Engine (EE) Core Clock:** `PS2CLK = 294,912,000 Hz` (294.912 MHz).
- **EE Bus / GS / DMAC / VIF / GIF / Timer Clock (`BUSCLK`):** `PS2CLK / 2 = 147,456,000 Hz` (`BIAS = 2`).
- **IOP (R3000A) Clock:** `PSXCLK = 36,864,000 Hz` = **exact `PS2CLK / 8`** in PS2 mode (switches to `33,868,800 Hz` in PS1 backward-compatibility mode).
- **SPU2 Audio Clock:** `48,000 Hz` = **exact `36,864,000 / 768`** IOP cycles per stereo sample (`768` IOP ticks = `6,144` EE ticks per sample).
- **Video Frame Rate:** ~59.94 Hz (NTSC interlaced/progressive) or ~50.00 Hz (PAL), driven by GS HBlank/VBlank sync counters (`SyncCounter` in `Counters.h:66-70`).

---

## 2. EE & IOP Event-Driven Cycle Scheduling

PCSX2 maintains two tightly coupled discrete-event timelines on the main emulation thread:
1. **EE Event Timeline (`cpuRegs.cycle`, `cpuRegs.nextEventCycle`, `cpuRegs.sCycle[32]`, `cpuRegs.eCycle[32]`):**
   - Tracks up to 32 concurrent EE events (DMAC channels, VIF0/1, GIF, IPU, Timers 0–3, VBlank/HBlank, IOP catch-up) via a bitmask (`cpuRegs.interrupt`).
   - JIT blocks increment `cpuRegs.cycle` and branch to `cpuEventTest()` whenever `cpuRegs.cycle >= cpuRegs.nextEventCycle`.
2. **IOP Time-Sliced Catch-Up (`psxRegs.cycle`, `psxNextStartCounter`, `psxNextDeltaCounter`):**
   - Because EE runs at 8× IOP speed, the EE thread executes bursts of EE instructions and periodically invokes `iopEventTest()` / `psxCpu->ExecuteBlock()` to advance the IOP by `delta_ee_cycles >> 3` cycles—keeping SIF0/1/2, SPU2, CDVD, and IOP timers strictly deterministic relative to EE without needing a separate host thread for the IOP.
3. **EE Cycle Rate / Cycle Stealing Controls:**
   - Supports user/GameDB-configurable EE cycle-rate scaling and VU cycle stealing (`vu1Thread.vuCycles[4]` in `MTVU.h:37`) to tune CPU/VU throughput on demanding titles without breaking 48 kHz SPU2 or 59.94/50 Hz VBlank pacing.

---

## 3. Three-Thread Host Synchronization Topology

Unlike DuckStation's 2-thread model (CPU + VideoThread), PCSX2 uses **three primary compute threads** plus I/O and audio threads:

| Host Thread | Guest Hardware Emulated | Inter-Thread Queue | Synchronization Points (Stalls) |
| :--- | :--- | :--- | :--- |
| **1. EE/IOP Thread** | R5900, COP0/1/2, VU0, IOP R3000A, DMAC, VIF0, GIF Arbiter, IPU, SPU2, CDVD, SIO2, USB, DEV9 | Producer to `MTVU` and `MTGS` | Stalls only on `WaitVU()` (EE reads VU1 mem/regs or VIF1 stall) or `WaitGS()` (GS→EE VRAM readback `InitAndReadFIFO`, save state, or VSync queue full). |
| **2. MTVU Thread (`VU_Thread`)** | VU1 Micro-Execution & VIF1 Unpack | **16 MB SPSC Lock-Free Ring Buffer** (cache-line-padded `m_ato_read_pos` / `m_ato_write_pos`) | Consumes VIF1 unpack/XGKICK packets from EE; writes GIF Path 1 packets directly to `MTGS` (`MTVUGSPacket`) and signals `semaXGkick` / `mtvuInterrupts` (`SIGNAL`/`FINISH`/`LABEL`/E-bit/T-bit). |
| **3. MTGS Thread (`MTGS`)** | Graphics Synthesizer (`GSState`, `GSRendererHW` / `GSRendererSW`, `GSDevice` D3D12/Vulkan) | **8 MB SPSC Ring Buffer** (`524,288 × 128-bit` entries) | Consumes GIF Paths 1/2/3 and `VSync` markers; manages host swapchain presentation and `ReadbackSpinManager` for low-latency GS→EE readbacks. |
| **4. CDVD & Audio Threads** | `ThreadedFileReader` (ISO/CHD) & Host Audio (`Cubeb`/`XAudio2`) | Async sector cache & lock-free PCM ring buffer | Non-blocking prefetch and rate-controlled audio output (`SoundTouch` time-stretching). |

---

## 4. Key Timing & Sync Takeaways for Nitro Console

1. **Generalize `Nitro::Timing::EventScheduler` for Multi-Clock Ratios:** Support integer clock dividers (e.g., 8:1 EE:IOP) and time-sliced secondary CPUs on the same emulation thread so dual-CPU consoles (PS2, Saturn, DS) remain deterministic and lock-free.
2. **Promote SPSC Lock-Free Ring Buffers to the Universal Framework:** Both `MTGS` (8 MB) and `MTVU` (16 MB) rely on cache-line-aligned Single-Producer Single-Consumer ring buffers (`alignas(64) std::atomic<int>`). Building one rock-solid `Nitro::Threading::SpscRingBuffer` serves PS1 `VideoThread`, PS2 `MTGS`/`MTVU`, and future PS3/Xbox 360/Switch GPU command queues.
