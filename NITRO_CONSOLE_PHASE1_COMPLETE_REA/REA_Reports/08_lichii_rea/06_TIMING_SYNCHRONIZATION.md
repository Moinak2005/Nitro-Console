# 06 — System Timing & Synchronization (Lichii / Nintendo Switch)

## 1. Multicore Wall-Clock Timing Architecture (`src/core/core_timing.{h,cpp}`, `hardware_properties.h`)

Like RPCS3 (PS3) and Xenia (Xbox 360), the Nintendo Switch is a **modern multicore OS-backed console** (`NUM_CPU_CORES = 6` in Lichii, 4 cores for Switch 1) with an asynchronous GPU and ADSP. Lichii therefore runs each emulated CPU core on its **own dedicated native host OS thread** (`src/core/cpu_manager.{h,cpp}`) synchronized to a wall-clock timebase:

- **ARMv8 Generic Timer (`CNTPCT_EL0` @ `CNTFREQ = 19'200'000` Hz / 19.2 MHz):**
  - Guest threads read `CNTPCT_EL0` (`MRS`) directly from the host monotonic clock (`QueryPerformanceCounter` / calibrated `RDTSC`), scaled cleanly to 19.2 MHz ticks.
- **Kernel Scheduler (`GlobalSchedulerContext` & `KAddressArbiter`):**
  - Horizon OS `KThread`s map onto the 4 (or 6) core worker threads according to `KAffinityMask` (`ConvertVirtualCoreMaskToPhysical`), waking on `KAddressArbiter` futexes, `KEvent` signals, and `CoreTiming` timers with minimal host wait jitter (`src/core/host_wait_margin.h`).

---

## 2. Inter-Core, GPU & Audio Synchronization

1. **CPU ↔ CPU Atomics (`ExclusiveMonitor`):**
   - `dynarmic_exclusive_monitor.{h,cpp}` synchronizes `LDXR`/`STXR` exclusive reservations across all 6 concurrent host CPU threads.
2. **CPU ↔ Maxwell GPU (`gpu_thread.{h,cpp}`, `gpu_split.{h,cpp}`, `fence_manager.h`, `host1x/`):**
   - Guest threads submit `GPFIFO` command lists through `nvdrv` and wait on **Host1x Syncpoints** or GPU memory fences (`fence_manager.h`).
   - `GpuDirtyMemoryManager` + `invalidation_accumulator.h` handle asynchronous CPU writes to GPU-cached pages without full-pipeline stalls.
   - `host_vsync.{h,cpp}` drives 60 Hz display presentation and wakes `vi` VSync events.
3. **ADSP Audio Synchronization (`audio_core/`):**
   - `AudioRenderer` wakes every **5 ms** (240 samples @ 48 kHz — Switch's exact ADSP frame period) via `CoreTiming` to process game audio command lists and feed Cubeb/SDL2.

---

## 3. Nitro Console Timing Takeaway

Lichii confirms the final two-pillar design of Nitro Console's `Nitro.Timing` subsystem across all 8 consoles:
- **Pillar 1 — `MultiClockScheduler` (Deterministic Cycle-Stepped):** PS1, PS2, PSP, GameCube/Wii.
- **Pillar 2 — `HostTimebase` (Wall-Clock Multicore / Hypervisor):** PS3 (79.8 MHz), Original Xbox (733 MHz WHPX), Xbox 360 (50 MHz), Nintendo Switch (19.2 MHz `CNTPCT_EL0`).
