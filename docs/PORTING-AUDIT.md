# SUSFS v2.4.0 port audit — Xen-Kernel 4.14.357

## Pinned inputs

| Input | Revision |
|---|---|
| SUSFS source | AnymoreProject/android_kernel_vayu:17-ksu |
| SusFS 2.4.0 backport | f7f4b174eb22ee5d2c825c7117a1de32640bf74b |
| Latest source branch head observed | 6c7db4302c97af25a1e9b6b6d6fdaaafb74fc70a |
| Xen target | Lvyana-ren/Xen-Kernel:16-KSUN_SuSFS |
| Xen target baseline | bebb035d24c5876089b78de6bb0246cefcebdf43 |
| Kernel line | Linux 4.14.357 |
| Existing KSUN baseline pin | 465490a26667ba4cf00b3be975a7e28e53978829 |
| SUSFS merge base | 43121b60c1ed770488762c344a35ee26c6f3e214 (parent of exact v2.4.0 backport) |

## Source import performed

Imported the three core files from the exact upstream v2.4.0 backport commit:
- fs/susfs.c
- include/linux/susfs.h
- include/linux/susfs_def.h

The v2.4.0 header declares SUSFS_VERSION v2.4.0. This supersedes the old v2.3.0 source payload in this workspace.

## Upstream v2.4.0 changed paths

```text
block/ioprio.c
fs/Makefile
fs/namei.c
fs/namespace.c
fs/notify/fdinfo.c
fs/proc/base.c
fs/proc/cmdline.c
fs/proc/fd.c
fs/proc/task_mmu.c
fs/proc_namespace.c
fs/readdir.c
fs/stat.c
fs/statfs.c
fs/super.c
fs/susfs.c
include/linux/susfs.h
include/linux/susfs_def.h
kernel/kallsyms.c
kernel/sys.c
mm/memory.c
security/selinux/avc.c
```

Call-site behaviors include SUS_PATH lookup filtering, SUS_MOUNT mount-id and proc mount visibility, SUS_KSTAT metadata spoofing, OPEN_REDIRECT, SUS_MAP filtering, uname/cmdline spoofing, AVC log spoofing, kallsyms symbol filtering, and priority UID filtering. These changes are tightly coupled to kernel and KSUN APIs.

## Xen compatibility notes

The Xen target branch already had the older v2.3.0 core source files. This workspace updates the source payload, but is not a full kernel checkout. The 18 call-site changes must be ported against Xen's 4.14.357 sources and preserve Xen's manual-hook configuration. Do not import generic KernelSU hook changes or unrelated upstream code.

The later upstream defconfig commit enables KSU/SUSFS and syscall-table tampering while changing KPROBES config entries. Do not copy that defconfig wholesale; retain Xen's explicit manual-hook/no-kprobes policy and add only supported SUSFS symbols after validating KSUN integration.

## Validation state

| Check | State |
|---|---|
| Exact SUSFS 2.4.0 commit identified | PASS |
| Three core source files imported | PASS |
| Version macro reports v2.4.0 | PASS |
| Call-sites ported against Xen | NOT YET VERIFIED |
| KSUN v2.4.0 API/Kconfig bridge | Adapter updated; CI validation pending |
| Xen defconfig / olddefconfig | NOT RUN |
| Full kernel build | NOT RUN |
| Device boot and feature tests | NOT RUN |

This branch is not marked build-ready.
