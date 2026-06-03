import asyncio
import json
from pathlib import Path
import shutil
from collections.abc import Awaitable, Callable

import yaml


LogCallback = Callable[[str], Awaitable[None] | None]


async def run_cmd(cmd: list[str], cwd: Path | None = None, timeout: int = 300) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(cwd) if cwd else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        raise
    return proc.returncode, stdout.decode(errors="replace"), stderr.decode(errors="replace")


async def run_cmd_stream(
    cmd: list[str],
    cwd: Path | None = None,
    timeout: int = 300,
    on_log: LogCallback | None = None,
) -> tuple[int, str]:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(cwd) if cwd else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    output: list[str] = []

    async def emit(line: str) -> None:
        output.append(line)
        if on_log:
            result = on_log(line)
            if result is not None:
                await result

    async def read_output() -> None:
        assert proc.stdout is not None
        while True:
            raw = await proc.stdout.readline()
            if not raw:
                break
            await emit(raw.decode(errors="replace").rstrip())

    try:
        await asyncio.wait_for(read_output(), timeout=timeout)
        returncode = await asyncio.wait_for(proc.wait(), timeout=5)
    except asyncio.TimeoutError:
        proc.kill()
        await emit(f"Command timed out after {timeout}s: {' '.join(cmd)}")
        raise
    return returncode, "\n".join(output)


async def docker_ok() -> tuple[bool, str]:
    code, out, err = await run_cmd(["docker", "version", "--format", "{{json .Server}}"], timeout=20)
    return code == 0, out or err


async def compose_config_ok(
    workdir: Path,
    compose_file: str,
    project_name: str | None = None,
) -> tuple[bool, str]:
    cmd = ["docker", "compose"]
    if project_name:
        cmd += ["-p", project_name]
    cmd += ["-f", compose_file, "config"]
    code, out, err = await run_cmd(cmd, cwd=workdir, timeout=60)
    return code == 0, out if code == 0 else err


async def compose_pull(
    workdir: Path,
    compose_file: str,
    timeout: int,
    project_name: str | None = None,
    on_log: LogCallback | None = None,
) -> tuple[bool, str]:
    cmd = ["docker", "compose"]
    if project_name:
        cmd += ["-p", project_name]
    cmd += ["-f", compose_file, "pull"]
    code, out = await run_cmd_stream(cmd, cwd=workdir, timeout=timeout, on_log=on_log)
    return code == 0, out


async def compose_up(
    workdir: Path,
    compose_file: str,
    project_name: str | None,
    remove_orphans: bool,
    timeout: int,
    on_log: LogCallback | None = None,
) -> tuple[bool, str]:
    cmd = ["docker", "compose"]
    if project_name:
        cmd += ["-p", project_name]
    cmd += ["-f", compose_file, "up", "-d"]
    if remove_orphans:
        cmd.append("--remove-orphans")
    code, out = await run_cmd_stream(cmd, cwd=workdir, timeout=timeout, on_log=on_log)
    return code == 0, out


async def compose_ps(workdir: Path, compose_file: str, project_name: str | None = None) -> list[dict]:
    cmd = ["docker", "compose"]
    if project_name:
        cmd += ["-p", project_name]
    cmd += ["-f", compose_file, "ps", "--format", "json"]
    code, out, err = await run_cmd(cmd, cwd=workdir, timeout=60)
    if code != 0:
        raise RuntimeError(err)
    return [json.loads(line) for line in out.splitlines() if line.strip()]


async def compose_down(workdir: Path, compose_file: str, project_name: str | None, timeout: int) -> tuple[bool, str]:
    cmd = ["docker", "compose"]
    if project_name:
        cmd += ["-p", project_name]
    cmd += ["-f", compose_file, "down"]
    code, out, err = await run_cmd(cmd, cwd=workdir, timeout=timeout)
    return code == 0, out if code == 0 else err


async def backup_named_volumes(
    compose_path: Path,
    backup_dir: Path,
    project_name: str | None,
    timeout: int,
) -> list[dict]:
    backup_dir.mkdir(parents=True, exist_ok=True)
    data = yaml.safe_load(compose_path.read_text()) or {}
    volumes = data.get("volumes") or {}
    if not isinstance(volumes, dict):
        return []

    project = project_name or compose_path.parent.name
    results: list[dict] = []
    for logical_name, config in volumes.items():
        if isinstance(config, dict) and config.get("external"):
            volume_name = config.get("name") or logical_name
        elif isinstance(config, dict) and config.get("name"):
            volume_name = config["name"]
        else:
            volume_name = f"{project}_{logical_name}"

        archive_name = f"{volume_name}.tgz"
        code, out, err = await run_cmd(
            [
                "docker",
                "run",
                "--rm",
                "-v",
                f"{volume_name}:/volume:ro",
                "-v",
                f"{backup_dir}:/backup",
                "alpine:3.20",
                "sh",
                "-c",
                f"cd /volume && tar czf /backup/{archive_name} .",
            ],
            timeout=timeout,
        )
        results.append(
            {
                "volume": volume_name,
                "archive": str(backup_dir / archive_name),
                "ok": code == 0,
                "output": out if code == 0 else err,
            }
        )
    return results


def copy_compose(src: Path, dst_workdir: Path, compose_file: str) -> Path:
    dst_workdir.mkdir(parents=True, exist_ok=True)
    dst = dst_workdir / compose_file
    if dst.exists():
        shutil.copy2(dst, dst.with_suffix(dst.suffix + ".previous"))
    shutil.copy2(src, dst)
    return dst
