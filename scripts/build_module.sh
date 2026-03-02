#!/bin/bash
#
# Build patched iwlwifi modules with CSI support
# Tested on: Ubuntu 24.04 (ARM64, Raspberry Pi 5)
#

set -e

echo "=== iwlwifi CSI Module Builder ==="
echo ""

# Check prerequisites
echo "[1/6] Checking prerequisites..."
for pkg in build-essential linux-headers-$(uname -r) libssl-dev; do
    if ! dpkg -l | grep -q "ii  $pkg"; then
        echo "  Missing: $pkg"
        echo "  Run: sudo apt install $pkg"
        exit 1
    fi
done
echo "  OK"

# Check kernel source
echo "[2/6] Checking kernel source..."
if [ ! -f /usr/src/linux-source-*/linux-source-*.tar.bz2 ]; then
    echo "  Missing kernel source. Run: sudo apt install linux-source-$(uname -r | cut -d- -f1)"
    exit 1
fi
echo "  OK"

# Extract and prepare
echo "[3/6] Extracting iwlwifi source..."
WORK_DIR="$HOME/iwl-csi-build"
rm -rf "$WORK_DIR"
mkdir -p "$WORK_DIR/extract"
cd "$WORK_DIR/extract"

tar xjf /usr/src/linux-source-*/linux-source-*.tar.bz2 --strip-components=4 \
    "*/drivers/net/wireless/intel/iwlwifi"

# Remove DVM (not needed, avoids build issues)
cd "$WORK_DIR/extract"
sed -i '/^obj-$(CONFIG_IWLDVM)/d' Makefile
sed -i '/^iwldvm/d' Makefile

# Fix include paths for out-of-tree build
echo 'ccflags-y += -I$(src)/.. -I$(M)' >> mvm/Makefile

echo "  OK"

# Apply patches
echo "[4/6] Applying CSI patches..."
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
python3 "$SCRIPT_DIR/../patches/apply_csi_patch.py"

# Optionally raise firmware API max (for firmware 89)
echo ""
read -p "  Raise firmware API max to 89? (allows fw 87-89) [y/N] " raise_api
if [ "$raise_api" = "y" ] || [ "$raise_api" = "Y" ]; then
    sed -i $'s/API_MAX\t86/API_MAX\t89/' cfg/ax210.c
    echo "  API max raised to 89"
fi

# Build
echo ""
echo "[5/6] Building modules..."
make -C /lib/modules/$(uname -r)/build M="$WORK_DIR/extract" modules

# Verify
echo ""
echo "[6/6] Verifying..."
VERMAGIC=$(modinfo "$WORK_DIR/extract/iwlwifi.ko" | grep vermagic | awk '{print $2}')
KERNEL=$(uname -r)

if echo "$VERMAGIC" | grep -q "$KERNEL"; then
    echo "  ✅ vermagic matches running kernel ($KERNEL)"
else
    echo "  ❌ vermagic mismatch: module=$VERMAGIC, kernel=$KERNEL"
    exit 1
fi

echo ""
echo "=== Build Complete ==="
echo ""
echo "Modules built at:"
echo "  $WORK_DIR/extract/iwlwifi.ko"
echo "  $WORK_DIR/extract/mvm/iwlmvm.ko"
echo ""
echo "To load:"
echo "  sudo rmmod iwlmvm && sudo rmmod iwlwifi"
echo "  sudo insmod $WORK_DIR/extract/iwlwifi.ko"
echo "  sudo rmmod iwlmvm 2>/dev/null"
echo "  sudo insmod $WORK_DIR/extract/mvm/iwlmvm.ko"
echo ""
echo "To verify:"
echo "  sudo ls /sys/kernel/debug/iwlwifi/*/iwlmvm/csi_enabled"
