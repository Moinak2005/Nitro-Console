# 07 — Source Code Deep-Dive & Execution Trace (PPSSPP)

**Analyzed Commit:** `50d1ddced94712bf6d2819c9be2a027bdb86a6c2` (`2026-12-19`)

---

## 1. Master Source-to-Subsystem Reference Map

| Subsystem | Verified File Path | Key Classes / Symbols | Responsibility & Interactions |
| :--- | :--- | :--- | :--- |
| **System Lifecycle** | `Core/System.{h,cpp}`, `Core/Core.{h,cpp}`, `Core/EmuThread.{h,cpp}` | `PSP_InitStart`, `PSP_Shutdown`, `EmuThread` | Initializes/tears down memory, timing, HLE, GPU, and runs the main emulation loop |
| **CPU State & VFPU** | `Core/MIPS/MIPS.{h,cpp}`, `Core/MIPS/MIPSVFPUUtils.{h,cpp}` | `MIPSState`, `r[32]`, `f[32]`, `v[128]`, `vfpuCtrl[16]`, `VFPUPrefix*` | Allegrex MIPS32R2 + 128-reg VFPU state with linear struct layout for JIT addressing |
| **IR JIT Frontend** | `Core/MIPS/IR/IRFrontend.{h,cpp}`, `IRInst.{h,cpp}`, `IRPassSimplify.{h,cpp}`, `IRInterpreter.{h,cpp}` | `IROp`, `IRFrontend`, `IRJit`, `IRInterpreter` | Lifts MIPS+VFPU (folding delay slots & prefixes) to linear IR, optimizes, or interprets |
| **x64 IR Backend** | `Core/MIPS/x86/X64IRJit.{h,cpp}`, `X64IRRegCache.{h,cpp}`, `X64VfpuDot.h` | `X64IRJit`, `X64IRRegCache` | Lowers `IROp` blocks to x86-64 + SSE/AVX2 machine code |
| **Media Engine (LLE)** | `Core/MIPS/MeCore.{h,cpp}`, `Core/HW/MeMMIO.{h,cpp}` | `MeCore` | Optional slice-interleaved second Allegrex core for POPS / ME homebrew |
| **Memory & Shadow** | `Core/MemMap.{h,cpp}`, `Core/MemFault.{h,cpp}` | `Memory::base`, `Memory::blockShadow`, `MEMVIEW32_MASK`, `BLOCK_SHADOW_ENTRY_MASK` | Masked 1 GB fastmem arena, VRAM/kernel mirroring, O(1) JIT block lookup, VEH fault recovery |
| **Timing & Pacing** | `Core/CoreTiming.{h,cpp}`, `Core/FrameTiming.{h,cpp}`, `Core/HW/Display.{h,cpp}` | `CPU_HZ`, `usToCycles`, `CoreTiming::Advance` | Exact variable-clock cycle scheduler, VBlank interrupts, host frame pacing |
| **HLE Kernel & NIDs** | `Core/HLE/HLE.{h,cpp}`, `HLETables.{h,cpp}`, `sceKernelThread.{h,cpp}`, `ReplaceTables.{h,cpp}` | `HLEFunction`, `HLEFunc`, `PSPThreadContext` | 32-bit SHA-1 NID syscall dispatch, cooperative/preemptive guest threads, native C-lib replacement |
| **Audio & Codecs** | `Core/HW/SasAudio.{h,cpp}`, `SasReverb.{h,cpp}`, `MediaEngine.{h,cpp}`, `Atrac3Standalone.{h,cpp}`, `StereoResampler.{h,cpp}` | `SasAudio`, `PSP_SAS_VOICES_MAX` (32), `SasADSRCurveMode` | 32-voice VAG/ADPCM/ADSR synth, ATRAC3+/AVC HLE decoding, stereo resampling |
| **GPU Frontend** | `GPU/GPUCommon.{h,cpp}`, `GPU/GPUCommonHW.{h,cpp}`, `GPU/GPUState.{h,cpp}` | `GPUCommon`, `GEState::cmdmem[256]`, `DisplayList`, `ProcessDLQueue`, `FastRunLoop` | GE display-list queue, 256-register state diffing, draw batching |
| **JIT Vertex Decoder** | `GPU/Common/VertexDecoderCommon.{h,cpp}`, `VertexDecoderX86.cpp`, `VertexDecoderArm64.cpp` | `VertexDecoder` | Dynamically compiles native vertex-unpacking loops per `GE_CMD_VERTEXTYPE` |
| **Shader Generation** | `GPU/Common/ShaderId.{h,cpp}`, `VertexShaderGenerator.{h,cpp}`, `FragmentShaderGenerator.{h,cpp}`, `Common/GPU/ShaderTranslation.{h,cpp}` | `VShaderID`, `FShaderID`, `ShaderWriter` | Translates fixed-function `GEState` bitfields to GLSL/SPIR-V/HLSL/MSL |
| **Graphics RHI** | `Common/GPU/thin3d.{h,cpp}`, `GPU/Vulkan/*`, `GPU/D3D11/*` | `Draw::DrawContext` | MIT-licensed thin wrapper over Vulkan, D3D11, OpenGL/GLES, and Metal |
| **Save-States & Rewind** | `Core/SaveState.{h,cpp}`, `Core/SaveStateRewind.{h,cpp}`, `Core/Replay.{h,cpp}` | `SaveState`, `PointerWrap` | Deterministic full-machine serialization, in-memory rewind ring buffer, input replay |

---

## 2. End-to-End Execution Trace: MIPS IR JIT → HLE Syscall → GE Display List → Vulkan

1. **Block Lookup & IR Compilation (`Core/MemMap.h` → `Core/MIPS/IR/` → `X64IRJit`):**
   - The dispatcher reads `Memory::GetBlockShadowEntry(mips.pc)`.
   - On a miss (`0`), `IRFrontend` decodes MIPS32R2 + VFPU instructions up to the next branch/syscall, eliminates delay slots and `vpfxs`/`vpfxt`/`vpfxd` prefix hazards into linear `IROp`s, runs `IRPassSimplify`, and `X64IRJit` emits x86-64 machine code (mapping 4-float VFPU vectors to XMM registers) and records the block handle in `blockShadow`.
2. **HLE Syscall & Display-List Submission (`Core/HLE/sceGe.cpp`):**
   - Guest code populates a GE display list in main RAM (`Memory::base + addr`), flushes dcache (`sceKernelDcacheWritebackRange`), and invokes `sceGeListEnQueue` via a NID-linked `syscall`.
   - `HLE` dispatches directly into C++ `sceGeListEnQueue()`, which appends the list to `GPUCommon::dlQueue` and calls `ProcessDLQueue()`.
3. **Display-List Parsing & JIT Vertex Unpacking (`GPU/GPUCommon.cpp` → `VertexDecoderX86.cpp`):**
   - `FastRunLoop()` updates `GEState::cmdmem[256]` and dirty flags until `GE_CMD_PRIM` fires.
   - `DrawEngineCommon` looks up the cached `VertexDecoder` compiled for the current `GE_CMD_VERTEXTYPE` and runs the JIT-compiled x64 unpacker directly over guest memory to fill a streaming host vertex buffer.
4. **Dynamic Shader Generation & `thin3d` Draw (`ShaderId` → `thin3d` → `GPU/Vulkan/`):**
   - `VShaderID` / `FShaderID` hash the active fixed-function state (lighting, skinning, fog, alpha/color test). On a cache miss, `VertexShaderGenerator` / `FragmentShaderGenerator` emit GLSL → `glslang` → SPIR-V → Vulkan PSO.
   - `thin3d` binds textures from `TextureCacheCommon` (depalettizing CLUT textures via `DepalettizeShaderCommon` if needed) and submits the draw to the active `VirtualFramebuffer`.
5. **VBlank & Frame Present (`Display.cpp` → `CoreTiming`):**
   - When `downcount` hits zero at the 59.94 Hz VBlank event, `Display` fires VBlank interrupts, wakes threads blocked on `sceDisplayWaitVblankStart`, and presents the swapchain frame via `PresentationCommon`.

---

## 3. Signature Engineering Patterns in PPSSPP

1. **IR-First Multi-Target JIT:** Solves ISA quirks (delay slots, VFPU prefixes) once in a portable IR, unlocking both multi-architecture JITs and a fast `IRInterpreter` fallback.
2. **Flat `blockShadow` Array:** Unifies O(1) indirect-jump JIT lookup and `ReplaceTables` native function hooking in a single masked memory load.
3. **JIT-Compiled Vertex Decoders:** Eliminates CPU bottlenecks on legacy fixed-function consoles with quirky packed vertex formats.
4. **Clean `PointerWrap` Serialization:** Every subsystem (`MIPSState`, `CoreTiming`, `GEState`, `SasAudio`, `HLE`) implements `DoState(PointerWrap &p)`, enabling deterministic save-states and live rewind with minimal boilerplate.
