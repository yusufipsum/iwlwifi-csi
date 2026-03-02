# iwlwifi debugfs Map (AX210 / iwlmvm)

Complete documentation of debugfs files available under  
`/sys/kernel/debug/iwlwifi/0000:01:00.0/`

## iwlmvm/ Directory

| File | Mode | Description |
|------|------|-------------|
| `bt_cmd` | r | Bluetooth coexistence command status |
| `bt_force_ant` | w | Force antenna for BT coex |
| `bt_notif` | r | BT coexistence notifications |
| `bt_tx_prio` | w | BT TX priority |
| `ctdp_budget` | r | Current thermal/power budget |
| `dbg_time_point` | w | Set debug time point |
| `disable_power_off` | rw | Disable power off |
| `drop_bcn_ap_mode` | rw | Drop beacons in AP mode |
| `drv_rx_stats` | r | Driver-level RX statistics (Legacy/HT/VHT counts, bandwidth, MIMO) |
| `enable_scan_iteration_notif` | rw | Enable scan iteration notifications |
| `enabled_severities` | w | Set enabled log severities |
| `force_ctkill` | w | Force CT kill (thermal shutdown) |
| `fw_dbg_clear` | w | Clear firmware debug data |
| `fw_dbg_collect` | w | Trigger firmware debug collection |
| `fw_dbg_conf` | rw | Firmware debug configuration (default: 255) |
| `fw_dbg_domain` | r | Firmware debug domain (default: 0x00000000) |
| `fw_info` | w | Write firmware info |
| `fw_nmi` | w | Trigger firmware NMI |
| `fw_restart` | w | Trigger firmware restart |
| `fw_rx_stats` | r | Firmware RX statistics (returns -EOPNOTSUPP in monitor mode) |
| `fw_system_stats` | r | Firmware system statistics |
| `fw_ver` | r | Firmware version info |
| `he_sniffer_params` | rw | Wi-Fi 6 HE sniffer parameters (AID + BSSID) |
| `indirection_tbl` | w | RSS indirection table |
| `inject_beacon_ie` | w | Inject beacon IE |
| `inject_beacon_ie_restore` | w | Restore beacon IE |
| `inject_packet` | w | Inject packet |
| `ltr_config` | w | LTR configuration |
| `mem` | rw | Direct firmware memory access |
| `nic_temp` | r | NIC temperature |
| `nvm_calib` | r | NVM calibration data |
| `nvm_hw` | r | NVM hardware data |
| `nvm_phy_sku` | r | NVM PHY SKU |
| `nvm_prod` | r | NVM production data |
| `nvm_reg` | r | NVM regulatory data |
| `nvm_sw` | r | NVM software data |
| `phy_integration_ver` | r | PHY integration version |
| `prph_reg` | rw | Peripheral register access |
| `ps_disabled` | r | Power save disabled status |
| `rfi_freq_table` | rw | RFI frequency table |
| `scan_ant_rxchain` | rw | Scan antenna RX chain |
| `send_echo_cmd` | w | Send echo command |
| `send_hcmd` | w | Send host command directly to firmware |
| `set_nic_temperature` | rw | Set NIC temperature (testing) |
| `sram` | rw | SRAM access |
| `sta_drain` | w | Station drain |
| `start_ctdp` | w | Start CTDP |
| `stations` | r | Connected stations info |
| `stop_ctdp` | w | Stop CTDP |
| `tas_get_status` | r | TAS status |
| `timestamp_marker` | w | Timestamp marker |
| `tx_flush` | w | TX flush |
| `uapsd_noagg_bssids` | r | UAPSD no-aggregation BSSIDs |

### Added by CSI Patch

| File | Mode | Description |
|------|------|-------------|
| `csi_enabled` | rw | Enable/disable CSI collection, show status |
| `csi_data` | r | Binary CSI data stream (blocking read) |

## trans/ Directory

| File | Mode | Description |
|------|------|-------------|
| `csr` | w | CSR register write |
| `fh_reg` | r | FH register dump |
| `interrupt` | rw | Interrupt status |
| `monitor_data` | r | Transport monitor data |
| `rf` | r | RF status |
| `rfkill` | rw | RF kill switch |
| `rx_queue` | r | RX queue status (per-queue read/write pointers) |
| `tx_queue` | r | TX queue status |
