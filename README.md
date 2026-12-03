# XEN-SUSFS-4.14 — SUSFS v2.4.0 port workspace

Porting workspace for **SUSFS v2.4.0** on Xen-Kernel / Poco X3 Pro (vayu), Linux **4.14.357**, with KernelSU-Next manual-hook integration.

> **Status: v2.4.0 source import completed. The KSUN adapter and Anymore-to-Xen call-site candidate are being prepared/validated by the branch workflow. No successful full kernel build or device validation is claimed. Do not flash based on this workspace alone.**

## Pinned implementation source

- Source: [AnymoreProject/android_kernel_vayu, branch 17-ksu](https://github.com/AnymoreProject/android_kernel_vayu/tree/17-ksu)
- Exact backport: [f7f4b174eb22ee5d2c825c7117a1de32640bf74b](https://github.com/AnymoreProject/android_kernel_vayu/commit/f7f4b174eb22ee5d2c825c7117a1de32640bf74b), titled BACKPORT: SuSFS 2.4.0.
- Core source files imported from this commit: fs/susfs.c, include/linux/susfs.h, include/linux/susfs_def.h.
- Latest source branch head observed: 6c7db4302c97af25a1e9b6b6d6fdaaafb74fc70a. Its later defconfig commit enables KSU/SUSFS and syscall-table tampering. That defconfig was not copied wholesale.

## Imported source

- fs/susfs.c
- include/linux/susfs.h (declares SUSFS_VERSION v2.4.0)
- include/linux/susfs_def.h

The upstream v2.4.0 backport modifies 21 paths in total (about 4,520 additions and one deletion), touching VFS/namei, mount handling, procfs metadata, stat/statfs, SELinux AVC, kallsyms, priority UID filtering and remote-memory access. The exact path inventory is in patches/susfs-v2.4.0-upstream-files.txt.

## Integration safety

This repository is a patch workspace, not the Xen kernel checkout. The target is [Lvyana-ren/Xen-Kernel:16-KSUN_SuSFS](https://github.com/Lvyana-ren/Xen-Kernel/tree/16-KSUN_SuSFS), baseline bebb035d24c5876089b78de6bb0246cefcebdf43.

Do not apply upstream call-site changes blindly. Port each hunk against Xen's actual 4.14.357 tree and preserve the KSUN manual-hook arrangement. Avoid duplicate generic KernelSU syscall hooks and unrelated upstream changes. The upstream patch is an implementation reference, not proof that every hunk is compatible with Xen.

## Reproducible integration inputs

`config/port-refs.env` pins the three-way merge to the parent of Anymore's exact v2.4.0 backport (`43121b6...`), the v2.4.0 backport itself (`f7f4b17...`), the Xen `16-KSUN_SuSFS` baseline (`bebb035...`), and the KSUN revision (`465490a...`). The generator now uses Anymore as the feature source instead of the older Xen-SuSFS v2.3 feature branch. Generated outputs are saved back to this branch.

## Required before declaring complete

1. Port and review all v2.4.0 call-sites against the pinned Xen baseline, preserving manual hooks.
2. Update and validate the KSUN v2.4.0 API/Kconfig/ioctl/supercall bridge against its exact revision.
3. Verify fs/Makefile and supported CONFIG_KSU_SUSFS_* options in vayu_defconfig.
4. Run make olddefconfig, a full kernel build, and review compiler/linker output.
5. Boot and test SUSFS features on-device before release.

The three source files are imported; these validation gates are not complete.
