# 07 — Source Code Deep-Dive & Execution Trace (Xenia)

**Analyzed Commit:** `95a5c3ee250f80c3b9d139658649d9ffb6db3eec` (`2026-02-18`)

---

## 1. Master Source-to-Subsystem Reference Map

| Subsystem | Verified File Path | Key Classes / Symbols | Responsibility & Interactions |
| :--- | :--- | :--- | :--- |
| **Emulator Root** | `src/xenia/emulator.{h,cc}` | `Emulator` | Owns `Memory`, `Processor`, `GraphicsSystem`, `AudioSystem`, `KernelState`, `VirtualFileSystem` |
| **Multi-Heap Memory** | `src/xenia/memory.{h,cc}`, `cpu/mmio_handler.{h,cc}` | `Memory`, `virtual_membase_`, `physical_membase_`, `VirtualHeap`, `PhysicalHeap` (`vA0000000`/`vC0000000`/`vE0000000`) | 4 GB aliased virtual space + 512 MB physical backing + VEH MMIO/write-watch traps |
| **PowerPC64 + VMX128** | `src/xenia/cpu/ppc/{ppc_context.h,ppc_frontend.*,ppc_hir_builder.*,ppc_scanner.*,ppc_emit_*.cc}` | `PPCContext_s` (`r[32]`, `f[32]`, `v[128]`), `PPCFrontend` | Decodes Xenon PowerPC64 + VMX128 and lifts functions into HIR |
| **HIR & Compiler Passes** | `src/xenia/cpu/hir/{hir_builder.*,block.*,instr.*,value.*,opcodes.inl}`, `cpu/compiler/passes/*.{h,cc}` | `HIRBuilder`, `ContextPromotionPass`, `MemorySequenceCombinationPass`, `RegisterAllocationPass` | SSA-style custom IR with 13 modular optimization passes |
| **x64 JIT Backend** | `src/xenia/cpu/backend/{backend.*,code_cache.h}`, `backend/x64/*`, `cpu/entry_table.*` | `Backend`, `CodeCache`, `EntryTable` | Lowers HIR to x86-64/AVX machine code via Xbyak |
| **Xenos Command Processor** | `src/xenia/gpu/{command_processor.*,packet_disassembler.*,register_file.*,ucode.*}` | `CommandProcessor`, `ExecutePacketType0..3`, `XE_SWAP` | Parses ATI PM4 packets from ring buffer and drives GPU state/draws |
| **Direct Binary Shaders** | `src/xenia/gpu/{shader_translator.*,dxbc_shader_translator*,spirv_shader_translator*,spirv_builder.*,shader_interpreter.*}` | `DxbcShaderTranslator`, `SpirvShaderTranslator`, `ShaderInterpreter` | Translates Xenos VLIW microcode directly to binary DXBC (D3D12) or binary SPIR-V (Vulkan) |
| **EDRAM & Shared Memory** | `src/xenia/gpu/{shared_memory.*,render_target_cache.*,texture_cache.*}`, `gpu/{d3d12,vulkan}/*` | `SharedMemory`, `RenderTargetCache`, `DeferredCommandList` | 512 MB GPU `ByteAddressBuffer` mirror, 10 MB EDRAM ROV/RT cache, disk PSO cache |
| **HLE Kernel & Loader** | `src/xenia/kernel/{kernel_state.*,xthread.*,xobject.*,xboxkrnl/*,xam/*}`, `cpu/{xex_module.*,export_resolver.*,lzx.*}` | `KernelState`, `XThread`, `XexModule`, `ExportResolver` | Zero-BIOS HLE `xboxkrnl`/`xam` ordinal dispatch & `.xex` LZX loader |
| **XMA Audio** | `src/xenia/apu/{audio_system.*,xma_decoder.*,xma_context.*,xaudio2/*,sdl/*}` | `AudioSystem`, `XmaDecoder` | 256-context XMA1/XMA2 hardware audio decoding & 48 kHz XAudio2/SDL output |
| **Clock & VFS / HID** | `src/xenia/base/clock.h`, `src/xenia/vfs/*`, `src/xenia/hid/*` | `xe::Clock` (`host_tick_count_raw`) | 50 MHz Xenon timebase, `.iso`/`STFS` VFS, XInput controller mapping |

---

## 2. End-to-End Execution Trace: `.xex` Boot → HIR x64 JIT → PM4 → Direct DXBC/SPIR-V → D3D12/Vulkan

1. **Boot & `.xex` Loading (`emulator.cc` → `xex_module.cc` → `export_resolver.cc`):**
   - `XexModule` decompresses (`lzx.cc`) and maps the `.xex` into `Memory` (`virtual_membase_`), resolves `xboxkrnl`/`xam` ordinal imports, and launches the entry `XThread`.
2. **Function-Level HIR Compilation (`ppc_scanner.cc` → `compiler/passes/` → `backend/x64/`):**
   - On first call to a guest function, `PPCFrontend` lifts PowerPC64 + VMX128 instructions into HIR, runs `ContextPromotionPass`, `ConstantPropagationPass`, `MemorySequenceCombinationPass`, `DeadCodeEliminationPass`, and `RegisterAllocationPass`, emits x86-64/AVX machine code into `CodeCache`, and registers it in `EntryTable`.
3. **PM4 Submission & Shared Memory Sync (`mmio_handler.cc` → `command_processor.cc`):**
   - Guest Direct3D 9 writes PM4 packets into the ring buffer in `vC0000000` (write-combined physical alias) and pokes `CP_RB_WPTR` MMIO.
   - `CommandProcessor` parses `Type0`/`Type3` packets, synchronizes dirty 4 KB pages from `physical_membase_` into the GPU `SharedMemory` buffer, and dispatches draws.
4. **Direct Binary Shader Translation & EDRAM ROV (`dxbc_shader_translator*` / `spirv_shader_translator*`):**
   - On a shader miss, Xenia decodes Xenos 96-bit VLIW microcode directly into **binary DXBC** (D3D12) or **binary SPIR-V** (Vulkan)—no text GLSL/HLSL compiler invoked—binding the 10 MB EDRAM ROV buffer (`d3d12_render_target_cache.cc`) or host render targets.
5. **Resolve, Swap & Audio (`XE_SWAP`, `XmaDecoder`):**
   - On `XE_SWAP`, `CommandProcessor` resolves the EDRAM frontbuffer into the swapchain and presents; concurrently, `XmaDecoder` decodes XMA streams and `AudioSystem` delivers 48 kHz PCM to XAudio2.
