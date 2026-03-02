# Alternative Approaches for Wi-Fi CSI

## Overview

Since Intel AX210 CSI extraction is blocked by consumer firmware, here are proven alternatives for Wi-Fi Channel State Information collection.

## 1. ESP32-S3 (Recommended for Quick Start)

**Subcarriers:** 52 (20 MHz) / 104 (40 MHz)  
**API:** Official Espressif `esp-csi` toolkit  
**Cost:** ~$5-10 per module  
**Difficulty:** Easy  

The ESP32-S3 provides CSI through Espressif's official API. Each Raspberry Pi connects to an ESP32-S3 via USB serial, receiving CSI data at up to 100 Hz.

**Pros:** Official support, cheap, well-documented, active community  
**Cons:** Limited to 40 MHz bandwidth, single antenna, lower subcarrier count  

**Repository:** https://github.com/espressif/esp-csi

## 2. Broadcom (nexmon_csi)

**Subcarriers:** 64 (20 MHz) / 128 (40 MHz) / 256 (80 MHz)  
**Chip:** BCM43455c0 (built into Raspberry Pi 3B+/4/Zero W)  
**Difficulty:** Medium  

Nexmon patches the Broadcom firmware to extract CSI. Works with the Pi's built-in WiFi chip.

**Pros:** No extra hardware on Pi 3/4, 80 MHz support, good subcarrier count  
**Cons:** Requires firmware patching, Pi 5's Broadcom chip may not be supported yet, monitor mode conflicts with connectivity  

**Repository:** https://github.com/seemoo-lab/nexmon_csi

## 3. Intel 5300 (Linux 802.11n CSI Tool)

**Subcarriers:** 30 (20 MHz)  
**Interface:** Mini PCIe  
**Difficulty:** Medium  

The original Wi-Fi CSI research platform. Well-documented with many academic papers.

**Pros:** Most documented, large research community, stable  
**Cons:** Very old hardware (802.11n only), hard to find, low subcarrier count  

**Repository:** https://dhalperi.github.io/linux-80211n-csitool/

## 4. Atheros ath9k

**Subcarriers:** 56 (20 MHz)  
**Chips:** AR9580, AR9462, etc.  
**Difficulty:** Medium  

Open-source firmware allows CSI extraction. Several research tools available.

**Pros:** Open firmware, configurable  
**Cons:** Old hardware (802.11n), limited availability  

## 5. PicoScenes Platform

**Supported cards:** Intel AX200/AX210, Qualcomm Atheros, and more  
**Platform:** x86 Linux only  
**Difficulty:** Medium  
**Cost:** Free for research (commercial license available)  

PicoScenes has demonstrated CSI extraction from AX200/AX210 on x86 platforms. If ARM64 support is added in the future, this would be the most promising path for Pi 5 + AX210.

**Website:** https://ps.zpj.io/

## Comparison Matrix

| Feature | ESP32-S3 | nexmon (BCM) | Intel 5300 | ath9k | AX210 (blocked) |
|---------|----------|-------------|------------|-------|------------------|
| Max BW | 40 MHz | 80 MHz | 20 MHz | 20 MHz | 160 MHz |
| Subcarriers | 104 | 256 | 30 | 56 | ~2048 |
| MIMO | 1x1 | 1x1 | 3x3 | 3x3 | 2x2 |
| WiFi Gen | Wi-Fi 4 | Wi-Fi 5 | Wi-Fi 4 | Wi-Fi 4 | Wi-Fi 6/6E |
| Pi 5 Support | ✅ USB | ⚠️ Uncertain | ❌ Mini PCIe | ❌ PCIe | ❌ FW locked |
| Breath Detection | ⚠️ Close range | Possible | Difficult | Difficult | Would be best |
| Setup Difficulty | Easy | Medium | Medium | Medium | N/A |
