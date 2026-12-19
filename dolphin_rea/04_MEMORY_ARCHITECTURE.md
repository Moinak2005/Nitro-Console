# 04 — Memory Architecture & Dual-View Fastmem (Dolphin / GameCube & Wii)

## 1. Physical Memory Layout (GameCube & Wii)

| Physical Address Range | Size | Hardware Region | Console |
| :--- | :--- | :--- | :--- |
| `0x00000000` – `0x017FFFFF` | 24 MB | **MEM1 (Main 1T-SRAM)** | GameCube & Wii |
| `0x08000000` – `0x083FFFFF` | 4 MB | **EFB (Embedded Framebuffer)** | Direct CPU peek/poke window |
| `0x0C000000` – `0x0C00FFFF` | 64 KB | **Flipper / Hollywood MMIO** (`CP`, `PE`, `VI`, `PI`, `MI`, `DSP`, `DVD`, `SI`, `EXI`, `AI`, `GPFifo` @ `0x0C008000`) | GameCube & Wii |
| `0x0D000000` – `0x0DFFFFFF` | 16 MB | **Hollywood / Starlet IPC & Wii MMIO** (`WII_IPC`, GPIO, AES, SHA-1, USB, SDIO) | Wii Only |
| `0x10000000` – `0x13FFFFFF` | 64 MB | **MEM2 (Main GDDR3 RAM)** | Wii Only |
| `0xE0000000` – `0xE0003FFF` | 16 KB | **L1 Locked Cache (LC)** | GameCube & Wii (DMA scratchpad) |
| **ARAM (Separate Bus)** | 16 MB | **Auxiliary RAM** (accessed via DSP DMA, not CPU-mapped) | GameCube Only |

### Virtual/Logical Addressing (PowerPC BATs & Page Tables)
- When `MSR.DR = 1` (standard runtime mode), PowerPC translates 32-bit effective addresses via **4–8 Data/Instruction Block Address Translation (DBAT/IBAT)** registers (typically mapping `0x80000000` cached and `0xC0000000` uncached to `0x00000000` MEM1, and `0x90000000`/`0xD0000000` to `0x10000000` MEM2).
- Select titles (notably *Star Wars Rogue Squadron II/III* and *The Legend of Zelda: Majora's Mask* VC) also enable **PowerPC Hashed Page Tables** (`MMU.cpp`) for demand-paged virtual memory (`FakeVMEM` / full MMU mode).

---

## 2. Dual 4 GB Virtual Arena (`Source/Core/Core/HW/Memmap.{h,cpp}`)

Dolphin's `Memory::MemoryManager` (owned by `Core::System`) reserves **two independent 4 GB host virtual address spaces** on 64-bit Windows/Linux/macOS:

1. **Physical View (`u8* m_physical_base`):**
   - Represents 32-bit CPU accesses when `MSR.DR = 0` (real mode) and DMA/device physical addresses (`0x00000000` = `MEM1`, `0x10000000` = `MEM2`).
2. **Logical View (`u8* m_logical_base`):**
   - Dynamically mirrors the active PowerPC **DBAT** mappings directly into host virtual memory using OS shared-memory views (`CreateFileMapping` + `MapViewOfFileEx` on Windows)!
   - Whenever the guest updates a `DBAT` register, Dolphin updates the virtual mappings inside `m_logical_base` via `UpdateLogicalMemory()`.
   - **Why It Matters:** `Jit64` executes `MSR.DR = 1` guest loads/stores as a **single direct host memory access (`[m_logical_base + guest_ea]`)** with zero software BAT lookup overhead!

---

## 3. MMIO Mapping & Backpatching (`Core/HW/MMIO.{h,cpp}`, `MMIOHandlers.h`, `Core/MemTools.cpp`)

- Unmapped/MMIO pages inside `m_physical_base` and `m_logical_base` remain `PAGE_NOACCESS`.
- When JIT code accesses `0xCC00xxxx` (MMIO) or `0xCC008000` (Gather Pipe), the VEH handler intercepts the access violation and invokes `Jit64::HandleFault()` → `BackPatch()`, rewriting that JIT instruction site to call `MMIO::Mapping::Read<T>` / `Write<T>` directly.
- `MMIO::Mapping` (`MMIOHandlers.h`) uses clean templated handler objects (`DirectRead`, `DirectWrite`, `ComplexRead`, `ComplexWrite`, `InvalidRead`, `Constant`) to route every 16-bit/32-bit register cleanly to `VI`, `PI`, `CP`, `PE`, `DSP`, `SI`, `EXI`, `AI`, `DVD`, and `WII_IPC`.

---

## 4. Nitro Console Memory Architecture Takeaway

Dolphin's **BAT-Mirrored Dual 4 GB Arena (`m_physical_base` + `m_logical_base`)** + **VEH JIT Backpatching** extends Nitro Console's `VirtualMemoryArena` to support **hardware MMU/BAT consoles** (GameCube/Wii, and later Nintendo Switch's 39-bit virtual space) at native fastmem speed without paying software-TLB penalties on every load/store.
