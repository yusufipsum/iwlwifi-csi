#!/usr/bin/env python3
"""
Intel iwlwifi Firmware CSI Capability Checker

Scans an Intel wireless firmware binary for the IWL_UCODE_TLV_CAPA_CSI_REPORTING
capability bit (bit 90) and CHEST_COLLECTOR command patterns.

Usage:
    # First decompress the firmware
    zstd -d /lib/firmware/iwlwifi-ty-a0-gf-a0-86.ucode.zst -o /tmp/fw.bin
    
    # Run the checker
    python3 check_csi_capability.py /tmp/fw.bin
"""

import struct
import sys


def scan_fw_capabilities(path):
    with open(path, "rb") as f:
        data = f.read()

    name = path.split("/")[-1]
    print(f"\n{'='*60}")
    print(f"Firmware: {name} ({len(data):,} bytes)")
    print(f"Magic bytes: {data[:4]}")
    print(f"{'='*60}")

    # Scan for TLV type 18 (IWL_UCODE_TLV_CAPA) entries
    # Each TLV: type(u32) + length(u32) + data(length bytes)
    found_capa = []
    for pos in range(0, len(data) - 8):
        tlv_type = struct.unpack_from('<I', data, pos)[0]
        tlv_len = struct.unpack_from('<I', data, pos + 4)[0]

        if tlv_type == 18 and 4 <= tlv_len <= 128 and pos + 8 + tlv_len <= len(data):
            tlv_data = data[pos + 8:pos + 8 + tlv_len]
            if tlv_len > 11:
                byte11 = tlv_data[11]
                csi_bit = bool(byte11 & (1 << 2))  # bit 90 = byte 11, bit 2
                found_capa.append((pos, tlv_len, csi_bit, byte11, tlv_data))

    print(f"\n[CAPA TLV Scan] Found {len(found_capa)} potential CAPA TLV entries")

    if found_capa:
        for pos, tlen, csi, b11, tdata in found_capa[:5]:
            print(f"\n  Offset: {pos} (0x{pos:x}), Length: {tlen}")
            print(f"  Byte[11] = 0x{b11:02x} (binary: {b11:08b})")
            print(f"  CSI_REPORTING (capability 90, bit 2 of byte 11): "
                  f"{'✅ ACTIVE' if csi else '❌ NOT SET'}")
            # Show surrounding capability bits
            if tlen >= 12:
                print(f"  Raw capability bytes [8-15]: {' '.join(f'{b:02x}' for b in tdata[8:min(16, tlen)])}")
    else:
        print("  No CAPA TLV entries found")

    # Scan for CHEST_COLLECTOR command patterns
    print(f"\n[Command Pattern Scan]")

    patterns = {
        "CHEST_CMD (0x14, DATA_PATH_GROUP 0x05) LE32": b'\x14\x00\x05\x00',
        "HE_SNIFFER (0x13, DATA_PATH_GROUP 0x05) LE32": b'\x13\x00\x05\x00',
        "CSI_CHUNKS (0xFB, LOCATION_GROUP 0x08) LE32": b'\xfb\x00\x08\x00',
    }

    for desc, pattern in patterns.items():
        count = 0
        first_pos = []
        start = 0
        while True:
            pos = data.find(pattern, start)
            if pos == -1:
                break
            count += 1
            if len(first_pos) < 3:
                first_pos.append(pos)
            start = pos + 1
        status = "✅ Found" if count > 0 else "❌ Not found"
        print(f"  {desc}: {status} ({count} occurrences)")
        if first_pos:
            print(f"    First at: {', '.join(f'0x{p:x}' for p in first_pos)}")

    # Summary
    print(f"\n{'='*60}")
    csi_capable = any(c[2] for c in found_capa)
    if csi_capable:
        print("RESULT: Firmware ADVERTISES CSI capability (bit 90)")
        print("")
        print("⚠️  NOTE: As of our testing (firmware versions 59-89),")
        print("the CHEST_COLLECTOR command causes a UMAC fatal error")
        print("despite the capability bit being set. Intel has defined")
        print("but not enabled this feature in consumer firmware.")
    else:
        print("RESULT: Firmware does NOT advertise CSI capability")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 check_csi_capability.py <firmware.bin>")
        print("")
        print("First decompress the firmware:")
        print("  zstd -d /lib/firmware/iwlwifi-ty-a0-gf-a0-86.ucode.zst -o /tmp/fw.bin")
        sys.exit(1)

    for path in sys.argv[1:]:
        scan_fw_capabilities(path)
