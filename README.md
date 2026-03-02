# iwlwifi-csi: Intel AX210 CSI Extraction Research

> **Kernel-level research into Channel State Information (CSI) extraction from Intel AX210 (Wi-Fi 6/6E) on Linux ARM64 (Raspberry Pi 5)**

## ⚠️ Status: Firmware-Blocked

**TL;DR:** The Intel AX210 firmware contains the API definitions for CSI (Channel State Information) collection via the `CHEST_COLLECTOR_FILTER_CONFIG_CMD`, and the firmware binary advertises `IWL_UCODE_TLV_CAPA_CSI_REPORTING` (capability bit 90). However, **all publicly available firmware versions (59–89) crash with `NMI_INTERRUPT_UMAC_FATAL` when this command is sent.** Intel has defined but not enabled this feature in consumer firmware.

This repository documents our complete research path, including working kernel patches, firmware analysis tools, and build instructions, so the community can build on this work.

---

## What We Found

### The Good News
- Intel's `iwlwifi` kernel driver defines a complete CSI collection API
- The `CHEST_COLLECTOR_FILTER_CONFIG_CMD` (Group `0x5`, CMD `0x14`) exists in the firmware command table
- `IWL_UCODE_TLV_CAPA_CSI_REPORTING` (capability bit 90) is **set to TRUE** in firmware binaries 86 and 89
- `CSI_CHUNKS_NOTIFICATION` (Group `0x8`, CMD `0xFB`) defines how CSI data would be delivered back to the host
- The `iwl_channel_estimation_cfg` struct provides fine-grained control: frame type filtering, rate filtering, timer/counter limits

### The Bad News
- Sending the CHEST command to the firmware causes an immediate **UMAC fatal error** and firmware restart
- This happens on all tested firmware versions (86, 89), in all modes (monitor, managed, associated)
- Even sending a zeroed-out struct (disable command) crashes the firmware
- This strongly suggests Intel has **disabled the CHEST collector handler in consumer firmware builds**

### Key Data Structures (from kernel source)

```c
/* Command: CHEST_COLLECTOR_FILTER_CONFIG_CMD = 0x14 (DATA_PATH_GROUP) */
struct iwl_channel_estimation_cfg {
    __le32 flags;              /* IWL_CHANNEL_ESTIMATION_ENABLE | TIMER | COUNTER */
    __le32 timer;              /* auto-disable after N microseconds */
    __le32 count;              /* auto-disable after N captured frames */
    __le32 rate_n_flags_mask;  /* rate filter mask */
    __le32 rate_n_flags_val;   /* rate filter value */
    __le32 reserved;           /* alignment */
    __le64 frame_types;        /* 64-bit bitmap of frame types to capture */
} __packed; /* CHEST_COLLECTOR_FILTER_CMD_API_S_VER_1 */

/* Response: CSI_CHUNKS_NOTIFICATION = 0xFB (LOCATION_GROUP) */
struct iwl_csi_chunk_notification {
    __le32 token;
    __le16 seq;
    __le16 ctl;
    __le32 size;
    u8 data[];  /* raw channel estimation matrix */
} __packed; /* CSI_CHUNKS_HDR_NTFY_API_S_VER_1/VER_2 */
```

---

## Repository Contents

```
├── README.md                      # This file
├── patches/
│   ├── apply_csi_patch.py         # Automated patch applicator
│   └── description.md             # Patch details and what each change does
├── scripts/
│   ├── build_module.sh            # Complete build script for patched iwlmvm
│   ├── load_module.sh             # Safe module load/unload script
│   └── test_csi.sh                # CSI activation test script
├── firmware-analysis/
│   ├── check_csi_capability.py    # Extract CSI capability bit from firmware binary
│   └── scan_firmware_commands.py  # Scan firmware for CHEST command patterns
├── docs/
│   ├── RESEARCH_LOG.md            # Detailed step-by-step research log
│   ├── DEBUGFS_MAP.md             # Complete iwlwifi debugfs file documentation
│   └── ALTERNATIVES.md            # Alternative approaches for Wi-Fi CSI
└── LICENSE
```

---

## Hardware & Software

| Component | Details |
|-----------|---------|
| SBC | Raspberry Pi 5 (8GB) |
| Wi-Fi Card | Intel AX210 (PCIe via M.2 adapter) |
| OS | Ubuntu 24.04.4 LTS (aarch64) |
| Kernel | 6.8.0-1048-raspi |
| Firmware | iwlwifi-ty-a0-gf-a0 versions 86 and 89 |
| Driver | iwlwifi + iwlmvm (patched) |

---

## Quick Start

### Prerequisites

```bash
sudo apt update
sudo apt install build-essential linux-headers-$(uname -r) linux-source-6.8.0 \
                 libssl-dev git python3 zstd
```

### 1. Check Your Firmware's CSI Capability

```bash
# Decompress your firmware
zstd -d /lib/firmware/iwlwifi-ty-a0-gf-a0-86.ucode.zst -o /tmp/fw.bin

# Run the capability checker
python3 firmware-analysis/check_csi_capability.py /tmp/fw.bin
```

### 2. Build the Patched Module

```bash
# Extract kernel source
cd ~
mkdir kernel-work && cd kernel-work
tar xjf /usr/src/linux-source-6.8.0/linux-source-6.8.0.tar.bz2

# Copy iwlwifi source for out-of-tree build
cp -r linux-source-6.8.0/drivers/net/wireless/intel/iwlwifi ~/iwl-build
cd ~/iwl-build

# Apply CSI patches
python3 /path/to/patches/apply_csi_patch.py

# Fix include paths for out-of-tree build
echo 'ccflags-y += -I$(src)/.. -I$(M)' >> mvm/Makefile

# Build
make -C /lib/modules/$(uname -r)/build M=$(pwd) modules
```

### 3. Load and Test

```bash
# Unload original modules
sudo rmmod iwlmvm
sudo rmmod iwlwifi

# Load patched modules
sudo insmod iwlwifi.ko
sudo rmmod iwlmvm 2>/dev/null  # remove auto-loaded original
sudo insmod mvm/iwlmvm.ko

# Verify CSI debugfs files exist
sudo ls /sys/kernel/debug/iwlwifi/0000:01:00.0/iwlmvm/csi_enabled
sudo ls /sys/kernel/debug/iwlwifi/0000:01:00.0/iwlmvm/csi_data

# Check CSI status
sudo cat /sys/kernel/debug/iwlwifi/0000:01:00.0/iwlmvm/csi_enabled

# Attempt to enable CSI (will fail with current consumer firmware)
echo "1" | sudo tee /sys/kernel/debug/iwlwifi/0000:01:00.0/iwlmvm/csi_enabled

# Check result
sudo dmesg | tail -5
```

### Expected Output (Consumer Firmware)

```
iwlwifi 0000:01:00.0: CSI collection ENABLED, frame_types=0xffffffffffffffff
iwlwifi 0000:01:00.0: 0x00000071 | NMI_INTERRUPT_UMAC_FATAL
iwlwifi 0000:01:00.0: FW error in SYNC CMD CHEST_COLLECTOR_FILTER_CONFIG_CMD
iwlwifi 0000:01:00.0: CSI config command failed: -5
```

---

## Debugfs Interface (When/If Firmware Support Becomes Available)

The patch adds two debugfs files:

### `csi_enabled` (read/write)

**Write:** Enable or disable CSI collection
```bash
# Enable with all frame types
echo "1" | sudo tee .../csi_enabled

# Enable with specific frame type bitmap
echo "1 0xFF" | sudo tee .../csi_enabled

# Disable
echo "0" | sudo tee .../csi_enabled
```

**Read:** Show collection status
```bash
sudo cat .../csi_enabled
# enabled: 1
# count: 1523      # total CSI frames received
# dropped: 0       # frames dropped (ring buffer full)
# pending: 12      # frames waiting to be read
```

### `csi_data` (read-only, binary)

Read raw CSI data. Each entry contains:

| Field | Type | Description |
|-------|------|-------------|
| timestamp_ns | u64 | Boot time in nanoseconds |
| token | u32 | CSI frame token |
| seq | u16 | Sequence number |
| ctl | u16 | Control flags (chunk index/count) |
| data_size | u32 | Size of CSI data following |
| data | u8[] | Raw channel estimation matrix |

Supports blocking reads (waits for data) and non-blocking mode (`O_NONBLOCK`).

---

## Firmware Capability Verification

We confirmed that **capability bit 90 (`IWL_UCODE_TLV_CAPA_CSI_REPORTING`) is set** in both firmware 86 and 89:

```
FW-86: byte[11]=0x0c, bit 2 = True → CSI_REPORTING = ACTIVE
FW-89: byte[11]=0x0c, bit 2 = True → CSI_REPORTING = ACTIVE
```

Despite this, the firmware's UMAC crashes when the CHEST_COLLECTOR command is received, indicating the capability flag is set but the actual handler code is either incomplete or disabled.

---

## What Would Need to Change

For this to work, one of the following would need to happen:

1. **Intel releases firmware with an active CHEST collector handler** — The API is already defined, the capability bit is set, and the kernel driver structures exist. Intel would just need to enable the handler in a firmware update.

2. **Intel open-sources the UMAC firmware** — Unlikely, but would allow the community to enable the CHEST collector directly.

3. **Someone reverse-engineers the firmware** — The UMAC binary could potentially be patched to enable the handler, but this is extremely difficult and legally questionable.

4. **PicoScenes adds ARM64 + AX210 support** — PicoScenes has demonstrated CSI extraction from Intel cards on x86. ARM64 support would unlock this for Raspberry Pi users.

---

## Alternative Approaches for Wi-Fi CSI

If you need Wi-Fi CSI today, consider these alternatives:

| Approach | Subcarriers | Bandwidth | Difficulty | Notes |
|----------|-------------|-----------|------------|-------|
| **ESP32-S3 + esp-csi** | 52–104 | 20–40 MHz | Easy | Official Espressif API, proven |
| **Broadcom (nexmon_csi)** | 64–256 | 20–80 MHz | Medium | Pi built-in WiFi, but needs nexmon |
| **Intel 5300 (Linux CSI Tool)** | 30 | 20 MHz | Medium | Old hardware, well-documented |
| **Atheros (ath9k)** | 56 | 20 MHz | Medium | Old hardware, open firmware |
| **AX210 (this project)** | Up to 2048 | Up to 160 MHz | ❌ Blocked | Firmware-locked |

See [docs/ALTERNATIVES.md](docs/ALTERNATIVES.md) for detailed comparison.

---

## Contributing

This is an active research project. Contributions welcome:

- **Firmware analysis:** If you have access to Intel debug/engineering firmware, test whether CHEST_COLLECTOR works
- **Other Intel cards:** Test AX200, AX201, BE200 — they may have different firmware behavior
- **Kernel versions:** Test on newer kernels (6.12+) where the iwlwifi driver may have evolved
- **PicoScenes integration:** If you get PicoScenes working on ARM64, please share your findings

### Testing Other Firmware Versions

```bash
# Check if your firmware has CSI capability
python3 firmware-analysis/check_csi_capability.py /path/to/firmware.bin

# Test the CHEST command (with patched module loaded)
echo "1" | sudo tee /sys/kernel/debug/iwlwifi/.../csi_enabled
sudo dmesg | grep -i "csi\|chest\|fatal"
```

If you find a firmware version where the command **does not crash**, please open an issue immediately.

---

## References

- [iwlwifi kernel source](https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/net/wireless/intel/iwlwifi)
- [PicoScenes](https://ps.zpj.io/) — Multi-NIC CSI platform (x86 only)
- [esp-csi](https://github.com/espressif/esp-csi) — ESP32 CSI toolkit
- [nexmon_csi](https://github.com/seemoo-lab/nexmon_csi) — Broadcom CSI extraction
- [Linux CSI Tool](https://dhalperi.github.io/linux-80211n-csitool/) — Intel 5300 CSI

## License

GPL-2.0 — Same as the Linux kernel iwlwifi driver this work derives from.

## Acknowledgments

This research was conducted as part of a MANET (Mobile Ad-hoc Network) Wi-Fi sensing project using three Raspberry Pi 5 devices with AX210 cards for motion detection and object localization via CSI analysis.
