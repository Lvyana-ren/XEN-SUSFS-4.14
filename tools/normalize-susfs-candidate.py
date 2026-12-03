#!/usr/bin/env python3
"""Sanitize the SUSFS merge candidate for Xen-Kernel's manual-hook workflow."""
from __future__ import annotations

import re
import sys
from pathlib import Path


def normalize_whitespace(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    lines = [line.rstrip(" \t") for line in text.splitlines()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def strip_once(text: str, pattern: str, label: str) -> str:
    return strip_count(text, pattern, label, 1)


def strip_count(text: str, pattern: str, label: str, expected: int) -> str:
    updated, count = re.subn(pattern, "\n", text, flags=re.MULTILINE)
    if count != expected:
        raise RuntimeError(f"{label}: expected {expected} matching blocks; found {count}")
    return updated


def ensure_defconfig_symbol(text: str, symbol: str, value: str) -> str:
    """Set one exact defconfig assignment; avoid invalid CONFIG_FOO=n lines."""
    assign = re.compile(rf"(?m)^(?:# )?{re.escape(symbol)}(?:=.*| is not set)\s*$")
    text = assign.sub("", text)
    wanted = f"{symbol}={value}"
    marker = "CONFIG_TRACEPOINTS=y\n"
    if text.count(marker) != 1:
        raise RuntimeError(f"vayu_defconfig: expected one {marker.strip()} marker")
    text = text.replace(marker, marker + wanted + "\n", 1)
    return text


def main() -> int:
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} TARGET_KERNEL_DIR REPORTS_DIR", file=sys.stderr)
        return 2

    target = Path(sys.argv[1]).resolve()
    reports = Path(sys.argv[2]).resolve()
    clean_files = reports / "clean-files.txt"
    if not clean_files.is_file():
        raise RuntimeError(f"Missing merge report: {clean_files}")

    report_lines: list[str] = []

    # Verify the v2.4.0 ctime spoof flag retains the intended bit position. Keeping the
    # intended bit position is necessary to avoid aliasing ctime spoofing to
    # the inode flag. The matching userspace SUSFS implementation must use the
    # same bit definition.
    susfs_header_path = target / "include/linux/susfs.h"
    susfs_header = susfs_header_path.read_text(encoding="utf-8")
    bad_ctime_flag = "#define KSTAT_SPOOF_CTIME_TV_SEC (1 < 8)"
    good_ctime_flag = "#define KSTAT_SPOOF_CTIME_TV_SEC (1 << 8)"
    if susfs_header.count(bad_ctime_flag) == 1:
        susfs_header = susfs_header.replace(bad_ctime_flag, good_ctime_flag, 1)
        susfs_header_path.write_text(susfs_header, encoding="utf-8")
        report_lines.append("include/linux/susfs.h: fixed KSTAT_SPOOF_CTIME_TV_SEC to bit 8")
    elif susfs_header.count(good_ctime_flag) == 1:
        report_lines.append("include/linux/susfs.h: ctime spoof flag already uses bit 8")
    else:
        raise RuntimeError("include/linux/susfs.h: expected exactly one known ctime spoof flag definition")

    # Keep SUSFS OPEN_REDIRECT edits in fs/open.c, but remove Anymore's generic
    # faccessat hook. Xen-Kernel inserts that hook with scripts/apply-ksun-manual-hooks.py.
    open_path = target / "fs/open.c"
    open_text = open_path.read_text(encoding="utf-8")
    open_patterns = [
        (r"\n#ifdef CONFIG_KSU\nextern __attribute__\(\(hot\)\) int ksu_handle_faccessat\(int \*dfd,\n\s*const char __user \*\*filename_user, int \*mode, int \*flags\);\n#endif\n", "legacy faccessat declaration"),
        (r"\n#if defined\(CONFIG_KSU\) && !defined\(CONFIG_KSU_TAMPER_SYSCALL_TABLE\)\n__attribute__\(\(hot\)\)\nextern int ksu_handle_faccessat\(int \*dfd, const char __user \*\*filename_user,\n\s*int \*mode, int \*flags\);\n#endif\n", "generic faccessat declaration"),
        (r"\n#if defined\(CONFIG_KSU\) && !defined\(CONFIG_KSU_TAMPER_SYSCALL_TABLE\)\n\s*ksu_handle_faccessat\(&dfd, &filename, &mode, NULL\);\n#endif\n", "generic faccessat call"),
    ]
    for pattern, label in open_patterns:
        open_text, count = re.subn(pattern, "\\n", open_text, count=1, flags=re.MULTILINE)
        if count not in (0, 1):
            raise RuntimeError(f"fs/open.c {label}: expected 0 or 1 blocks; found {count}")
    open_path.write_text(open_text, encoding="utf-8")
    report_lines.append("fs/open.c: removed generic faccessat hook; preserved SUSFS OPEN_REDIRECT changes")

    # Remove generic KSUN stat hooks from the merged reference. Xen-Kernel's
    # apply-ksun-manual-hooks.py adds the intended native newfstatat hook later.
    stat_path = target / "fs/stat.c"
    stat_text = stat_path.read_text(encoding="utf-8")
    stat_patterns = [
        (r"\n#if defined\(CONFIG_KSU\) && !defined\(CONFIG_KSU_TAMPER_SYSCALL_TABLE\)\nextern int ksu_handle_stat\(int \*dfd, const char __user \*\*filename_user, int \*flags\);\n#endif\n", "generic stat declaration"),
        (r"\n#ifdef CONFIG_KSU\nextern __attribute__\(\(hot\)\) int ksu_handle_stat\(int \*dfd,\n\s*const char __user \*\*filename_user, int \*flags\);\n#endif\n", "hot stat declaration"),
    ]
    for pattern, label in stat_patterns:
        stat_text, count = re.subn(pattern, "\\n", stat_text, count=1, flags=re.MULTILINE)
        if count not in (0, 1):
            raise RuntimeError(f"fs/stat.c {label}: expected 0 or 1 blocks; found {count}")
    stat_call_pattern = r"\n#if defined\(CONFIG_KSU\) && !defined\(CONFIG_KSU_TAMPER_SYSCALL_TABLE\)\n\s*ksu_handle_stat\(&dfd, &filename, &flag\);\n#endif\n"
    stat_text, stat_call_count = re.subn(stat_call_pattern, "\\n", stat_text, flags=re.MULTILINE)
    if stat_call_count not in (0, 3):
        raise RuntimeError(f"fs/stat.c generic stat calls: expected 0 or 3 blocks; found {stat_call_count}")
    stat_path.write_text(stat_text, encoding="utf-8")
    report_lines.append("fs/stat.c: removed generic KSUN stat hooks; Xen manual-hook script supplies the native hook")

    # Xen's baseline already uses the two-argument KSUN manual-hook ABI.
    # Accept that native hook as-is; only adapt the legacy three-argument form
    # when it is actually present, and never insert a duplicate call.
    sys_path = target / "kernel/sys.c"
    sys_text = sys_path.read_text(encoding="utf-8")
    legacy_decl = (
        r"\n#if defined\(CONFIG_KSU\) && !defined\(CONFIG_KSU_TAMPER_SYSCALL_TABLE\)\n"
        r"extern int ksu_handle_setresuid\(uid_t ruid, uid_t euid, uid_t suid\);\n"
        r"#endif\n"
    )
    manual_decl = (
        "#if defined(CONFIG_KSU) && defined(CONFIG_KSU_MANUAL_HOOK)\n"
        "extern int ksu_handle_setresuid(uid_t old_uid, uid_t new_uid);\n"
        "#endif"
    )
    sys_text, legacy_decl_count = re.subn(legacy_decl, "\\n" + manual_decl + "\\n", sys_text, count=1, flags=re.MULTILINE)
    if legacy_decl_count not in (0, 1):
        raise RuntimeError("kernel/sys.c: expected 0 or 1 legacy setresuid declarations")
    if sys_text.count("extern int ksu_handle_setresuid(uid_t old_uid, uid_t new_uid);") != 1:
        raise RuntimeError("kernel/sys.c: expected exactly one two-argument KSUN manual-hook declaration")

    legacy_call = (
        r"\n#if defined\(CONFIG_KSU\) && !defined\(CONFIG_KSU_TAMPER_SYSCALL_TABLE\)\n"
        r"\s*\(void\)ksu_handle_setresuid\(ruid, euid, suid\);\n"
        r"#endif\n"
    )
    sys_text, legacy_call_count = re.subn(legacy_call, "\\n", sys_text, count=1, flags=re.MULTILINE)
    if legacy_call_count not in (0, 1):
        raise RuntimeError("kernel/sys.c: expected 0 or 1 legacy setresuid calls")

    func_start = "SYSCALL_DEFINE3(setresuid, uid_t, ruid, uid_t, euid, uid_t, suid)\\n{"
    func_end = "\\nSYSCALL_DEFINE3(getresuid,"
    if sys_text.count(func_start) != 1:
        raise RuntimeError("kernel/sys.c: expected one setresuid syscall function")
    func_begin = sys_text.index(func_start)
    func_finish = sys_text.find(func_end, func_begin)
    if func_finish < 0:
        raise RuntimeError("kernel/sys.c: getresuid boundary not found after setresuid")
    function = sys_text[func_begin:func_finish]
    ret_anchor = "\\treturn commit_creds(new);"
    manual_call = "(void)ksu_handle_setresuid(current_uid().val, ruid);"
    manual_call_count = function.count(manual_call)
    if manual_call_count == 0:
        call = (
            "#if defined(CONFIG_KSU) && defined(CONFIG_KSU_MANUAL_HOOK)\\n"
            "\\t(void)ksu_handle_setresuid(current_uid().val, ruid);\\n"
            "#endif\\n"
        )
        if function.count(ret_anchor) != 1:
            raise RuntimeError("kernel/sys.c: expected one setresuid commit_creds return")
        function = function.replace(ret_anchor, call + ret_anchor, 1)
    elif manual_call_count == 1:
        if function.index(manual_call) > function.index(ret_anchor):
            raise RuntimeError("kernel/sys.c: existing manual hook is after commit_creds")
    else:
        raise RuntimeError("kernel/sys.c: duplicate KSUN manual-hook calls detected")
    sys_text = sys_text[:func_begin] + function + sys_text[func_finish:]
    sys_path.write_text(sys_text, encoding="utf-8")
    report_lines.append("kernel/sys.c: retained the existing KSUN two-argument manual hook or adapted the legacy call without duplication")

    # Xen already uses the KSUN SELinux domain. Convert only a legacy "su"
    # context; accept the correct "ksu" context without rewriting it.
    selinux_hooks_path = target / "security/selinux/hooks.c"
    selinux_hooks = selinux_hooks_path.read_text(encoding="utf-8")
    old_context = 'security_secctx_to_secid("u:r:su:s0", strlen("u:r:su:s0"), &ksu_sid);'
    new_context = 'security_secctx_to_secid("u:r:ksu:s0", strlen("u:r:ksu:s0"), &ksu_sid);'
    old_count = selinux_hooks.count(old_context)
    new_count = selinux_hooks.count(new_context)
    if old_count == 1 and new_count == 0:
        selinux_hooks = selinux_hooks.replace(old_context, new_context, 1)
    elif old_count == 0 and new_count == 1:
        pass
    else:
        raise RuntimeError(f"security/selinux/hooks.c: expected one legacy or current KSUN context; old={old_count}, current={new_count}")
    selinux_hooks_path.write_text(selinux_hooks, encoding="utf-8")
    report_lines.append('security/selinux/hooks.c: preserved the current "u:r:ksu:s0" SELinux domain or converted the legacy "su" context')

    # Restore the correct ARM64 capability and disabled-hook config. These are
    # deliberately different: HAVE_KPROBES describes platform capability;
    # KPROBES itself remains disabled for Xen-Kernel's manual-hook setup.
    defconfig_path = target / "arch/arm64/configs/vayu_defconfig"
    defconfig = defconfig_path.read_text(encoding="utf-8")
    defconfig = ensure_defconfig_symbol(defconfig, "CONFIG_KPROBES", "not-a-value")
    # Convert the temporary sentinel into the Kconfig "not set" syntax.
    defconfig = defconfig.replace("CONFIG_KPROBES=not-a-value", "# CONFIG_KPROBES is not set")
    defconfig = ensure_defconfig_symbol(defconfig, "CONFIG_HAVE_KPROBES", "y")
    # These were emitted as invalid "=n" assignments by the upstream reference.
    for symbol in ("CONFIG_KPROBE_EVENTS", "CONFIG_KPROBE_EVENT"):
        defconfig = re.sub(rf"(?m)^#?{re.escape(symbol)}(?:=.*| is not set)\s*\n?", "", defconfig)
    # SUSFS features are valid only once the KSUN compatibility overlay declares the symbol.
    for symbol in ("CONFIG_KSU", "CONFIG_KSU_SUSFS"):
        pattern = re.compile(rf"(?m)^(?:# )?{re.escape(symbol)}(?:=.*| is not set)\s*$")
        count = len(pattern.findall(defconfig))
        if count > 1:
            defconfig = pattern.sub("", defconfig)
        if not re.search(rf"(?m)^{re.escape(symbol)}=y$", defconfig):
            if symbol == "CONFIG_KSU":
                raise RuntimeError("vayu_defconfig: CONFIG_KSU=y missing; refusing to guess insertion point")
            marker = "CONFIG_KSU=y\n"
            if defconfig.count(marker) != 1:
                raise RuntimeError("vayu_defconfig: cannot uniquely locate CONFIG_KSU=y")
            defconfig = defconfig.replace(marker, marker + "CONFIG_KSU_SUSFS=y\n", 1)
    defconfig_path.write_text(defconfig, encoding="utf-8")
    report_lines.append("vayu_defconfig: kept CONFIG_KPROBES disabled, restored CONFIG_HAVE_KPROBES=y, removed invalid KPROBE*=n assignments, ensured KSU/SUSFS symbols")

    # Remove trailing whitespace from files changed by the clean three-way merge.
    normalized = 0
    for raw in clean_files.read_text(encoding="utf-8").splitlines():
        rel = raw.strip()
        if not rel:
            continue
        path = target / rel
        if not path.is_file():
            raise RuntimeError(f"Clean merge report references missing file: {rel}")
        before = path.read_text(encoding="utf-8")
        normalize_whitespace(path)
        after = path.read_text(encoding="utf-8")
        if before != after:
            normalized += 1
            report_lines.append(f"{rel}: normalized trailing whitespace")

    reports.mkdir(parents=True, exist_ok=True)
    (reports / "normalization.txt").write_text(
        "\n".join(report_lines) + "\n", encoding="utf-8"
    )
    print(f"Normalized candidate; files requiring whitespace cleanup: {normalized}")
    print(f"Actions recorded in {reports / 'normalization.txt'}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
