# 07 — Source Code Deep-Dive & Execution Trace (RPCS3)

**Analyzed Commit:** `ffbb3493f8d33e1fbabec40182d5292a3cdc69ef` (`2026-12-19`)

---

## 1. Master Source-to-Subsystem Reference Map

| Subsystem | Verified File Path | Key Classes / Symbols | Responsibility & Interactions |
| :--- | :--- | :--- | :--- |
| **System Lifecycle** | `rpcs3/Emu/System.{h,cpp}` | `Emulator`, `system_state`, `boot_mode`, `game_boot_result` | Orchestrates game boot, ELF/SELF loading, VFS mounts, PPU/SPU/RSX startup, pause/stop |
| **Object & Singleton Registry** | `rpcs3/Emu/IdManager.{h,cpp}` | `idm`, `g_fxo` (`g_fixed_typemap`), `IdmCompatible`, `IdmSavable` | Type-safe kernel handle table and fixed-offset global subsystem storage |
| **Virtual Memory** | `rpcs3/Emu/Memory/vm.{h,cpp}`, `vm_reservation.h`, `vm_ptr.h` | `g_base_addr`, `g_sudo_addr`, `g_exec_addr`, `g_reservations`, `g_pages`, `memory_location_t` | Multi-view 4 GB host virtual memory mapping, page protection, 128-byte LL/SC reservations, big-endian `vm::ptr<T>` |
| **Endianness & Atomics** | `rpcs3/util/endian.hpp`, `rpcs3/util/atomic.hpp`, `rpcs3/util/v128.hpp` | `be_t<T>`, `atomic_t<T>`, `v128` | Zero-cost big-endian wrappers, futex-backed wait/notify atomics, 128-bit SIMD value type |
| **PPU Execution** | `rpcs3/Emu/Cell/PPUThread.{h,cpp}`, `PPUAnalyser.{h,cpp}`, `PPUTranslator.{h,cpp}`, `PPUInterpreter.{h,cpp}` | `ppu_thread`, `ppu_func_opd_t` | PowerPC64 guest state (`gpr[32]`, `fpr[32]`, `vr[32]`), static CFG analysis, LLVM AOT IR translation, interpreter fallback |
| **SPU Execution** | `rpcs3/Emu/Cell/SPUThread.{h,cpp}`, `SPUAnalyser.{h,cpp}`, `SPULLVMRecompiler.cpp`, `SPUASMJITRecompiler.{h,cpp}`, `RawSPUThread.{h,cpp}` | `spu_thread`, `SPU_LS_SIZE` (`0x40000`), `spu_frest_*` LUTs | 256 KB Local Store, 128×128-bit registers, channel/mailbox I/O, LLVM & ASMJIT dynamic recompilers |
| **MFC DMA Engine** | `rpcs3/Emu/Cell/MFC.{h,cpp}` | `MFC_PUT_CMD`, `MFC_GET_CMD`, `MFC_GETLLAR_CMD`, `MFC_PUTLLC_CMD`, `MFC_SNDSIG_CMD` | SPU Local Store ↔ Main RAM DMA transfers, list transfers, atomic lock-line ops, signal delivery |
| **Lv2 Kernel HLE** | `rpcs3/Emu/Cell/lv2/lv2.cpp`, `sys_spu.{h,cpp}`, `sys_ppu_thread.{h,cpp}`, `sys_rsx.{h,cpp}`, `sys_fs.{h,cpp}`, `sys_prx.{h,cpp}` | `g_ppu_syscall_table`, `ppu_syscall_usage` | 1024-slot syscall dispatch table implementing CellOS kernel services |
| **Cell OS Modules** | `rpcs3/Emu/Cell/Modules/cellAudio.{h,cpp}`, `cellGcmSys.{h,cpp}`, `cellFs.{h,cpp}`, `cellPad.{h,cpp}`, `cellSpurs.{h,cpp}` | `CellAudioError`, `CELL_AUDIO_BLOCK_SAMPLES` | HLE userland system libraries bridging games to Lv2, RSX, Audio, VFS, and Input |
| **RSX Frontend & FIFO** | `rpcs3/Emu/RSX/RSXThread.{h,cpp}`, `RSXFIFO.h` | `rsx::thread`, `FIFO::state`, `FIFO::flattening_helper`, `zcull_ctrl`, `RSXOffload`, `RSXDisplayEngine` | NV47 command ring-buffer parser, command flattening, ZCULL occlusion sync, display flip engine |
| **Shader Decompilation** | `rpcs3/Emu/RSX/Program/VertexProgramDecompiler.{h,cpp}`, `FragmentProgramDecompiler.{h,cpp}`, `ShaderInterpreter.{h,cpp}`, `ProgramStateCache.{h,cpp}` | `VertexProgramDecompiler`, `FragmentProgramDecompiler`, `ShaderInterpreter` | Translates NV47 VP/FP microcode to GLSL/SPIR-V; uber-shader interpreter eliminates pipeline-compile stutter |
| **Vulkan Backend** | `rpcs3/Emu/RSX/VK/VKGSRender.{h,cpp}`, `VKAsyncScheduler.{h,cpp}`, `VKCommandStream.{h,cpp}`, `VKFramebuffer.{h,cpp}` | `VKGSRender`, `VKAsyncScheduler` | Translates RSX state/draws to Vulkan command buffers, async submission, texture/framebuffer caching |
| **Timing** | `rpcs3/Emu/Cell/timers.hpp` | `get_timebased_time`, `convert_to_timebased_time`, `get_guest_system_time` | 79.8 MHz Cell timebase conversion and clock scaling |
| **Audio Backend** | `rpcs3/Emu/Audio/AudioBackend.{h,cpp}`, `audio_resampler.{h,cpp}` | `AudioBackend`, `AudioFreq`, `AudioChannelCnt` | Cross-platform audio output (Cubeb, XAudio2, FAudio, Null) and resampling |
| **VFS & Loaders** | `rpcs3/Emu/VFS.{h,cpp}`, `rpcs3/Loader/*` | `vfs::mount`, `vfs::get`, `vfs::host::unlink` | PS3 device path mapping (`/dev_hdd0`, `/dev_bdvd`, `/dev_flash`) and ELF/ISO/PUP loading |

---

## 2. End-to-End Execution Trace: PPU → SPU → MFC → RSX → Vulkan

Tracing a single game frame reveals how RPCS3's subsystems interlock without a central cycle loop:

1. **Game Logic on PPU (`PPUThread.cpp` + LLVM AOT cache):**
   - The PPU host thread executes compiled x86-64 code from the PPU LLVM module cache.
   - Big-endian guest structs are accessed through `vm::g_base_addr + guest_ea` using `be_t<T>` byte-swapped loads/stores.
   - To dispatch physics/skinning work, the PPU writes a job descriptor to main RAM and executes a `stwcx.` or writes to an SPU signal/mailbox MMIO address (`RAW_SPU_BASE_ADDR = 0xE0000000` / `SYS_SPU_THREAD_BASE_LOW = 0xF0000000`).
2. **SPU Wakeup & MFC DMA (`SPUThread.cpp` + `MFC.cpp`):**
   - The SPU host thread wakes from `atomic_t::wait()` on the mailbox/event channel.
   - SPU compiled code (via `SPULLVMRecompiler` or `SPUASMJITRecompiler`) issues `MFC_GET_CMD` (`0x40`) or `MFC_GETLLAR_CMD` (`0xD0`), copying vertex/job data from `vm::g_base_addr + eal` into its private 256 KB Local Store (`ls`).
   - Using 128-bit SIMD (`v128` mapped to host SSE/AVX), the SPU transforms vertices and issues `MFC_PUT_CMD` (`0x20`) back to main RAM, followed by `MFC_PUTLLC_CMD` (`0xB4`) to update the `cellSpurs` completion bit via `vm::g_reservations`.
3. **Command Submission to RSX (`cellGcmSys.cpp` → `RSXFIFO.h`):**
   - The PPU writes NV47 draw methods into the mapped FIFO ring buffer and updates the RSX `PUT` control register.
   - `rsx::thread` (`RSXThread.cpp`) sees `PUT != GET`, reads the command stream via `vm::g_sudo_addr` (bypassing guest write-watch faults), and uses `FIFO::flattening_helper` to coalesce redundant register writes.
4. **Shader Translation & Draw Dispatch (`RSX/Program/` → `RSX/VK/VKGSRender.cpp`):**
   - On a draw call, `ProgramStateCache` hashes the active NV47 vertex/fragment microcode and RSX pipeline state.
   - On a cache miss, RPCS3 either renders immediately with `ShaderInterpreter` (async shader compilation mode) while background worker threads run `VertexProgramDecompiler` / `FragmentProgramDecompiler` → GLSL → `glslang` → SPIR-V → `VkPipeline`.
   - `VKGSRender` binds cached textures/framebuffers, records Vulkan draw commands, and hands batches to `VKAsyncScheduler` for GPU submission.
5. **Presentation & Frame Pacing (`RSXDisplayEngine`):**
   - On `gcmSetFlip`, `RSXDisplayEngine` presents the swapchain image and triggers the registered Lv2 VBlank/flip callback, unblocking the PPU for the next frame.

---

## 3. Recurring Architectural Design Patterns in RPCS3

1. **Dual-View Memory Aliasing (`g_base_addr` vs. `g_sudo_addr`):** Eliminates constant `VirtualProtect` thrashing when host emulator threads (RSX, MFC, HLE) need to read/write guest pages that are write-protected against guest CPU threads for GPU cache coherence or JIT invalidation.
2. **Type-Indexed Singleton Arena (`g_fxo`):** Avoids tangled global initialization order bugs and simplifies full emulator teardown/reset between game sessions—essential for Nitro Console's single-session-per-console lifecycle.
3. **Two-Tier Compilation (AOT/LLVM + Fast Interpreter/ASMJIT):** PPU code is largely static ELF/PRX and benefits from slow, aggressive **LLVM AOT compilation** cached to disk; SPU code is dynamically loaded into 256 KB Local Stores and benefits from fast **ASMJIT** or cached **LLVM** block compilation; RSX shaders use an **Uber-Shader Interpreter** to mask async SPIR-V compilation latency.
4. **Futex-Backed Guest Primitives (`atomic_t::wait`):** Replaces guest spin-loops and polling with OS-level sleep/wake on host memory addresses, drastically cutting CPU usage across 6+ emulated SPU threads.
