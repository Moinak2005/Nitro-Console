# 09 — Console-Specific Components (Category 2 & Xbox-Specific Category 3)

Everything in this document is strictly unique to the **Microsoft Original Xbox** and must remain isolated inside Nitro Console's `Nitro.Xbox` hardware profile—initialized **only** when the user launches an Original Xbox title.

---

## 1. Category 2 — Original Xbox-Specific Hardware Components

### A. NVIDIA NV2A GPU Architecture (`hw/xbox/nv2a/`)
- **Hardware Register Blocks:** Exact BAR0 (`0xFD000000`) register maps for `PMC`, `PFIFO` (`RAMHT`/`RAMFC`/`RAMIN`, `DMAObject`), `PGRAPH` (Kelvin 3D class `0x0097` methods), `PFB` (hardware tile regions), `PCRTC`, `PTIMER`, `PRAMDAC`, and `PVIDEO`.
- **NV2A Programmable Vertex Shaders (`vsh-prog.c`):** 128-bit VLIW microcode (136 instructions, parallel MAC + ILU units, 192 constants) + NV2A fixed-function T&L (`vsh-ff.c`).
- **NV2A Texture Shaders & 8-Stage Register Combiners (`psh.c`):** 4 dependent/bump texture shader stages + 8-stage NVIDIA Register Combiners (`AB + CD` mux/dot products) + final combiner.
- **NV2A Legacy Primitives & Swizzling:** `QUADS`/`POLYGON`/`LINE_LOOP` geometry emulation (`geom.c`), morton-swizzled 2D/3D textures (`swizzle.c`), and S3TC/DXT handling.

### B. NVIDIA MCPX APU & Dual Motorola DSP56300 (`hw/xbox/mcpx/apu/`, `aci.c`)
- **Voice Processor (`vp/`):** Exact Xbox 256-voice descriptor layout in UMA RAM, **Xbox ADPCM** codec (`adpcm.h`), State-Variable Filters (`svf.h`), and 3D **HRTF** tables (`hrtf.h`).
- **Dual Motorola DSP56300 Cores (`dsp/`):** Complete 24-bit fixed-point DSP56300 ISA (`P:`/`X:`/`Y:` Harvard memory, 56-bit accumulators, circular addressing, `dsp_dma.c`) powering the Global Processor (`GP`) and Encode Processor (`EP`).
- **AC'97 Audio Codec Interface (`aci.c`):** Exact MCPX PCM/SPDIF buffer descriptor list format.

### C. Xbox-Specific Chipset, SMBus & Peripherals (`hw/xbox/`)
- **SMBus Devices:** Xbox System Management Controller (`smbus_xbox_smc.c` — LED ring, tray state, AV-pack ID), Conexant CX25871 / Focus FS454 / Xcalibur video encoders (`smbus_cx25871.c`, `smbus_fs454.c`, `smbus_xcalibur.c`), ADM1032 temp sensor, and 256-byte **Xbox EEPROM** layout (`eeprom_generation.c`).
- **USB XID Protocol (`xid.c`, `xid-gamepad.c`, `xblc.c`):** Original Xbox Duke / Controller S HID report layout (analog face buttons, dual triggers, rumble, communicator).
- **NVNet Ethernet (`hw/xbox/mcpx/nvnet/`):** NVIDIA nForce MAC register & descriptor ring format.
- **Storage Formats:** `.xiso` optical disc format and **FATX** virtual hard-disk partitioning (`C:`, `E:`, `X:`, `Y:`, `Z:`).

---

## 2. Original Xbox-Specific Category 3 — Console-Bound Optimizations

1. **Motorola DSP56300 Dynamic Recompiler (`dsp_jit.c`):** Compiles hot DSP56300 audio microcode blocks to x86-64 so complex 3D reverb and AC-3 mixing run in < 1 ms per 5.33 ms audio frame.
2. **NV2A Register-Combiner Dead-Stage Elimination (`pgraph/glsl/psh.c`):** Prunes unused combiner stages and constant inputs before emitting GLSL/SPIR-V, drastically shrinking fragment shader size and compilation time.
3. **NV2A Geometry-Shader / Primitive Expansion Cache (`geom.c`):** Fast-paths triangle lists/strips without geometry shaders and invokes quad/polygon expansion only when games actually submit legacy NV2A primitive topologies.
4. **SMBus & `PTIMER` Lazy Register Evaluation:** Avoids continuous background polling timers for rarely read sensors/clocks, computing exact values only on guest port/MMIO reads.
