# 06 — System Timing & Synchronization (RPCS3 / PlayStation 3)

## 1. Fundamental Shift: Host-Clock Multithreaded Execution vs. Cycle-Accurate Scheduling

In PS1 (DuckStation) and PS2 (PCSX2), a single deterministic cycle-counting `EventScheduler` steps the CPU and peripherals in lockstep. On PlayStation 3, the hardware consists of **1 dual-threaded 3.2 GHz PPU, 6 independent 3.2 GHz SPUs, and an asynchronous 500 MHz RSX GPU**, all running concurrently with non-deterministic OS preemption.

RPCS3 therefore abandons cycle-stepped lockstep scheduling in favor of **true host-OS multithreaded concurrency anchored to a synchronized host wall-clock timebase**:
- Every active guest PPU thread, SPU thread, RSX thread, and audio thread executes on its **own native host OS thread**.
- Synchronization occurs at explicit architectural boundaries: **Lv2 kernel primitives**, **128-byte atomic memory reservations**, **MFC DMA/mailbox/signal channels**, and **RSX FIFO/VSync fences**.

---

## 2. Master Timebase & Clock Scaling (`rpcs3/Emu/Cell/timers.hpp`)

- **PS3 Hardware Timebase:** The Cell Broadband Engine exposes a 64-bit monotonic Time Base register (`mftb` on PPU, decrementer on SPU) ticking at **79.8 MHz** (~12.53 ns per tick), derived from the system bus clock (1/40th of the 3.192 GHz core clock).
- **RPCS3 Implementation (`rpcs3/Emu/Cell/timers.hpp`):**
  - `get_system_time()` / `get_guest_system_time()` read high-resolution host monotonic timers (e.g., `QueryPerformanceCounter` / `RDTSC` calibrated on Windows) in microseconds.
  - `convert_to_timebased_time(u64 time)` and `get_timebased_time()` convert host elapsed microseconds into the 79.8 MHz Cell timebase ticks.
  - **Clock Scaling:** RPCS3 supports a configurable clock-scale multiplier (`g_cfg.core.clocks_scale`) applied inside the timebase conversion so games can be slowed down or sped up coherently without breaking internal time deltas.
- **Implication:** Because guest PPU/SPU threads read the same calibrated host timebase, they observe a consistent global clock without requiring an instruction-by-instruction cycle accumulator on the hot path.

---

## 3. SPU Decrementer & Event Timing (`rpcs3/Emu/Cell/SPUThread.h`)

- Each SPU has a 32-bit hardware **Decrementer** (`SPU_WrDec`, `SPU_RdDec`) clocked at the 79.8 MHz timebase.
- When the decrementer transitions through zero, it sets the decrementer event bit in `SPU_RdEventStat`.
- Rather than decrementing a counter on every SPU instruction, RPCS3 computes the decrementer value **lazily on read** from the delta between the current `get_timebased_time()` and the timestamp recorded when `SPU_WrDec` was written, and uses host timed waits when an SPU blocks on `SPU_RdEventStat`.

---

## 4. Inter-Core Memory & Atomic Synchronization (`vm_reservation.h`, `MFC.h`)

### A. 128-Byte Cache-Line Reservations (LL/SC)
Cell PPU (`lwarx`/`stwcx.`, `ldarx`/`stdcx.`) and SPU (`MFC_GETLLAR_CMD = 0xD0`, `MFC_PUTLLC_CMD = 0xB4`, `MFC_PUTLLUC_CMD = 0xB0`) synchronize across cores using **128-byte cache-line reservations** rather than bus locks.
- **RPCS3 Implementation (`rpcs3/Emu/Memory/vm.h`, `vm_reservation.h`):**
  - `vm::g_reservations` allocates an array of 64-byte atomic reservation slots covering every 128-byte aligned line of the 4 GB address space.
  - Each reservation slot stores a **64-bit monotonic version counter / timestamp** (plus waiter flags).
  - On `GETLLAR` / `lwarx`, the thread snapshots the reservation counter and data.
  - On `PUTLLC` / `stwcx.`, the thread performs an atomic Compare-And-Swap (`cmpxchg` / `cmpxchg16b`) verifying the reservation counter has not changed, then increments the counter to invalidate any competing cores' reservations.
  - **SPU Lock-Line Lost Event (`SPU_EVENT_LR = 0x400`):** If another core modifies the reserved 128-byte line, the reservation counter changes and RPCS3 signals `SPU_EVENT_LR`, waking sleeping SPUs (critical for `cellSpurs` job queues and spin-free mutexes).

### B. MFC Channels, Mailboxes & Signal Notification
- PPU↔SPU control uses blocking/non-blocking FIFO channels (`SPU_WrOutMbox`, `SPU_RdInMbox`, `SPU_WrOutIntrMbox`) and signal registers (`MFC_SNDSIG_CMD = 0xA0`).
- **Host Mapping:** RPCS3 backs these with lock-free atomic queues and futex-like waits (`atomic_t::wait()` / `notify_one()` in `rpcs3/util/atomic.hpp`), eliminating busy-wait CPU burn when SPUs idle waiting for `cellSpurs` tasks.

---

## 5. CPU–GPU (RSX) Synchronization (`RSXFIFO.h`, `RSXThread.h`, `sys_rsx.h`)

The PPU/SPUs submit NV47 commands into a ring buffer in mapped memory and advance the `PUT` register; the RSX thread consumes commands up to `PUT` and updates `GET`.
- **FIFO States (`RSXFIFO.h`):** `FIFO::state` tracks `running`, `empty`, `spinning`, `nop`, `lock_wait`, and `paused`.
- **DMA Read/Write Hazards:** Because Cell SPUs frequently generate vertex buffers or modify textures in RAM that the RSX reads asynchronously, RPCS3 uses **memory page protection** (write-watch / read-faults via `vm::g_sudo_addr` vs `vm::g_base_addr`) to detect when a guest CPU writes to a cached GPU surface or reads back a render target, triggering an on-demand RSX flush.
- **Frame Pacing & VSync:** `RSXDisplayEngine` handles `gcmSetFlip`, VBlank interrupts (60 Hz / 59.94 Hz), and host swapchain presentation, decoupled from FIFO parsing via `VKAsyncScheduler` / `RSXOffload`.

---

## 6. Audio Synchronization (`cellAudio` & Resampler)

- `cellAudio` runs a dedicated periodic host thread waking every **5.33 ms** (256 samples @ 48 kHz) using the host monotonic clock.
- It mixes all active guest audio ports, signals guest event queues (waking SPU/PPU audio producers), and pushes frames to `AudioBackend`.
- If the host cannot maintain 100% emulation speed, `audio_resampler` / `SoundTouch` time-stretches the output buffer to avoid buffer underruns and harsh clicks.

---

## 7. Save-State Serialization Challenges

Unlike PS1/PS2 where halting at an event boundary yields a clean deterministic snapshot, PS3 save-states (`rpcs3/Emu/savestate_utils.{h,cpp}`, `IdmSavable`) must:
1. Pause all PPU, SPU, RSX, and Audio host threads at safe cooperative checkpoints (`thread_state::paused`).
2. Serialize all `IdmSavable` kernel objects (`g_fxo` + `idm`), 4 GB guest memory pages, SPU local stores, and RSX register/surface state.
3. Reconstruct host Vulkan/D3D12 pipelines and textures on load.

---

## 8. Architectural Lessons for Nitro Console

Nitro Console's `Timing Engine` cannot be a single monolithic cycle-counter. It must support **two distinct scheduling paradigms** selectable per console profile:
1. **Deterministic Cycle-Event Scheduler** (PS1, PS2, PSP, GameCube/Wii): Single-timeline or ratio-coupled cycle queues (`MultiClockScheduler`).
2. **Host-Wall-Clock Concurrent Scheduler** (PS3, Xbox 360, Switch): Calibrated high-resolution monotonic timebase with clock-scaling, futex-backed guest wait primitives, and atomic cache-line reservation tables (`ReservationTable`).
