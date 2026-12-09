# SPDX-License-Identifier: GPL-3.0
"""Idempotent APT repository and kernel pinning preparation for RoboPi2."""
import os
from pathlib import Path
import re
import tempfile

ROS2_SOURCES = Path('/etc/apt/sources.list.d/ros2.sources')
ROS2_OLD_URL = 'http://packages.ros.org/ros2/ubuntu'
ROS2_NEW_URL = 'https://mirrors.tuna.tsinghua.edu.cn/ros2/ubuntu'

KERNEL_PREF_PATH = Path('/etc/apt/preferences.d/robopi2-kernel.pref')
KERNEL_PACKAGES = ('linux-image-current-rockchip64', 'linux-dtb-current-rockchip64')
KERNEL_PREF_CONTENT = (
    'Package: linux-image-current-rockchip64 linux-dtb-current-rockchip64\n'
    'Pin: release o=Armbian\n'
    'Pin-Priority: -1\n'
)


def _atomic_write(path: Path, content: str, mode: int = 0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w',
            encoding='utf-8',
            newline='\n',
            dir=path.parent,
            prefix=f'.{path.name}.',
            delete=False,
        ) as stream:
            tmp_name = stream.name
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, path)
    finally:
        if tmp_name and os.path.exists(tmp_name):
            os.unlink(tmp_name)


def ensure_ros2_tuna_mirror(path: Path = ROS2_SOURCES) -> bool:
    """Switch ros2.sources to TUNA mirror and deb-only, dereferencing symlinks."""
    path = Path(path)
    if not path.exists():
        return False
    source = path.resolve(strict=True)
    original = source.read_text(encoding='utf-8')
    updated = original.replace(ROS2_OLD_URL, ROS2_NEW_URL)
    updated = re.sub(r'^Types:\s*deb\s+deb-src\b', 'Types: deb', updated, flags=re.MULTILINE)
    if not path.is_symlink() and updated == original:
        return False
    _atomic_write(path, updated)
    return True


def ensure_kernel_pin(path: Path = KERNEL_PREF_PATH) -> bool:
    """Pin Armbian kernel and DTB packages to -1 so RoboPi2 packages are preserved."""
    path = Path(path)
    if path == KERNEL_PREF_PATH and not path.parent.is_dir():
        return False
    if path.is_file() and not path.is_symlink():
        if path.read_text(encoding='utf-8') == KERNEL_PREF_CONTENT:
            return False
    _atomic_write(path, KERNEL_PREF_CONTENT)
    return True


def parse_apt_policy(output: str) -> dict:
    """Parse Installed and Candidate versions from `apt-cache policy` output."""
    policy = {}
    current = None
    for line in output.splitlines():
        header = re.match(r'^([^\s:]+):$', line)
        if header:
            current = header.group(1)
            policy[current] = [None, None]
            continue
        if current is None:
            continue
        installed = re.match(r'^\s+Installed:\s+(.+)$', line)
        if installed:
            value = installed.group(1).strip()
            policy[current][0] = None if value in ('(none)', '') else value
            continue
        candidate = re.match(r'^\s+Candidate:\s+(.+)$', line)
        if candidate:
            value = candidate.group(1).strip()
            policy[current][1] = None if value in ('(none)', '') else value
    return {pkg: (pair[0], pair[1]) for pkg, pair in policy.items()}


def packages_needing_alignment(policy: dict, packages=KERNEL_PACKAGES) -> list:
    """Return installed kernel/DTB packages whose version differs from the pinned candidate."""
    to_align = []
    for pkg in packages:
        installed, candidate = policy.get(pkg, (None, None))
        if installed is not None and candidate is not None and installed != candidate:
            to_align.append(pkg)
    return to_align


def ensure_kernel_aligned(emit, run, apt_options) -> bool:
    """Downgrade/reinstall kernel & DTB only when installed version differs from candidate."""
    policy_proc = run(['apt-cache', 'policy', *KERNEL_PACKAGES], 30)
    if policy_proc.returncode:
        raise RuntimeError(
            f'apt-cache exit={policy_proc.returncode}: '
            + (policy_proc.stderr or policy_proc.stdout)[-4000:]
        )
    policy = parse_apt_policy(policy_proc.stdout)
    to_align = packages_needing_alignment(policy)
    if not to_align:
        emit('apt-kernel-pin', '内核与设备树版本已与目标源一致，无需降级')
        return False
    emit('apt-kernel-pin', '检测到内核/设备树与目标源不一致，执行对齐：' + ', '.join(to_align))
    install_proc = run(['apt-get', *apt_options, '--allow-downgrades', 'install', *to_align], 1200)
    if install_proc.returncode:
        raise RuntimeError(
            f'apt-get exit={install_proc.returncode}: '
            + (install_proc.stderr or install_proc.stdout)[-4000:]
        )
    return True
