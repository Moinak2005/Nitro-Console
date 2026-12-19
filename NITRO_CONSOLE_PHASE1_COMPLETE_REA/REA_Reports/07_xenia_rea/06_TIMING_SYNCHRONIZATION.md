# 06 — System Timing & Synchronization (Xenia / Xbox 360)

## 1. Host Wall-Clock Timebase & Multicore Concurrency (`src/xenia/base/clock.h`)

Like RPCS3 (PlayStation 3), Xbox 360 is a **symmetric multicore 3.2 GHz PowerPC64 machine** (3 cores / 6 hardware SMT threads) running an asynchronous 500 MHz GPU and hardware audio decoder. Xenia therefore runs every active guest `XThread`, the GPU `CommandProcessor`, and the `XmaDecoder` on **native host OS threads**, synchronized against a calibrated host monotonic clock:

- **50 MHz PowerPC TimeBase (`mftb`):**
  - `xe::Clock` (`src/xenia/base/clock.h`) queries either the OS monotonic clock (`host_tick_count_platform` — `QueryPerformanceCounter` on Windows) or raw x86-64 `RDTSC` (`host_tick_count_raw`, `XE_CLOCK_RAW_AVAILABLE`) and converts ticks to the Xbox 360's **50 MHz** timebase with optional clock scaling (`clock_no_scaling`, `clock_source_raw`).
- **Windows NT System Timers (`XTimer`, `KeQuerySystemTime`):**
  - Uses standard Windows 100-nanosecond FILETIME intervals backed by `xe::Clock`, mapping cleanly to host timed waits (`WaitForMultipleObjects` / condition variables) when guest threads call `KeDelayExecutionThread` or `NtWaitForMultipleObjectsEx`.

---

## 2. Inter-Core Atomic Synchronization (`lwarx` / `stwcx.`)

- All 6 Xenon SMT threads synchronize lock-free queues, spinlocks, and NT kernel objects via PowerPC 128-byte cache-line reservations (`lwarx`/`stwcx.`, `ldarx`/`stdcx.`).
- Xenia lowers these in HIR (`LoadLocal` / `AtomicCompareExchange`) directly to x86-64 `LOCK CMPXCHG` / `LOCK CMPXCHG16B` instructions on `virtual_membase_`, ensuring true hardware-atomic visibility across concurrent host threads.

---

## 3. CPU ↔ Xenos GPU & VSync Synchronization (`CommandProcessor`, `SharedMemory`)

- **PM4 Ring Buffer:** CPU threads write PM4 packets into the ring buffer in shared RAM and update the GPU write pointer (`CP_RB_WPTR`) via MMIO (`MMIOHandler`), waking the dedicated `CommandProcessor` thread.
- **Explicit GPU Fences (`WAIT_REG_MEM`, `MEM_WRITE`, `INTERRUPT`, `XE_SWAP`):**
  - The GPU notifies the CPU of completed frames/draws by writing fence values directly to `physical_membase_` (`ExecutePacketType3_MEM_WRITE`) and triggering GPU interrupts (`ExecutePacketType3_INTERRUPT` → `VdCallGraphicsNotificationRoutines`).
- **Write-Watch Surface Coherence (`SharedMemory`):**
  - When a CPU thread writes to a 4 KB page currently tracked in `SharedMemory`, the VEH handler marks the page dirty so the GPU uploads only modified ranges before the next draw.
- **VSync & Frame Pacing (`XE_SWAP`):**
  - `CommandProcessor::ExecutePacketType3_XE_SWAP` resolves the frontbuffer, submits it to the D3D12/Vulkan swapchain, and signals VBlank callbacks at 60 Hz (or unlocked when VSync is disabled).

---

## 4. Audio Synchronization (`AudioSystem`, `XmaDecoder`)

- `AudioSystem` wakes every **5.33 ms** (256 samples @ 48 kHz) to invoke registered guest audio render callbacks (`XAudioRegisterRenderDriverClient`) and push mixed PCM blocks to `XAudio2` / `SDL`.
- `XmaDecoder` decodes compressed XMA streams asynchronously on its worker thread, signaling completion flags in physical RAM.

---

## 5. Nitro Console Timing Takeaway

Xenia validates Nitro Console's **`HostTimebase` + Native OS Threading** paradigm (first established in RPCS3): both **PS3** (79.8 MHz) and **Xbox 360** (50 MHz) run cleanly on the exact same `Nitro.Timing::HostTimebase` (QPC / raw `RDTSC`), `ReservationTable` / `LOCK CMPXCHG` atomics, and 5.33 ms audio callback clock.
