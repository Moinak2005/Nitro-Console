# 02 — CPU Architecture: Hypervisor Virtualization & Software JIT (xemu / Original Xbox)

## 1. Target CPU: Custom Intel Pentium III (733 MHz, 32-Bit x86)

- **ISA:** 32-bit **IA-32 (x86)** with MMX, SSE (128-bit `XMM0`–`XMM7`), x87 FPU, `RDTSC`, `CPUID`, and standard protected-mode segmentation/paging (`CR0`–`CR4`, GDT, IDT, TSS, 4 KB/4 MB page tables).
- **Xbox-Specific Simplifications:**
  - Single-core, single-thread CPU running at 733 MHz.
  - Retail games run in **Ring 0 (Kernel Mode)** alongside the Xbox Kernel in a single flat 32-bit address space—there is no Ring 3 process isolation between the game executable (`.xbe`) and the OS kernel!
  - Uses standard x86 Port I/O (`IN`/`OUT` instructions) for legacy PC chipset registers (`0xCF8`/`0xCFC` PCI config, `0x1F0` IDE, `0xC000` SMBus, `0x8000` ACPI, `0x20`/`0xA0` PIC, `0x40` PIT).

---

## 2. Dual CPU Execution Backends in xemu (`accel/`)

Because xemu is built atop QEMU's accelerator abstraction (`accel/accel-system.c`), it cleanly separates the **Xbox hardware machine** (`hw/xbox/`) from **how x86 instructions execute**:

### A. Hardware-Assisted Virtualization (Primary Fast Path)
- **Supported Hypervisors (`accel/`):**
  - **Windows:** **WHPX** (Windows Hypervisor Platform) / **MSHV** (`accel/mshv/`).
  - **Linux:** **KVM** (`accel/kvm/`).
  - **macOS:** **HVF** (Hypervisor.framework, `accel/hvf/`).
- **How It Works:**
  - The host hypervisor maps the Xbox's 64/128 MB guest physical RAM into Second-Level Address Translation (**EPT / NPT**).
  - Guest x86 instructions (including SSE, FPU, branches, and RAM loads/stores) execute **directly on the host silicon at native hardware speed**.
  - **VM Exits (Traps):** The CPU exits to xemu only when the guest executes:
    1. **MMIO accesses** to unmapped EPT pages (NV2A `0xFD000000`, MCPX APU `0xFE800000`, NVNet `0xFEF00000`, USB OHCI `0xFED00000`).
    2. **Port I/O (`IN`/`OUT`)** to PCI/IDE/SMBus/ACPI/PIC/PIT ports.
    3. **`HLT`**, interrupt injection (`PIC` IRQ), or `CPUID` / MSR reads.

### B. Tiny Code Generator — TCG (`accel/tcg/`)
- **Role:** Portable software dynamic recompiler used when hardware virtualization is unavailable (e.g., nested VMs, ARM64 hosts, or debugging).
- **Pipeline:** Translates x86 guest basic blocks into QEMU's portable **TCG IR**, runs register allocation, and emits host x86-64/ARM64 machine code with a software **SoftMMU TLB** for x86 paging and MMIO dispatch.

---

## 3. Secondary CPUs: Dual Motorola DSP56300 Audio DSPs (`hw/xbox/mcpx/apu/dsp/`)

While the main CPU is x86, the MCPX APU contains **two programmable 24-bit fixed-point Motorola DSP56300 cores**—the **Global Processor (GP)** and **Encode Processor (EP)**:
- **Execution (`hw/xbox/mcpx/apu/dsp/dsp.c`, `dsp_jit.c`, `dsp_c.c`, `interp/`):**
  - Emulates the DSP56300's Harvard memory spaces (`P:` program, `X:`/`Y:` dual data memory), 56-bit accumulators (`A`, `B`), circular address-generation units, and DMA engine (`dsp_dma.c`).
  - Uses a dedicated **DSP JIT (`dsp_jit.c`)** with an interpreter fallback (`interp/`) so real-time audio effects mixing runs without bottlenecking the main CPU.

---

## 4. Nitro Console CPU Architecture Takeaway

For Nitro Console (a Windows x86-64 application), **Windows Hypervisor Platform (`WHPX`)** is a massive win for `Nitro.Xbox`:
- Instead of writing and maintaining a complex x86-32→x86-64 software JIT (and all x87 80-bit FPU / x86 flag / segment quirks), `Nitro.Xbox` can use Microsoft's built-in **WHPX API (`WinHvPlatform.dll`)**—requiring zero third-party kernel drivers and zero GPL code—for near-native Pentium III execution, paired with a lightweight fallback interpreter/JIT only if WHPX is disabled in Windows Features.
