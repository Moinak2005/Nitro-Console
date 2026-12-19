# 06 — System Timing, Clock Cycles & Synchronization

**Research Subject:** DuckStation (`src/core/timing_event.{h,cpp}`, `src/core/system.cpp`, `src/core/gpu.cpp`, `src/core/spu.cpp`, `src/core/timers.cpp`)  
**Target Console:** Sony PlayStation 1

---

## 1. Master Clock & Derived Hardware Clocks

Every hardware subsystem in the PlayStation 1 derives its cadence from a single master oscillator (`src/core/system.h:112-115`):
- **Master / CPU Clock:** `System::MASTER_CLOCK = 44100 * 0x300 = 33,868,800 Hz` (33.8688 MHz).
- **SPU Audio Clock:** `44,100 Hz` = exactly `MASTER_CLOCK / 768` (`0x300` CPU ticks per stereo audio sample).
- **GPU Video / Dotclock:** ~53.693175 MHz (NTSC) or ~53.203425 MHz (PAL), converted to/from Master Clock ticks via rational fixed-point ratios inside `GPU::CRTCTickEvent` (`src/core/gpu.cpp`).
- **Hardware Timers:** Timer 0 (Sysclk or Dotclock), Timer 1 (Sysclk or HBlank), Timer 2 (Sysclk or Sysclk ÷ 8).
- **CD-ROM Sector Rate:** 75 sectors/sec (1× = 451,584 master ticks/sector) or 150 sectors/sec (2× = 225,792 master ticks/sector).

---

## 2. Event-Driven Cycle Scheduler (`TimingEvent` & `TimingEvents`, `src/core/timing_event.{h,cpp}`)

Rather than stepping every hardware chip on every CPU cycle (which would be prohibitively slow), DuckStation uses a **discrete-event, cycle-accurate scheduler** backed by an **intrusive doubly-linked list** sorted by `GlobalTicks m_next_run_time`:

### 2.1 Core Mechanism
- **Global Timebase:** `TimingEvents::GetGlobalTickCounter()` tracks monotonic 64-bit `GlobalTicks` committed so far, while `CPU::g_state.pending_ticks` tracks cycles executed in the current CPU burst (interpreter instructions or JIT basic blocks).
- **Downcount Ceiling (`UpdateCPUDowncount`):** Whenever the head event of the active list changes, `TimingEvents::UpdateCPUDowncount()` sets `CPU::g_state.downcount = head->m_next_run_time - global_ticks`. The CPU executes uninterrupted until `pending_ticks >= downcount`.
- **Event Dispatch (`TimingEvents::RunEvents`):**
  1. Adds `CPU::g_state.pending_ticks` to the global tick counter and resets `pending_ticks` (updating relative `gte_completion_tick` and `muldiv_completion_tick` via `CPU::ResetPendingTicks()`).
  2. Pops all events with `m_next_run_time <= global_ticks`, passing `ticks_late = global_ticks - m_last_run_time` to `TimingEventCallback(void* param, TickCount ticks)`.
  3. Re-sorts repeating events (`SortEvent`) and recomputes `UpdateCPUDowncount()`.
- **On-Demand Lazy Synchronization (`InvokeEarly` / `InvokeEarlyNoReschedule`):**
  - When the CPU reads a time-sensitive register (e.g., `Timers::ReadRegister`, `GPUSTAT`, `SPUSTAT`), the device calls `event.InvokeEarly()` to bring its internal state strictly up to `global_ticks + pending_ticks` without waiting for the scheduled event deadline.

### 2.2 CPU Overclocking Without Breaking Peripheral Timing (`src/core/system.h:234-260`)
DuckStation supports guest CPU overclocking (`cpu_overclock_numerator / cpu_overclock_denominator`) without speeding up audio, video, or disc playback:
- `System::ScaleTicksToOverclock(ticks)` scales real-time peripheral delays (CD-ROM, GPU CRTC, SPU, Timers) *up* into overclocked CPU tick space.
- `System::UnscaleTicksToOverclock(ticks, &remainder)` converts overclocked CPU ticks back to real-time master clock ticks with exact remainder preservation (`sysclk_ticks_carry` in `timers.cpp:91`) so long-term audio/video drift is zero.

---

## 3. Subsystem-Specific Timing & Synchronization

| Subsystem | Synchronization Strategy | Key Mechanism / Evidence |
| :--- | :--- | :--- |
| **CPU Pipeline** | Cycle accounting per instruction/block + I-Cache miss & bus waitstate penalties + GTE/MULDIV stall ticks | `CPU::State::{pending_ticks, downcount, gte_completion_tick, muldiv_completion_tick}` (`cpu_core.h:79-82`) |
| **DMA Controller** | Bus cycle stealing via Hyper-Page formula (`words + ceil(words/16)`) halting CPU until transfer finishes | `Bus::GetDMARAMTickCount()` (`bus.h:221`), `DMA::HaltTransfer()` / `UnhaltTransfer()` (`dma.cpp:762-773`) |
| **GPU CRTC** | Event-driven per-scanline / next-interesting-line (HBlank, VBlank, Timer 0/1 IRQ, Lightgun beam) | `GPU::CRTCTickEvent()`, `GPU::SynchronizeCRTC()`, `GPU::RescheduleCRTC()` (`gpu.cpp:149, 1296`) |
| **SPU Audio** | Batched sample generation at VBlank, register write, DMA, or predicted `IRQ9` tick (`768` ticks/sample) | `SPU::GeneratePendingSamples()` (`spu.h:48`), `SYSCLK_TICKS_PER_SPU_TICK = 0x300` (`spu.cpp:72`) |
| **CD-ROM** | Multi-stage `TimingEvent` chain (command ACK → seek → sector read → INT1/INT2/INT4) + async host prefetcher | `CDROMAsyncReader`, `INIT_TICKS`, `MIN_SEEK_TICKS`, `INTERRUPT_DELAY_CYCLES` (`cdrom.cpp:71-97`) |
| **MDEC** | Block-level cycle pacing (`TICKS_PER_BLOCK = 448`) coordinated with DMA0/DMA1 DRQ | `mdec.cpp:35` |

---

## 4. Host Frame Pacing, Threading & Runahead

1. **Host Threading Topology:**
   - **Emulation Thread:** Runs CPU, Bus, TimingEvents, DMA, Timers, Interrupts, SPU, CD-ROM state machine, MDEC, and GPU command parser synchronously (zero internal locks).
   - **Video Thread (`VideoThread`):** Optionally executes host `GPU_HW` / `GPU_SW` rendering and swapchain presentation asynchronously; synchronizes with the emulation thread only on CPU VRAM readbacks (`ReadVRAM`), save-state loads, or frame queue full.
   - **CD-ROM Async Reader Thread:** Prefetches optical disc sectors into memory.
   - **Audio Callback Thread:** Host OS audio thread (Cubeb/XAudio2/SDL) pulls resampled PCM frames from `CoreAudioStream`'s lock-free ring buffer.
2. **Frame Throttling (`System::UpdateThrottlePeriod`, `System::Throttle`):**
   - Computes target frame duration from `GPU::ComputeVerticalFrequency()` (~59.94 Hz NTSC / 50.00 Hz PAL, or host VSync / optimal frame pacing).
   - Uses high-resolution host timers (`common/timer.{h,cpp}`) to sleep until the next frame deadline without busy-spinning excessively.
3. **Runahead Support (`System::MemorySaveState`, `GPU::QueuePresentCurrentFrame`, `SPU::SetAudioOutputMuted`):**
   - Supports latency-reducing runahead by taking fast in-memory snapshots (`DoMemoryState`), running *N* frames ahead with audio muted and presentation suppressed, displaying the predicted frame, and rolling back to frame 1 before the next input poll.

---

## 5. Key Design Lessons for Nitro Console's Timing Engine

- **Intrusive Event Queue + Downcount Pattern:** A 64-bit global tick counter paired with a sorted intrusive linked list and a CPU downcount ceiling is **universally reusable** across PS1, PS2, PSP, GameCube/Wii, and Original Xbox (all single-clock or coupled-clock systems), and generalizes cleanly to multi-core time-slicing for PS3/Xbox 360/Switch.
- **Lazy Device Catch-Up:** Exposing `InvokeEarly()` on every scheduled device event avoids per-cycle polling while preserving cycle-exact register reads.
- **Exact Rational Clock Scaling:** Using integer numerator/denominator scaling with carry remainders prevents cumulative audio/video desync across hours of gameplay.
