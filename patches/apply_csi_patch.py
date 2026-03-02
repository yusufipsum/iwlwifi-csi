#!/usr/bin/env python3
"""
iwlwifi CSI Patch Applicator

Patches iwlwifi kernel module source to add CSI (Channel State Information)
collection support via the CHEST_COLLECTOR_FILTER_CONFIG_CMD firmware API.

Usage:
    cd /path/to/iwlwifi-source/mvm
    python3 apply_csi_patch.py

Patches three files:
    - mvm.h:      Adds CSI ring buffer structures and function declarations
    - debugfs.c:  Adds CSI control interface and data reader
    - ops.c:      Registers CSI notification handler

Tested on kernel 6.8.0 (Ubuntu 24.04, ARM64/Raspberry Pi 5)
"""

import os
import sys
import shutil

def patch_mvm_h(path):
    """Add CSI ring buffer structures and function declaration to mvm.h"""
    with open(path, "r") as f:
        lines = f.readlines()

    out = []
    for i, line in enumerate(lines):
        # Before "struct iwl_mvm {" — add CSI data structures
        if line.strip() == "struct iwl_mvm {" and i > 800:
            out.append("""
/* CSI ring buffer for channel estimation data */
#define IWL_CSI_RING_SIZE\t256
#define IWL_CSI_MAX_DATA_SIZE\t4096

struct iwl_csi_entry {
\tu64 timestamp_ns;
\tu32 token;
\tu16 seq;
\tu16 ctl;
\tu32 data_size;
\tu8 data[IWL_CSI_MAX_DATA_SIZE];
};

struct iwl_csi_ring {
\tstruct iwl_csi_entry entries[IWL_CSI_RING_SIZE];
\tu32 head;
\tu32 tail;
\tu32 count;
\tu32 dropped;
\tspinlock_t lock;
\twait_queue_head_t wq;
\tbool enabled;
};

""")
            out.append(line)
        # After "bool mei_registered;" — add csi_ring field
        elif "bool mei_registered;" in line:
            out.append(line)
            out.append("""
#ifdef CONFIG_IWLWIFI_DEBUGFS
\tstruct iwl_csi_ring csi_ring;
#endif
""")
        # Before final #endif — add function declaration
        elif line.strip() == "#endif /* __IWL_MVM_H__ */":
            out.append("""
/* CSI chunk notification handler */
void iwl_mvm_rx_csi_chunk(struct iwl_mvm *mvm, struct iwl_rx_cmd_buffer *rxb);

""")
            out.append(line)
        else:
            out.append(line)

    with open(path, "w") as f:
        f.writelines(out)
    print(f"  [OK] {path}")


def patch_ops_c(path):
    """Register CSI notification handler in ops.c"""
    with open(path, "r") as f:
        content = f.read()

    # Add location.h include
    old_inc = '#include "iwl-phy-db.h"'
    new_inc = old_inc + '\n#include "fw/api/location.h"'
    content = content.replace(old_inc, new_inc, 1)

    # Add CSI RX handler after TOF_LC_NOTIF
    old = """\tRX_HANDLER_GRP_NO_SIZE(LOCATION_GROUP, TOF_LC_NOTIF,
\t\t\t       iwl_mvm_ftm_lc_notif, RX_HANDLER_ASYNC_LOCKED),"""

    new = old + """

\tRX_HANDLER_GRP_NO_SIZE(LOCATION_GROUP, CSI_CHUNKS_NOTIFICATION,
\t\t\t       iwl_mvm_rx_csi_chunk, RX_HANDLER_SYNC),"""

    content = content.replace(old, new, 1)

    with open(path, "w") as f:
        f.write(content)
    print(f"  [OK] {path}")


CSI_FUNCTIONS = r"""
/* ===== CSI Channel Estimation Collection ===== */

void iwl_mvm_rx_csi_chunk(struct iwl_mvm *mvm, struct iwl_rx_cmd_buffer *rxb)
{
	struct iwl_rx_packet *pkt = rxb_addr(rxb);
	struct iwl_csi_chunk_notification *chunk = (void *)pkt->data;
	struct iwl_csi_ring *ring = &mvm->csi_ring;
	struct iwl_csi_entry *entry;
	u32 data_size;
	unsigned long flags;

	if (!ring->enabled)
		return;

	data_size = le32_to_cpu(chunk->size);
	if (data_size > IWL_CSI_MAX_DATA_SIZE)
		data_size = IWL_CSI_MAX_DATA_SIZE;

	spin_lock_irqsave(&ring->lock, flags);

	entry = &ring->entries[ring->head % IWL_CSI_RING_SIZE];
	entry->timestamp_ns = ktime_get_boottime_ns();
	entry->token = le32_to_cpu(chunk->token);
	entry->seq = le16_to_cpu(chunk->seq);
	entry->ctl = le16_to_cpu(chunk->ctl);
	entry->data_size = data_size;
	memcpy(entry->data, chunk->data, data_size);

	ring->head++;
	ring->count++;

	if (ring->head - ring->tail > IWL_CSI_RING_SIZE) {
		ring->tail = ring->head - IWL_CSI_RING_SIZE;
		ring->dropped++;
	}

	spin_unlock_irqrestore(&ring->lock, flags);
	wake_up_interruptible(&ring->wq);
}

static ssize_t
iwl_dbgfs_csi_enabled_write(struct iwl_mvm *mvm, char *buf,
			    size_t count, loff_t *ppos)
{
	struct iwl_channel_estimation_cfg cmd = {};
	u32 enable;
	u64 frame_types;
	int ret;

	if (!iwl_mvm_firmware_running(mvm))
		return -EIO;

	ret = sscanf(buf, "%u", &enable);
	if (ret < 1)
		return -EINVAL;

	mutex_lock(&mvm->mutex);

	if (enable) {
		cmd.flags = cpu_to_le32(IWL_CHANNEL_ESTIMATION_ENABLE);
		frame_types = 0xFFFFFFFFFFFFFFFFULL;
		sscanf(buf, "%u %llx", &enable, &frame_types);
		cmd.frame_types = cpu_to_le64(frame_types);
		cmd.rate_n_flags_mask = cpu_to_le32(0);
		cmd.rate_n_flags_val = cpu_to_le32(0);
		cmd.timer = cpu_to_le32(0);
		cmd.count = cpu_to_le32(0);

		spin_lock_bh(&mvm->csi_ring.lock);
		mvm->csi_ring.head = 0;
		mvm->csi_ring.tail = 0;
		mvm->csi_ring.count = 0;
		mvm->csi_ring.dropped = 0;
		mvm->csi_ring.enabled = true;
		spin_unlock_bh(&mvm->csi_ring.lock);

		IWL_INFO(mvm, "CSI collection ENABLED, frame_types=0x%llx\n",
			 frame_types);
	} else {
		spin_lock_bh(&mvm->csi_ring.lock);
		mvm->csi_ring.enabled = false;
		spin_unlock_bh(&mvm->csi_ring.lock);
		IWL_INFO(mvm, "CSI collection DISABLED\n");
	}

	ret = iwl_mvm_send_cmd_pdu(mvm,
				   WIDE_ID(DATA_PATH_GROUP,
					   CHEST_COLLECTOR_FILTER_CONFIG_CMD),
				   0, sizeof(cmd), &cmd);

	mutex_unlock(&mvm->mutex);

	if (ret) {
		IWL_ERR(mvm, "CSI config command failed: %d\n", ret);
		spin_lock_bh(&mvm->csi_ring.lock);
		mvm->csi_ring.enabled = false;
		spin_unlock_bh(&mvm->csi_ring.lock);
		return ret;
	}

	return count;
}

static ssize_t
iwl_dbgfs_csi_enabled_read(struct file *file, char __user *user_buf,
			   size_t count, loff_t *ppos)
{
	struct iwl_mvm *mvm = file->private_data;
	struct iwl_csi_ring *ring = &mvm->csi_ring;
	char buf[128];
	int len;

	len = scnprintf(buf, sizeof(buf),
			"enabled: %d\ncount: %u\ndropped: %u\npending: %u\n",
			ring->enabled, ring->count, ring->dropped,
			ring->head - ring->tail);

	return simple_read_from_buffer(user_buf, count, ppos, buf, len);
}

static ssize_t
iwl_dbgfs_csi_data_read(struct file *file, char __user *user_buf,
			size_t count, loff_t *ppos)
{
	struct iwl_mvm *mvm = file->private_data;
	struct iwl_csi_ring *ring = &mvm->csi_ring;
	struct iwl_csi_entry *entry;
	unsigned long flags;
	size_t hdr_size = sizeof(u64) + sizeof(u32) + sizeof(u16) +
			  sizeof(u16) + sizeof(u32);
	size_t entry_size;
	ssize_t copied = 0;

	if (ring->head == ring->tail) {
		if (file->f_flags & O_NONBLOCK)
			return -EAGAIN;
		if (wait_event_interruptible(ring->wq,
					     ring->head != ring->tail ||
					     !ring->enabled))
			return -ERESTARTSYS;
		if (!ring->enabled && ring->head == ring->tail)
			return 0;
	}

	while (ring->head != ring->tail && count >= hdr_size) {
		spin_lock_irqsave(&ring->lock, flags);
		if (ring->head == ring->tail) {
			spin_unlock_irqrestore(&ring->lock, flags);
			break;
		}
		entry = &ring->entries[ring->tail % IWL_CSI_RING_SIZE];
		entry_size = hdr_size + entry->data_size;
		if (count < entry_size) {
			spin_unlock_irqrestore(&ring->lock, flags);
			break;
		}
		ring->tail++;
		spin_unlock_irqrestore(&ring->lock, flags);

		if (copy_to_user(user_buf + copied, &entry->timestamp_ns, sizeof(u64)))
			return -EFAULT;
		copied += sizeof(u64);
		if (copy_to_user(user_buf + copied, &entry->token, sizeof(u32)))
			return -EFAULT;
		copied += sizeof(u32);
		if (copy_to_user(user_buf + copied, &entry->seq, sizeof(u16)))
			return -EFAULT;
		copied += sizeof(u16);
		if (copy_to_user(user_buf + copied, &entry->ctl, sizeof(u16)))
			return -EFAULT;
		copied += sizeof(u16);
		if (copy_to_user(user_buf + copied, &entry->data_size, sizeof(u32)))
			return -EFAULT;
		copied += sizeof(u32);
		if (entry->data_size > 0) {
			if (copy_to_user(user_buf + copied, entry->data, entry->data_size))
				return -EFAULT;
			copied += entry->data_size;
		}
		count -= entry_size;
	}

	return copied;
}

static const struct file_operations iwl_dbgfs_csi_data_ops = {
	.read = iwl_dbgfs_csi_data_read,
	.open = simple_open,
	.llseek = no_llseek,
};

"""


def patch_debugfs_c(path):
    """Add CSI functions and debugfs registration to debugfs.c"""
    with open(path, "r") as f:
        content = f.read()

    # Add includes
    old_inc = '#include "fw-api.h"'
    new_inc = old_inc + '\n#include "../fw/api/location.h"\n#include "../fw/api/datapath.h"'
    content = content.replace(old_inc, new_inc, 1)

    # Insert CSI functions before iwl_dbgfs_uapsd_noagg_bssids_read
    target = "static ssize_t\niwl_dbgfs_uapsd_noagg_bssids_read"
    content = content.replace(target, CSI_FUNCTIONS + target, 1)

    # Add FILE_OPS macro after he_sniffer_params ops
    old_ops = "MVM_DEBUGFS_READ_WRITE_FILE_OPS(he_sniffer_params, 32);"
    new_ops = old_ops + "\nMVM_DEBUGFS_READ_WRITE_FILE_OPS(csi_enabled, 64);"
    content = content.replace(old_ops, new_ops, 1)

    # Add debugfs registration after he_sniffer_params registration
    old_reg = "\tMVM_DEBUGFS_ADD_FILE(he_sniffer_params, mvm->debugfs_dir, 0600);"
    new_reg = old_reg + """

\t/* CSI channel estimation collection */
\tspin_lock_init(&mvm->csi_ring.lock);
\tinit_waitqueue_head(&mvm->csi_ring.wq);
\tmvm->csi_ring.enabled = false;
\tmvm->csi_ring.head = 0;
\tmvm->csi_ring.tail = 0;
\tMVM_DEBUGFS_ADD_FILE(csi_enabled, mvm->debugfs_dir, 0600);
\tdebugfs_create_file("csi_data", 0400, mvm->debugfs_dir, mvm,
\t\t\t    &iwl_dbgfs_csi_data_ops);"""

    content = content.replace(old_reg, new_reg, 1)

    with open(path, "w") as f:
        f.write(content)
    print(f"  [OK] {path}")


def main():
    # Detect if we're in the mvm directory or need to find it
    if os.path.exists("mvm.h") and os.path.exists("debugfs.c"):
        mvm_dir = "."
    elif os.path.exists("mvm/mvm.h"):
        mvm_dir = "mvm"
    else:
        print("ERROR: Cannot find iwlwifi/mvm source files.")
        print("Run this script from the mvm/ directory or its parent.")
        sys.exit(1)

    files = {
        "mvm.h": os.path.join(mvm_dir, "mvm.h"),
        "debugfs.c": os.path.join(mvm_dir, "debugfs.c"),
        "ops.c": os.path.join(mvm_dir, "ops.c"),
    }

    # Verify all files exist
    for name, path in files.items():
        if not os.path.exists(path):
            print(f"ERROR: {path} not found")
            sys.exit(1)

    # Create backups
    print("\n[1/4] Creating backups...")
    for name, path in files.items():
        backup = path + ".orig"
        if not os.path.exists(backup):
            shutil.copy2(path, backup)
            print(f"  [OK] {backup}")
        else:
            print(f"  [SKIP] {backup} already exists")

    # Apply patches
    print("\n[2/4] Patching mvm.h...")
    patch_mvm_h(files["mvm.h"])

    print("\n[3/4] Patching ops.c...")
    patch_ops_c(files["ops.c"])

    print("\n[4/4] Patching debugfs.c...")
    patch_debugfs_c(files["debugfs.c"])

    print("\n=== All patches applied successfully ===")
    print("\nNext steps:")
    print("  cd ~/iwl-build")
    print("  make -C /lib/modules/$(uname -r)/build M=$(pwd) modules")
    print("")


if __name__ == "__main__":
    main()
