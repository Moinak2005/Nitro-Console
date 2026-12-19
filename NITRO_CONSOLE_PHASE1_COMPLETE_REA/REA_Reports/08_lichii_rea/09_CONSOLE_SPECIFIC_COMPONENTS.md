# 09 — Console-Specific Components (Category 2 & Switch-Specific Category 3)

Everything in this document is strictly unique to the **Nintendo Switch (Tegra X1 / Horizon OS)** and must remain isolated inside Nitro Console's `Nitro.Switch` hardware profile—loaded **only** when the user launches a Nintendo Switch title.

---

## 1. Category 2 — Switch-Specific Hardware & OS Components

### A. Tegra X1 ARMv8-A Platform Details (`hardware_properties.h`)
- **AArch64 + AArch32 NEON ISA Frontend:** ARMv8 instruction decoding, `TPIDR_EL0`/`TPIDRRO_EL0` TLS register conventions, 19.2 MHz `CNTPCT_EL0` counter, and 4-core (or 6-core NX2) affinity mapping.

### B. NVIDIA Tegra X1 Maxwell GPU & 40-Bit GMMU (`src/video_core/`)
- **40-Bit GPU Page Tables (`video_core/memory_manager.h`, `pte_kind.h`):** Maxwell sparse GPU virtual-to-physical translation and Tegra **Block-Linear GOB (Group of Bytes)** 2D/3D texture tiling layouts.
- **Maxwell Sub-Engines (`engines/`):** Exact class registers for `Maxwell3D`, `KeplerCompute` (`QMD` Queue Meta Data), `MaxwellDMA`, `Fermi2D`, `KeplerMemory`, and `Host1x` NVDEC syncpoints.
- **Maxwell SASS Microcode Frontend (`shader_recompiler/frontend/`):** Decoding 64-bit Maxwell SASS instructions, scheduling control words, bindless texture descriptors (`nvn_storage_descriptor.h`), and shader program headers (`program_header.h`).
- **MME Macro Engine (`macro.h`, `macro_turing.h`):** NVIDIA's programmable command-processor macro bytecode used heavily by Nintendo's NVN graphics API.

### C. Horizon OS HLE Microkernel & CMIF Services (`src/core/hle/`)
- **Horizon SVC ABI:** Exact 64-bit/32-bit `SVC` numbers (`svcSetHeapSize`, `svcMapMemory`, `svcCreateThread`, `svcWaitSynchronization`, `svcArbitrateLock`, `svcSendSyncRequest`).
- **CMIF Service Protocols (`src/core/hle/service/`):** Exact binary layouts for `nvdrv`, `vi`, `am`, `apm`, `hid` (Joy-Con/Pro/Touch/Gyro/HD Rumble), `audren`/`audout`/`audin`, `fs` (`RomFS`/`SaveData`), `acc`, `ldn`, `nfc`, `mii`.
- **Switch Container Formats (`src/core/file_sys/`):** `NSO`, `NRO`, `NPDM`, `RomFS`, `NCA`, `NSP`, `XCI` (with user-supplied keys only).

### D. Switch ADSP Audio Renderer & Opus (`src/audio_core/`)
- **ADSP `AudioRenderer` Command-List Protocol:** Exact 5 ms (240-sample @ 48 kHz) Horizon OS audio command structures (voice info, biquads, aux/reverb/delay effects, mix stages) and hardware Opus framing.

---

## 2. Switch-Specific Category 3 — Console-Bound Optimizations

1. **MME Macro JIT (`macro_turing_jit.h`):** Compiles hot NVN GPU command macros to x86-64 so indirect draw/state-setup loops run at native CPU speed instead of interpreting macro opcodes per draw.
2. **Global-Memory-to-SSBO Resolution (`global_memory_to_storage_buffer_pass.cpp`):** Rewrites Maxwell 64-bit raw GPU pointer arithmetic inside shaders into bound Vulkan storage buffers, enabling massive host GPU performance gains.
3. **GPU Thread Split (`gpu_split.h`, `gpu_thread.h`):** Splits GPFIFO command parsing from Vulkan recording/submission for smoother frame pacing on heavy titles.
4. **AArch64 AOT Module Pre-Compilation (`2dada099`):** Compiles mapped `main`/`subsdk` NSOs on x64 before first frame, eliminating in-game JIT compilation spikes.
