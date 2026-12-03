# Patch workspace — SUSFS v2.4.0

The canonical source import is pinned to upstream commit f7f4b174eb22ee5d2c825c7117a1de32640bf74b.

- Core files: fs/susfs.c, include/linux/susfs.h, include/linux/susfs_def.h.
- Upstream changed-path inventory: susfs-v2.4.0-upstream-files.txt.
- 0001-susfs-v2.3.0-source-files.patch is historical only; do not use it for v2.4.0.
- Existing generated kernel/KSUN candidate patches were generated for v2.3.0 and are not validated for v2.4.0.

This repository is a patch workspace, not a kernel checkout. The upstream call-site changes still need to be ported against Xen 4.14.357 while preserving manual hooks. No full build or device validation is claimed.
