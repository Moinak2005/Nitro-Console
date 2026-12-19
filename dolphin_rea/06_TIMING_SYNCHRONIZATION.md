# 06 — System Timing & Synchronization (Dolphin / GameCube & Wii)

## 1. Unified Multi-Generation Clock Tree (`Source/Core/Core/HW/SystemTimers.h`)

GameCube and Wii maintain a strict integer clock ratio (`TIMER_RATIO = 12`) across all major subsystems, making deterministic cycle-based scheduling remarkably clean:

| Clock Domain | GameCube (`Mode::GC`) | Wii (`Mode::Wii`) | Ratio to CPU Clock |
| :--- | :--- | :--- | :--- |
| **Main CPU (Gekko / Broadway)** | **486 MHz** | **729 MHz** | `1:1` (Master `CoreTiming` tick) |
| **1T-SRAM / MEM1 Bus** | 324 MHz | 486 MHz | `2:3` |
| **CPU ↔ GPU Bus (Flipper / Hollywood)** | 162 MHz | 243 MHz | `1:3` |
| **DSP / ARAM Bus** | 81 MHz | 81 MHz (DSP) | `1:6` (GC) / `1:9` (Wii) |
| **PowerPC TimeBase (TB) & Decrementer** | **40.5 MHz** | **60.75 MHz** | `1:12` (`TIMER_RATIO = 12`) |

`SystemTimers::TimeBaseTick` wraps `cpu_ticks = tb_ticks * TIMER_RATIO`, ensuring exact integer arithmetic with zero floating-point drift when scheduling PowerPC Decrementer exceptions, Video Interface (VI) scanlines, DSP interrupts, DVD transfers, and Wii IOS IPC replies (`IPC_OVERHEAD_TICKS = 2700_tbticks`).

---

## 2. Deterministic Cycle Scheduler (`Source/Core/Core/CoreTiming.{h,cpp}`)

- **Downcount Loop:** The CPU executes JIT blocks while decrementing `downcount` until `downcount <= 0`, then invokes `CoreTiming::Advance()` to fire all due events in chronological tick order.
- **Event Callbacks & `cyclesLate`:** Periodic hardware events (VI half-line scanout, AI DMA sample consumption, DSP slices, SI controller polling) receive `s64 cyclesLate` and reschedule at `period - cyclesLate` for phase-locked accuracy.
- **Clock Overclock / Underclock Support:** `CoreTiming` cleanly scales the emulated CPU frequency without distorting VI/AI real-time rates, enabling smooth 60 fps patches or CPU-bound lag reduction.

---

## 3. Single-Core vs. Dual-Core CPU–GPU Synchronization (`Source/Core/VideoCommon/Fifo.{h,cpp}`)

Dolphin supports two execution topologies selectable per game:
1. **Single-Core (Deterministic Mode):** CPU and GX GPU run sequentially on one host thread. 100% deterministic (required for TAS movies `Core/Movie.{h,cpp}` and NetPlay), zero race conditions.
2. **Dual-Core Mode (`FifoManager`):**
   - **CPU Thread** runs PowerPC JIT + `CoreTiming` + `DSPHLE` / `IOS` and writes 32-byte packets into the GP FIFO ring buffer.
   - **GPU Thread** concurrently drains the FIFO, runs `VertexLoaderX64`, generates/binds shaders, and submits Vulkan/D3D12 draw calls.
   - **Explicit Sync Points (`Fifo::SyncGPUReason`):** Whenever the CPU performs an operation that depends on GPU results—`EFBPoke` (CPU EFB read/write), `BBox` (bounding-box readback), `PerfQuery` (GX pixel counters), `Swap` (VI XFB flip), or `Wraparound` (FIFO ring buffer full)—`FifoManager` synchronizes cleanly (`SyncGPU()`), balancing maximum dual-core speed with hardware correctness.
   - **Deterministic GPU Thread Option:** Even in Dual-Core mode, Dolphin can throttle the GPU thread to deterministic CPU tick windows so sensitive games never desync.

---

## 4. Audio & DSP Synchronization

- **DSP HLE:** Runs on `CoreTiming` callbacks triggered by AI DMA consumption (32 kHz / 48 kHz), mixing audio directly into `AudioCommon::Mixer`.
- **DSP LLE:** Runs either synchronously on the CPU thread (interleaved by cycle slice) or on a dedicated **DSP Thread** synchronized at mailbox/DMA boundaries.
- **Audio Stretching:** `AudioCommon::Mixer` smoothly stretches/resamples output when host frame rate fluctuates so audio remains glitch-free.

---

## 5. Nitro Console Timing Takeaway

Dolphin's **Dual-Core FIFO Sync Protocol (`SyncGPUReason`)** + **Single-Core Deterministic Switch** is directly applicable to Nitro Console's `MultiClockScheduler` + `RenderThread` architecture—giving every console profile (PS1, PS2, PSP, GC/Wii) a clean, auditable contract for when the CPU thread must stall on the GPU thread.
