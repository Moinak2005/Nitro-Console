# 02 — Shared Core Design (`NitroCore`)

**Purpose:** Define with strict discipline what **genuinely belongs** inside the shared native C++20 `NitroCore` Universal Emulation Framework, and explicitly exclude console-specific hardware semantics.

---

## 1. Guiding Boundary Rule

> **`NitroCore` provides reusable OS, memory, compiler, graphics RHI, timing, audio, input, and storage primitives. It NEVER defines guest CPU registers, guest instruction decoders, guest memory maps, GPU command processors, or console OS ABIs.**

Every subsystem inside `NitroCore` is instantiated inside a scoped **`ConsoleSession`** object (zero static mutable globals) so that unloading a console profile DLL reclaims 100% of threads, virtual reservations, GPU handles, and audio streams.

---

## 2. Validated `NitroCore` Subsystems

| Subsystem | Feasibility | What Belongs in `NitroCore` | Explicitly Excluded (Owned by Profile) |
| :--- | :--- | :--- | :--- |
| **`Nitro.Core`** | `ADAPTABLE` | `IConsoleCore` C ABI entry contract, `ConsoleSession` ownership root, structured logger, profiler hooks, 3-tier `SwitchableSetting` runtime registry | Per-console title databases, game-specific hacks |
| **`Nitro.Memory`** | `NEW_IMPLEMENTATION` | OS virtual-memory primitives (`Reserve`, `Commit`, `Protect`, `MapSharedView` via `VirtualAlloc2`/`MapViewOfFile3`), Windows VEH fault dispatcher, generic `MmioDispatchTable` & `DmaTransfer` helpers | Guest address maps, BAT/TLB/GMMU page-table formats, console endianness layouts |
| **`Nitro.CpuJit`** | `NEW_IMPLEMENTATION` | Executable code-cache allocator (`W^X` / `VirtualAlloc`), optional Linear IR + SSA HIR libraries, reusable optimization passes, x86-64/AVX2 emitter wrappers (`Xbyak`/`AsmJit`), optional `LlvmAotCache` service, configurable `ExclusiveMonitorFramework` | Guest ISA decoders, register structs, exception vectors, delay-slot/prefix semantics |
| **`Nitro.Gfx`** | `NEW_IMPLEMENTATION` | Capability-based Vulkan + D3D12 RHI (`Device`, `CommandBuffer`, `Buffer`, `Texture`, `RenderPass`, `Pipeline`, `Swapchain`), capability query struct (`supports_rov`, `supports_fragment_shader_interlock`, `supports_bindless_descriptors`, `supports_fp16`), `AsyncPipelineCompiler`, persistent disk PSO cache, optional `ShaderIR` + SPIR-V/DXIL utilities, `SoftwareFramePresenter` | Console GPU registers, FIFO/display-list parsers, shader microcode frontends, VRAM tiling/swizzling rules |
| **`Nitro.Timing`** | `ADAPTABLE` | Two independent timing engines: (1) `CycleEventScheduler` (fractional `usToCycles`, `cyclesLate` drift correction); (2) `HostWallClock` (QPC / calibrated monotonic timer, clock scaling, futex `WaitOnAddress` helpers) | Console clock frequencies, VBlank scanline math, hardware timer registers |
| **`Nitro.Audio`** | `ADAPTABLE` | Host audio backends (**WASAPI**, **XAudio2**, **Cubeb**, **Null**), lock-free ring buffer, multi-channel float mixer (2.0/5.1/7.1), dynamic resampler / time-stretcher | Console DSPs (SPU, SPU2, SAS, Macronix DSP, MCPX APU, XMA, ADSP) |
| **`Nitro.Input`** | `ADAPTABLE` | Host device abstraction (XInput, DirectInput/HID, SDL, Keyboard/Mouse, Gyro/Rumble) mapped to normalized virtual axes/buttons | Console controller protocols (DualShock, GC SI, Wiimote BT, Xbox XID, Joy-Con HID) |
| **`Nitro.State`** | `ADAPTABLE` | Bidirectional `StateSerializer` (`Read`/`Write`/`Measure` single code path), `zstd` state compression, optional `RewindRingBuffer` | Console-specific thread-pause checkpoints & hardware state layouts |
| **`Nitro.Media`** | `ADAPTABLE` | `VfsMountTable` (host path mapping + Windows-safe POSIX unlink), optical readers (`ISO`, `CUE/BIN`, `CHD`, `CSO`, `RVZ`), virtual `BlockDevice` (raw/sparse HDD images) | Console-specific filesystems (`FATX`, `RomFS`, `STFS`, `NCA`/`NSP`, `PUP`) |

---

## 3. Clean Session Lifecycle Contract (`ConsoleSession`)

```text
Host App (C#) -> LoadLibrary("NitroCore.<Profile>.dll")
              -> CreateSession(SessionConfig*, HostCallbacks*, HWND)
              -> Session owns: [MemoryPrimitives | GfxDevice | AudioSink | TimingEngine | ProfileHardware]
              -> RunFrame / EmuThread executes until Stop()
              -> DestroySession() -> Join all worker threads -> Flush caches -> Unmap memory -> FreeLibrary()
```

- **Strict Enforcement:** No `NitroCore` module may store per-session state in `static` or `thread_local` globals. The only process-wide exception mechanism is the host-owned `ProcessExceptionDispatcher`; it routes faults through an immutable, atomically published range table and a reviewed RCU/epoch or hazard-pointer lifetime protocol. Profile DLLs never register or remove VEH handlers.
- **Minimal Dependency Footprint:** `NitroCore` links only permissive upstream libraries (`Xbyak`/`AsmJit`, `VMA`, `DirectX-Headers`, `SPIRV-Tools`, `cubeb`, `zstd`, `libchdr`) and native Windows APIs (`Win32`, `WASAPI`, `XAudio2`, `D3D12`, `Vulkan-Loader`).

---

## Phase 2.1 Integration — v2.1 authoritative corrections

This section supersedes conflicting earlier statements in this document.

### ProcessExceptionDispatcher contract
Windows VEH is process-wide. A single host-lifetime `ProcessExceptionDispatcher` owns the VEH registration. Profile DLLs must never install or remove VEH handlers. Each session registers guest fastmem/MMIO/write-watch address ranges in an immutable snapshot table. Readers use a reviewed RCU/epoch or hazard-pointer protocol; writers publish a replacement snapshot and wait for every reader that could hold the previous snapshot to quiesce before reclaiming entries or callback contexts. A stand-alone `active_calls` counter is not sufficient unless acquisition and retirement are proven race-free.

The VEH hot path must not allocate, take blocking locks, invoke managed code, perform I/O, or propagate C++ exceptions. Fault callbacks are native, bounded, `noexcept`, and exception-context-safe. `DestroySession` stops and joins all profile workers, prevents new API calls, waits for in-flight calls and fault readers, unregisters ranges, and guarantees no profile code or callback can be entered after it returns and before `NativeLibrary.Free`.

### Host CPU and JIT baseline
Define three execution levels: scalar/interpreter reference; mandatory x86-64 SSE2 baseline; optional AVX2 optimized path. Detect AVX/AVX2 using CPUID and verify OSXSAVE/XCR0 XMM+YMM state before executing AVX code. FMA3, BMI1, BMI2, POPCNT, MOVBE, and other extensions are independent flags. FMA contraction can alter rounding, so guest floating-point parity must be defined and tested per guest ISA. Code-cache pages follow W^X, instruction-cache flush, invalidation, and safe reclamation rules.

### Graphics naming
Use `SoftwareFramePresenter` and `GfxCapabilities::supports_*` consistently. Vulkan and D3D12 capabilities are queried separately; they are not assumed equivalent.
