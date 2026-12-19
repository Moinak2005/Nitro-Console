# 06 — System Timing & Synchronization (PPSSPP / PlayStation Portable)

## 1. Deterministic Cycle-Based Scheduler (`Core/CoreTiming.{h,cpp}`)

PPSSPP uses a **single-timeline deterministic cycle-event scheduler** (`CoreTiming`, originally descended from Dolphin's `CoreTiming`) running at the PSP's dynamic CPU clock (`extern int CPU_HZ`, default **222 MHz**, dynamically switchable by games up to **333 MHz** via `scePowerSetClockFrequency`).

### Key Timing Mechanics (`Core/CoreTiming.h`)
- **Exact Microsecond-to-Cycle Math:**
  ```cpp
  inline s64 usToCycles(s64 us) {
      return (s64)(CPU_HZ / 1000000) * us + (s64)(CPU_HZ % 1000000) * us / 1000000;
  }
  ```
  As explicitly noted in `CoreTiming.h`, preserving the fractional remainder (`CPU_HZ % 1000000`) prevents ~0.48% drift at non-integer MHz clocks (e.g., 189.913 MHz), keeping audio sample generation and display VBlank tightly locked.
- **Downcount Slice Execution:**
  - `MIPSState::downcount` is loaded with the cycle delta to the next scheduled `CoreTiming` event.
  - Each JIT basic block subtracts its cycle cost from `downcount` at block exit; when `downcount <= 0`, control returns to `CoreTiming::Advance()`.
  - Event callbacks receive `int cyclesLate` so periodic timers reschedule at `periodInCycles - cyclesLate`, eliminating cumulative phase drift.

---

## 2. Kernel Thread Scheduling & HLE Synchronization (`Core/HLE/sceKernelThread.{h,cpp}`)

Unlike RPCS3 (which maps each guest thread to a host OS thread), **all PSP guest threads are multiplexed cooperatively/preemptively onto the single `EmuThread`** inside `Core/HLE/sceKernelThread.cpp`:
- Each PSP thread owns a `PSPThreadContext` snapshot of `MIPSState` registers.
- Context switches occur deterministically at HLE syscall boundaries (`sceKernelDelayThread`, `sceKernelWaitSema`, `sceKernelSleepThread`, `sceDisplayWaitVblankStart`) or when a `CoreTiming` interrupt/alarm wakes a higher-priority thread.
- **Benefit:** Zero race conditions, deterministic replay (`Core/Replay.{h,cpp}`), and instantaneous **Save-States & Live Rewind (`Core/SaveStateRewind.{h,cpp}`)** because halting between blocks captures 100% of machine state cleanly.

---

## 3. Display, VBlank & Frame Pacing (`Core/HW/Display.{h,cpp}`, `Core/FrameTiming.{h,cpp}`)

- PSP LCD refresh runs at **~59.94 Hz** (exact `Display` VBlank event scheduled on `CoreTiming`).
- `sceDisplayWaitVblankStart` suspends the calling guest thread until the VBlank `CoreTiming` callback fires, delivering VBlank sub-interrupts (`sceKernelInterrupt`) and advancing `FrameTiming` to pace host swapchain presentation smoothly (supporting VSync, alternate speed, and low-latency frame pacing).

---

## 4. CPU–GE (GPU) & Media Engine Synchronization

- **CPU ↔ GE (`GPU/GPUCommon.cpp`, `Core/HLE/sceGe.cpp`):**
  - Display lists execute synchronously or with stall-address tracking when enqueued (`sceGeListEnQueue` / `sceGeListUpdateStallAddr`) and synchronized via `sceGeListSync` / `sceGeDrawSync`.
  - When a `GE_CMD_SIGNAL` or `GE_CMD_FINISH` opcode runs, `GPUCommon` schedules or dispatches the corresponding GE interrupt callback into `sceKernelInterrupt`.
- **Main CPU ↔ Media Engine (`Core/MIPS/MeCore.h`):**
  - When LLE `MeCore` is enabled (POPS / homebrew), `CoreTiming` executes `MeCore` on the **same host thread**, one slice behind the main Allegrex CPU for the exact cycles the main CPU just consumed—preserving determinism without inter-thread locks.
- **Audio Sync (`Core/HW/StereoResampler.*`, `GranularMixer.*`):**
  - Guest audio channels push 44.1 kHz stereo frames driven by `CoreTiming` / `sceAudioOutputBlocking` wait events; `StereoResampler` / `GranularMixer` dynamically adjusts playback ratio if host frame rate briefly dips.

---

## 5. Architectural Lesson for Nitro Console

PPSSPP proves that **HLE OS emulation does NOT automatically require host-OS multithreaded chaos.** When a console has a single primary CPU (PSP) or slice-interleaved secondary core (`MeCore`), multiplexing guest OS threads on Nitro's deterministic `EventScheduler` (`MultiClockScheduler`) yields faster, simpler, lock-free execution plus built-in rewind and deterministic save-states.
