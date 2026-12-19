# 05 — Hardware Devices, MCPX APU & LLE Boot Architecture (xemu / Original Xbox)

## 1. NVIDIA MCPX APU Audio Subsystem (`hw/xbox/mcpx/apu/`, `aci.c`)

The Original Xbox features one of the most sophisticated console audio chips ever built—the **MCPX APU (SoundStorm)**, emulated at full hardware register level in xemu:

1. **Voice Processor (`hw/xbox/mcpx/apu/vp/vp.c`, `adpcm.h`, `hrtf.h`, `svf.h`):**
   - Processes up to **256 2D voices** or **64 3D hardware-spatialized voices** simultaneously from UMA RAM.
   - Implements hardware **Xbox ADPCM** decoding (`adpcm.h`), pitch resampling, envelope generators, resonant **State-Variable Filters (`svf.h`)**, and real-time 3D **HRTF** binaural filtering (`hrtf.h`).
2. **Global Processor (`GP`) & Encode Processor (`EP`) (`hw/xbox/mcpx/apu/dsp/gp_ep.c`, `dsp.c`, `dsp_jit.c`, `dsp_dma.c`):**
   - Two programmable **24-bit Motorola DSP56300** cores running Xbox audio DSP microcode loaded by games/DirectSound:
     - `GP` applies real-time reverb, I3DL2 environmental effects, EQ, and multi-channel downmixing.
     - `EP` handles Dolby Digital (AC-3) / multi-channel encoding and mixes into the final output buffers.
3. **AC'97 Audio Codec Interface (`hw/xbox/mcpx/aci.c`):**
   - Streams final 48 kHz PCM/SPDIF DMA descriptors out to the host audio backend.

---

## 2. PC-Derived Chipset, Storage & Peripherals (`hw/xbox/`)

| Device | Verified Source Files | Hardware Behavior & Role |
| :--- | :--- | :--- |
| **PCI Bridge & Southbridge** | `xbox_pci.{h,c}`, `acpi_xbox.{h,c}`, `lpc47m157.c` | PCI device enumeration (Host Bridge, AGP/NV2A, MCPX ISA/ACPI/SMBus/USB/IDE/APU/NVNet), ACPI power/PM timer |
| **SMBus & System Management Controller** | `amd_smbus.{h,c}`, `smbus_xbox_smc.c`, `smbus_adm1032.c`, `smbus_storage.c` | Controls power/eject/LED ring, DVD tray state, AV-pack cable detection, fan/temperature sensors, and 256-byte serial **EEPROM** |
| **Video Encoders (SMBus)** | `smbus_cx25871.c`, `smbus_fs454.c`, `smbus_xcalibur.c` | Emulates Conexant CX25871, Focus FS454, and Xcalibur TV encoders (480i/480p/720p/1080i mode detection & field counter) |
| **EEPROM Generator** | `eeprom_generation.{h,c}` | Generates a clean, valid 256-byte virtual Xbox EEPROM (region, video mode, MAC address, HDD key) so users don't have to dump one just to test |
| **IDE/ATA Storage** | `xbox.c` (`MAX_IDE_BUS = 2`, `hw/ide/pci.h`) | Primary Master = virtual **FATX Hard Disk** (`qcow2`/raw); Primary Slave = **DVD-ROM** reading `.xiso` disc images |
| **USB OHCI & XID Gamepads** | `xid.{h,c}`, `xid-gamepad.c`, `xblc.c` | Emulates Xbox's proprietary USB-based **XID** protocol (Duke / Controller S with pressure-sensitive face buttons, analog triggers, dual-motor rumble, and Xbox Live Communicator headset) |
| **NVNet Ethernet** | `hw/xbox/mcpx/nvnet/nvnet.c`, `nvnet_regs.h` | Emulates the onboard 10/100 Mbps NVIDIA Ethernet MAC for LAN System Link and community replacement servers (Insignia) |

---

## 3. Full LLE Power-On & Boot Architecture (`hw/xbox/xbox.c`)

Unlike PPSSPP and Dolphin (which boot games with HLE kernels and zero firmware), xemu executes the **real Original Xbox power-on sequence from reset vector `0xFFFFFFF0`**:

1. **MCPX Boot ROM (512 Bytes, User-Supplied):**
   - Mapped at the top of the 32-bit address space (`0xFFFFFE00`–`0xFFFFFFFF`) on reset.
   - Initializes CPU/chipset registers, decrypts/decompresses the second-stage bootloader (`2BL`) from the Flash BIOS ROM (`0xFF000000`), and hides itself once boot hands off.
2. **Flash BIOS ROM (`0xFF000000`, 256 KB–1 MB, User-Supplied):**
   - `xbox_flash_init()` (`hw/xbox/xbox.c`) loads the user-supplied BIOS image (e.g., legally dumped retail BIOS or open-source clean-room **Cromwell** BIOS).
   - The BIOS initializes NV2A, MCPX, SMBus, EEPROM settings, and IDE drives, mounts the **Xbox Kernel** in RAM, plays the boot animation, and launches either the Dashboard from the virtual FATX HDD or `default.xbe` from the mounted DVD-ROM (`.xiso`).
3. **Legal & Clean-Room Boundary for Nitro Console:**
   - Nitro Console must **never** bundle Microsoft's proprietary MCPX Boot ROM, retail Xbox BIOS, or Xbox Dashboard HDD images.
   - Instead, Nitro Console should expose a clean user-supplied firmware setup (MCPX ROM + BIOS ROM + virtual FATX HDD creator + auto-generated clean EEPROM) while also supporting open-source Cromwell BIOS for homebrew verification.
