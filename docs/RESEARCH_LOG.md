# Research Log: Intel AX210 CSI Extraction

## Timeline

### Phase 1: Hardware Assessment

**Platform:** Raspberry Pi 5 + Intel AX210 160MHz (PCIe M.2)  
**OS:** Ubuntu 24.04 LTS, kernel 6.8.0-1048-raspi (aarch64)  
**Firmware:** iwlwifi-ty-a0-gf-a0, version 86 (jenkins-Core_manual_signed_core83-73::fb5c9aeb)

**Interface mapping:**
- `wlan0` (phy0): Broadcom built-in WiFi → SSH/network access
- `wlp1s0` (phy1): Intel AX210 → CSI research target

### Phase 2: debugfs Exploration

Discovered that `CONFIG_IWLWIFI_DEBUGFS=y` was already enabled in the Ubuntu raspi kernel config. Key debugfs paths found:

```
/sys/kernel/debug/iwlwifi/0000:01:00.0/
├── iwlmvm/
│   ├── he_sniffer_params    (rw) - Wi-Fi 6 HE sniffer mode
│   ├── fw_dbg_collect       (w)  - Firmware debug trigger
│   ├── fw_dbg_conf          (rw) - Debug configuration
│   ├── fw_rx_stats          (r)  - Firmware RX stats (returns -EOPNOTSUPP in monitor mode)
│   ├── drv_rx_stats         (r)  - Driver RX stats
│   ├── inject_packet        (w)  - Packet injection
│   ├── send_hcmd            (w)  - Direct host command
│   ├── mem / sram           (rw) - Firmware memory access
│   └── prph_reg             (rw) - Peripheral register access
└── trans/
    ├── monitor_data          (r)  - Transport monitor
    ├── rx_queue              (r)  - RX queue status
    └── tx_queue              (r)  - TX queue status
```

**Finding:** `fw_rx_stats` returns "Operation not supported" in both managed and monitor modes — firmware does not expose per-packet stats through this interface.

### Phase 3: Source Code Analysis

Examined kernel 6.8.0 iwlwifi source code. Critical discovery in `fw/api/datapath.h`:

1. **`CHEST_COLLECTOR_FILTER_CONFIG_CMD = 0x14`** (DATA_PATH_GROUP 0x5)
2. **`struct iwl_channel_estimation_cfg`** — complete configuration structure
3. **`IWL_CHANNEL_ESTIMATION_ENABLE`** flag

And in `fw/api/location.h`:
4. **`CSI_HEADER_NOTIFICATION = 0xFA`**
5. **`CSI_CHUNKS_NOTIFICATION = 0xFB`**
6. **`struct iwl_csi_chunk_notification`** — CSI data delivery structure

And in `fw/file.h`:
7. **`IWL_UCODE_TLV_CAPA_CSI_REPORTING = 90`** — firmware capability flag

**Critical finding:** The command name is registered in `ops.c:601` (`HCMD_NAME(CHEST_COLLECTOR_FILTER_CONFIG_CMD)`), but **no driver code ever sends this command**. The API exists but is unused.

### Phase 4: Kernel Module Patching

Built a kernel module patch that:
1. Adds CSI ring buffer structures to `mvm.h`
2. Adds `csi_enabled` (rw) and `csi_data` (r) debugfs files
3. Registers an RX handler for `CSI_CHUNKS_NOTIFICATION`
4. Sends `CHEST_COLLECTOR_FILTER_CONFIG_CMD` to firmware on enable

**Build challenges resolved:**
- kernel headers version mismatch (6.8.0-1047 vs 6.8.0-1048)
- Out-of-tree build include paths
- DVM module removal (not needed, caused header issues)
- Module.symvers from kernel headers tree
- vermagic mismatch (source tree 6.8.12 vs running kernel 6.8.0-1048)
- MVM_DEBUGFS_READ_WRITE_FILE_OPS macro requirement

### Phase 5: Firmware Capability Verification

Binary analysis of firmware files confirmed CSI capability:

```
FW-86 (1,632,464 bytes): byte[11]=0x0c → CSI_REPORTING bit = TRUE
FW-89 (1,677,772 bytes): byte[11]=0x0c → CSI_REPORTING bit = TRUE
```

### Phase 6: Command Testing

Tested CHEST_COLLECTOR_FILTER_CONFIG_CMD on:
- Firmware 86 + monitor mode → **UMAC FATAL**
- Firmware 86 + managed mode → **UMAC FATAL**
- Firmware 86 + associated to AP → **UMAC FATAL**
- Firmware 89 + associated to AP → **UMAC FATAL**
- Zero struct (disable) → **UMAC FATAL**
- CMD_WANT_SKB flag → **UMAC FATAL**

Every attempt produces:
```
NMI_INTERRUPT_UMAC_FATAL
FW error in SYNC CMD CHEST_COLLECTOR_FILTER_CONFIG_CMD
CSI config command failed: -5
```

### Conclusion

Intel has defined a complete CSI collection API in the kernel driver, set the capability bit in firmware, but **disabled the actual command handler in consumer firmware builds.** The CHEST_COLLECTOR feature likely exists only in Intel's internal engineering firmware.

## Firmware Versions Tested

| Version | File | Size | CSI Capa | CHEST CMD Result |
|---------|------|------|----------|------------------|
| 84 | ty-a0-gf-a0-84.ucode | 583,579 | Not tested | Not tested |
| 86 | ty-a0-gf-a0-86.ucode | 1,632,464 | ✅ bit 90 set | ❌ UMAC FATAL |
| 89 | ty-a0-gf-a0-89.ucode | 1,677,772 | ✅ bit 90 set | ❌ UMAC FATAL |
