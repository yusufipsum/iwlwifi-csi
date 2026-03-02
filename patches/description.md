# Patch Details

## Files Modified

### 1. `mvm/mvm.h`

**Added before `struct iwl_mvm`:**
- `struct iwl_csi_entry` — Single CSI data entry (timestamp, token, seq, ctl, raw data)
- `struct iwl_csi_ring` — Ring buffer (256 entries) with spinlock, wait queue, head/tail pointers
- `IWL_CSI_RING_SIZE` (256) and `IWL_CSI_MAX_DATA_SIZE` (4096) constants

**Added inside `struct iwl_mvm`:**
- `struct iwl_csi_ring csi_ring` (under `CONFIG_IWLWIFI_DEBUGFS`)

**Added before `#endif`:**
- `void iwl_mvm_rx_csi_chunk()` function declaration

### 2. `mvm/ops.c`

**Added include:**
- `fw/api/location.h` (for `CSI_CHUNKS_NOTIFICATION`)

**Added RX handler:**
- `RX_HANDLER_GRP_NO_SIZE(LOCATION_GROUP, CSI_CHUNKS_NOTIFICATION, iwl_mvm_rx_csi_chunk, RX_HANDLER_SYNC)`
- Placed after TOF_LC_NOTIF handler

### 3. `mvm/debugfs.c`

**Added includes:**
- `../fw/api/location.h`
- `../fw/api/datapath.h`

**Added functions (before `iwl_dbgfs_uapsd_noagg_bssids_read`):**
- `iwl_mvm_rx_csi_chunk()` — CSI chunk notification handler, stores data in ring buffer
- `iwl_dbgfs_csi_enabled_write()` — Sends CHEST_COLLECTOR_FILTER_CONFIG_CMD to firmware
- `iwl_dbgfs_csi_enabled_read()` — Shows enabled/count/dropped/pending status
- `iwl_dbgfs_csi_data_read()` — Binary data reader with blocking support
- `iwl_dbgfs_csi_data_ops` — File operations for csi_data

**Added macro:**
- `MVM_DEBUGFS_READ_WRITE_FILE_OPS(csi_enabled, 64)` after he_sniffer_params ops

**Added debugfs registration (in `iwl_mvm_dbgfs_register`):**
- Ring buffer initialization (spinlock, waitqueue)
- `csi_enabled` file (0600)
- `csi_data` file (0400)

## Build Notes

- DVM module should be removed from Makefile for out-of-tree builds
- `ccflags-y += -I$(src)/.. -I$(M)` needed in mvm/Makefile
- For firmware 87-89 support, change `IWL_AX210_UCODE_API_MAX` from 86 to 89 in `cfg/ax210.c`
