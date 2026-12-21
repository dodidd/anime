# -*- coding: utf-8 -*-
"""Download-client detection and command-line handoff for Thunder and BitComet."""
import os
import re
import shutil
import subprocess
from pathlib import Path

CLIENT_INFO = {
    "thunder": {"name": "迅雷", "short": "迅雷"},
    "bitcomet": {"name": "BitComet", "short": "BitComet"},
}
CLIENT_ORDER = ["thunder", "bitcomet"]
CLIENT_MODE_LABELS = {
    "auto": "自动（优先迅雷）",
    "thunder": "迅雷",
    "bitcomet": "BitComet",
}


class ClientError(RuntimeError):
    pass


def _windows_registry():
    try:
        import winreg  # type: ignore
        return winreg
    except Exception:
        return None


def _reg_default(winreg, root, path):
    try:
        key = winreg.OpenKey(root, path)
        try:
            value, _kind = winreg.QueryValueEx(key, "")
            return str(value)
        finally:
            winreg.CloseKey(key)
    except Exception:
        return ""


def _reg_value(winreg, root, path, name):
    try:
        key = winreg.OpenKey(root, path)
        try:
            value, _kind = winreg.QueryValueEx(key, name)
            return value
        finally:
            winreg.CloseKey(key)
    except Exception:
        return None


def parse_exe_from_command(command):
    """Extract the executable path from a registry command or DisplayIcon value."""
    if not command:
        return ""
    text = str(command).strip()
    quoted = re.match(r'^"([^"]+)"', text)
    if quoted:
        value = quoted.group(1)
    else:
        # Unquoted paths are ambiguous, but registry commands normally quote.
        value = text.split(" ")[0]
    value = os.path.expandvars(value).strip().strip('"')
    # DisplayIcon commonly appends ",0" for the icon index.
    value = re.sub(r",\s*-?\d+\s*$", "", value)
    if not value:
        return ""
    return value


def _candidate_paths(base_dir, names):
    results = []
    if not base_dir:
        return results
    base = Path(os.path.expandvars(base_dir))
    for name in names:
        results.append(base / name)
    return results


def _uninstall_records(winreg):
    roots = []
    if hasattr(winreg, "HKEY_LOCAL_MACHINE"):
        roots.append((winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"))
        roots.append((winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"))
    if hasattr(winreg, "HKEY_CURRENT_USER"):
        roots.append((winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"))
    records = []
    for root, path in roots:
        try:
            key = winreg.OpenKey(root, path)
        except Exception:
            continue
        try:
            count = winreg.QueryInfoKey(key)[0]
            for index in range(count):
                try:
                    sub_name = winreg.EnumKey(key, index)
                except OSError:
                    continue
                record = {}
                for field in ("DisplayName", "InstallLocation", "DisplayIcon"):
                    record[field] = _reg_value(winreg, root, path + "\\" + sub_name, field)
                if record.get("DisplayName"):
                    records.append(record)
        finally:
            try:
                winreg.CloseKey(key)
            except Exception:
                pass
    return records


def _collect_windows_paths(key, winreg):
    """Return an ordered, de-duplicated list of likely executable paths."""
    candidates = []
    if key == "thunder":
        names = [
            r"Thunder Network\Thunder\Program\Thunder.exe",
            r"Thunder Network\Thunder\Thunder.exe",
        ]
        for env in ("ProgramFiles(x86)", "ProgramFiles", "ProgramW6432", "LOCALAPPDATA"):
            base = os.environ.get(env)
            if base:
                for name in names:
                    candidates.append(Path(base) / name)
        candidates.append(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Thunder Network" / "Thunder" / "Program" / "Thunder.exe")
        commands = [
            r"thunder\shell\open\command",
            r"Xunlei.Bittorrent.6\shell\open\command",
        ]
        for command_path in commands:
            command = _reg_default(winreg, winreg.HKEY_CLASSES_ROOT, command_path)
            exe = parse_exe_from_command(command)
            if exe:
                candidates.insert(0, Path(exe))
        for record in _uninstall_records(winreg):
            display = str(record.get("DisplayName") or "")
            if "迅雷" not in display and "thunder" not in display.lower():
                continue
            if "影音" in display:
                continue
            icon = parse_exe_from_command(record.get("DisplayIcon"))
            if icon:
                candidates.insert(0, Path(icon))
            install = record.get("InstallLocation")
            if install:
                candidates.extend(_candidate_paths(install, ["Thunder.exe", r"Program\Thunder.exe"]))
        return candidates

    if key == "bitcomet":
        for env in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
            base = os.environ.get(env)
            if base:
                candidates.append(Path(base) / "BitComet" / "BitComet.exe")
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local) / "Programs" / "BitComet" / "BitComet.exe")
            candidates.append(Path(local) / "BitComet" / "BitComet.exe")
        for record in _uninstall_records(winreg):
            display = str(record.get("DisplayName") or "")
            if "bitcomet" not in display.lower() and "比特彗星" not in display:
                continue
            icon = parse_exe_from_command(record.get("DisplayIcon"))
            if icon:
                candidates.insert(0, Path(icon))
            install = record.get("InstallLocation")
            if install:
                candidates.extend(_candidate_paths(install, ["BitComet.exe"]))
        return candidates
    return []


def _looks_like_exe(path, names):
    try:
        p = Path(path)
        return p.is_file() and p.name.lower() in names
    except OSError:
        return False


def detect_clients():
    """Detect Thunder and BitComet. Returns a dict keyed by client id."""
    result = {
        key: {"key": key, "name": CLIENT_INFO[key]["name"], "found": False, "path": "", "source": ""}
        for key in CLIENT_ORDER
    }
    if os.name == "nt":
        winreg = _windows_registry()
        if winreg is None:
            return result
        for key, names in (("thunder", {"thunder.exe"}), ("bitcomet", {"bitcomet.exe"})):
            for candidate in _collect_windows_paths(key, winreg):
                if _looks_like_exe(candidate, names):
                    result[key]["found"] = True
                    result[key]["path"] = str(Path(candidate).resolve())
                    result[key]["source"] = "registry-or-install"
                    break
    else:
        for key, names in (("thunder", ("thunder", "thunder.exe")), ("bitcomet", ("bitcomet", "bitcomet.exe"))):
            for name in names:
                found = shutil.which(name)
                if found:
                    result[key]["found"] = True
                    result[key]["path"] = str(Path(found).resolve())
                    result[key]["source"] = "PATH"
                    break
    return result


def _infer_key(mode, path):
    if mode in CLIENT_INFO:
        return mode
    name = Path(path).name.lower()
    if "bitcomet" in name:
        return "bitcomet"
    # Thunder executables are called Thunder.exe (and occasionally xllite.exe).
    return "thunder"


def resolve_client(settings, detection=None):
    """Resolve the active download client or raise ClientError with a Chinese message."""
    settings = settings or {}
    detection = detection or detect_clients()
    mode = str(settings.get("download_client") or "auto")
    if mode not in ("auto", "thunder", "bitcomet"):
        mode = "auto"
    override = str(settings.get("client_path") or "").strip()
    override = os.path.expandvars(os.path.expanduser(override)) if override else ""

    if override:
        if not os.path.isfile(override):
            raise ClientError("指定的下载客户端程序不存在：{}".format(override))
        key = _infer_key(mode, override)
        path = str(Path(override).resolve())
    elif mode == "auto":
        key = ""
        for candidate in CLIENT_ORDER:
            if detection[candidate]["found"]:
                key = candidate
                break
        if not key:
            raise ClientError("未检测到迅雷或 BitComet。请先安装客户端，或在设置中填写客户端程序路径")
        path = detection[key]["path"]
    else:
        key = mode
        if not detection[key]["found"]:
            raise ClientError("未检测到{}。请先安装客户端，或在设置中填写客户端程序路径".format(CLIENT_INFO[key]["name"]))
        path = detection[key]["path"]
    if not os.path.isfile(path):
        raise ClientError("下载客户端程序不存在：{}".format(path))
    return {
        "key": key,
        "name": CLIENT_INFO[key]["name"],
        "short": CLIENT_INFO[key]["short"],
        "path": path,
        "mode": mode,
        "override": bool(override),
    }


def client_status(settings, detection=None):
    """Status object for the API, without raising when no client is available."""
    detection = detection or detect_clients()
    mode = str((settings or {}).get("download_client") or "auto")
    status = {
        "mode": mode,
        "mode_label": CLIENT_MODE_LABELS.get(mode, CLIENT_MODE_LABELS["auto"]),
        "path_override": str((settings or {}).get("client_path") or ""),
        "detected": detection,
        "available": False,
        "resolved": "",
        "key": "",
        "name": "",
        "path": "",
        "error": "",
    }
    try:
        resolved = resolve_client(settings, detection)
    except ClientError as exc:
        status["error"] = str(exc)
        return status
    status.update({
        "available": True,
        "resolved": resolved["key"],
        "key": resolved["key"],
        "name": resolved["name"],
        "short": resolved["short"],
        "path": resolved["path"],
    })
    return status


def client_launch_args(key, path, target, is_magnet):
    """Build the command-line invocation for the selected client.

    Thunder's registered protocol commands are:
      Thunder.exe "magnet:?..." -StartType:magnet
      Thunder.exe "C:\\...\\file.torrent" -StartType:torrent
    BitComet's documented command line supports:
      BitComet.exe --url "magnet:?..." --silent
      BitComet.exe "C:\\...\\file.torrent" --silent
    """
    if key == "thunder":
        return [path, target, "-StartType:magnet" if is_magnet else "-StartType:torrent"]
    if key == "bitcomet":
        if is_magnet:
            return [path, "--url", target, "--silent"]
        return [path, target, "--silent"]
    raise ClientError("不支持的下载客户端: {}".format(key))


def launch_client(client, target, is_magnet=False):
    """Hand a magnet link or local .torrent file to Thunder / BitComet."""
    args = client_launch_args(client["key"], client["path"], target, bool(is_magnet))
    try:
        subprocess.Popen(
            args,
            cwd=os.path.dirname(client["path"]) or None,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
    except OSError as exc:
        raise ClientError("启动{}失败：{}".format(client.get("name", "客户端"), exc))
    return args
