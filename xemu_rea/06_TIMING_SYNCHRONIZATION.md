# 06 — System Timing & Synchronization (xemu / Original Xbox)

## 1. Host Wall-Clock Virtualization Timing Model

Because xemu runs the Original Xbox CPU natively under a **hardware hypervisor** (WHPX/KVM/HVF) rather than counting instructions in a software cycle loop, its timing model is **wall-clock virtualized** (similar in spirit to RPCS3's `HostTimebase`, with PC hardware timers):

| Timer Source | Hardware Rate | xemu Emulation (`hw/xbox/`) |
| :--- | :--- | :--- |
| **Pentium III `RDTSC`** | 733.33 MHz | Virtualized/scaled from host monotonic clock (or KVM/WHPX TSC offset) |
| **8254 PIT (`i8254`)** | 1.193182 MHz (Xbox uses 1.125 MHz crystal quirk; 1000 Hz OS tick) | QEMU host-timer-backed PIT raising IRQ0 on the Xbox Kernel tick |
| **ACPI PM Timer (`acpi_xbox.c`)** | 3.579545 MHz | Computed lazily on port read from host monotonic nanoseconds |
| **NV2A `PTIMER` (`ptimer.c`)** | Variable numerator/denominator PLL (~233 MHz base) | Computed lazily from host monotonic clock + alarm callback for GPU timer IRQs |
| **NV2A `PCRTC` VBlank (`pcrtc.c`)** | 59.94 Hz (NTSC) / 50 Hz (PAL) | Periodic host timer firing `PCRTC` VBlank IRQ (`nv2a_update_irq`) and updating Conexant video-encoder field counter |
| **MCPX APU Audio Frame (`apu.c`)** | 48 kHz (256-sample / 5.33 ms frames) | Dedicated APU thread waking periodically to mix `VP` + `GP`/`EP` DSP56300 and trigger `ACI` DMA IRQs |

---

## 2. Multi-Threaded Architecture & Synchronization Boundaries

xemu splits Original Xbox execution across **four primary concurrent host threads**:
1. **vCPU Thread (WHPX / KVM / HVF / TCG):** Executes guest Pentium III code; exits to the emulator on MMIO/PIO traps to dispatch register reads/writes under device locks.
2. **NV2A `PFIFO` / `PGRAPH` Thread (`pfifo.c`, `pgraph.c`):** Asynchronously drains GPU push-buffers from shared 64 MB UMA RAM, compiles/binds Vulkan/GL shaders, and presents frames.
3. **MCPX APU Thread (`apu.c`, `vp.c`, `dsp_jit.c`):** Runs the 256-voice processor and dual Motorola DSP56300 cores independently at 48 kHz frame intervals, delivering AC'97 interrupts back to the vCPU.
4. **Main I/O & Timer Loop (QEMU Event Loop):** Drives PIT/RTC/VBlank timers, IDE/DVD async reads, USB OHCI (`XID`) polling, and `NVNet` Ethernet packets.

### Key Synchronization Challenges
- **CPU ↔ NV2A UMA Hazards:** When the CPU writes directly to a UMA address currently cached as an NV2A texture or render target—or reads back an NV2A occlusion query (`pgraph/vk/reports.c`) or framebuffer—xemu synchronizes the vCPU and `PGRAPH` thread via dirty-page tracking and condition-variable fences.
- **IRQ Delivery (`nv2a_update_irq`, 8259A PIC):** Hardware devices assert IRQ lines atomically; the hypervisor injects pending IRQs into the vCPU at the next interruptible window (`WHvRequestInterrupt` on Windows WHPX).
- **VM State Snapshots:** Because all threads coordinate through QEMU's BQL / pause barriers, pausing the vCPU, draining `PFIFO`, and quiescing the APU thread yields clean full-VM save-states (RAM + CPU regs + NV2A + APU + IDE/SMBus state).

---

## 3. Nitro Console Timing Takeaway

Original Xbox confirms that Nitro Console's **`HostTimebase`** (introduced during the RPCS3 analysis) generalizes cleanly to **hypervisor-accelerated consoles** as well:
- Lazy monotonic clock calculations for `RDTSC`, ACPI PM Timer, and `PTIMER` eliminate timer-polling overhead.
- Periodic VBlank (59.94 Hz) and Audio (48 kHz / 5.33 ms) callbacks integrate directly with Nitro's `Nitro.Timing::HostTimebase` and `Nitro.Audio` pipeline.
