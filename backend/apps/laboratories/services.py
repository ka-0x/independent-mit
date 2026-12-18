"""Isolated student-code execution.

Two execution backends:
 1. Docker (preferred, used automatically when `docker` is installed and
    LAB_USE_DOCKER is not "false"): no network, memory/CPU/pids limits,
    read-only bind mount of a temporary directory, non-root user.
 2. Local restricted subprocess (fallback when Docker is not installed):
    temporary directory, stripped environment, POSIX resource limits
    (CPU time, address space, file size, open files, processes), hard timeout,
    no shell, output truncation, full cleanup.

The local fallback limits resource abuse but is NOT a security boundary
against hostile code reading the host filesystem. For hostile submissions use
Docker or another sandbox. See docs/SECURITY_ARCHITECTURE.md.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

from django.conf import settings

SUPPORTED_LANGUAGES = ("python", "c", "cpp", "riscv")


class SandboxError(Exception):
    pass


def _language_config(language):
    if language == "python":
        return {"source": "main.py", "docker_image": "python:3.12-slim", "run_cmd": ["python", "-I", "main.py"], "compile": None}
    if language == "c":
        return {"source": "main.c", "docker_image": "gcc:14", "run_cmd": ["./main"], "compile": ["gcc", "-std=c11", "-O2", "-Wall", "-o", "main", "main.c", "-lm"]}
    if language == "cpp":
        return {"source": "main.cpp", "docker_image": "gcc:14", "run_cmd": ["./main"], "compile": ["g++", "-std=c++20", "-O2", "-Wall", "-o", "main", "main.cpp"]}
    if language == "riscv":
        return {"source": "main.s", "docker_image": "riscv64/ubuntu:24.04", "run_cmd": ["qemu-riscv64", "./main"], "compile": ["riscv64-linux-gnu-gcc", "-static", "-o", "main", "main.s"]}
    raise SandboxError(f"Unsupported language: {language}")


def _toolchain_available(language):
    if language == "python":
        return True
    if language == "c":
        return shutil.which("gcc") is not None
    if language == "cpp":
        return shutil.which("g++") is not None
    if language == "riscv":
        return shutil.which("riscv64-linux-gnu-gcc") is not None and shutil.which("qemu-riscv64") is not None
    return False


def _docker_available():
    if os.environ.get("LAB_USE_DOCKER", "auto").lower() == "false":
        return False
    return shutil.which("docker") is not None


def _truncate(text):
    limit = settings.LAB_MAX_OUTPUT_CHARS
    if text is None:
        return ""
    return text if len(text) <= limit else text[:limit] + f"\n… [output truncated at {limit} characters]"


def _limit_setter(cpu_seconds, memory_mb):
    def setter():
        try:
            import resource

            os.setsid()
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
            resource.setrlimit(resource.RLIMIT_AS, (memory_mb * 1024 * 1024, memory_mb * 1024 * 1024))
            resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024))
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        except Exception:
            pass
    return setter


def _clean_env(tmpdir):
    return {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": tmpdir, "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}


def _run_local(cmd, tmpdir, stdin_text, timeout, memory_mb, cpu_seconds):
    started = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=tmpdir, input=stdin_text, text=True, capture_output=True,
            timeout=timeout, env=_clean_env(tmpdir), preexec_fn=_limit_setter(cpu_seconds, memory_mb),
        )
        timed_out = proc.returncode in (-24, -9)  # SIGXCPU / SIGKILL from the CPU-time limit
        stderr = proc.stderr
        if timed_out:
            stderr = (stderr or "") + f"\nExecution stopped: CPU time limit ({cpu_seconds}s) exceeded."
        return {
            "stdout": _truncate(proc.stdout), "stderr": _truncate(stderr),
            "exit_code": proc.returncode, "timed_out": timed_out,
            "runtime_ms": int((time.monotonic() - started) * 1000), "backend": "local-rlimit",
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "stdout": _truncate(exc.stdout.decode() if isinstance(exc.stdout, bytes) else exc.stdout),
            "stderr": _truncate((exc.stderr.decode() if isinstance(exc.stderr, bytes) else exc.stderr) or "") + f"\nExecution stopped after {timeout}s timeout.",
            "exit_code": -9, "timed_out": True,
            "runtime_ms": int((time.monotonic() - started) * 1000), "backend": "local-rlimit",
        }


def _docker_cleanup(name):
    """Force-remove a sandbox container after a client-side timeout."""
    try:
        subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    except Exception:
        pass


def _run_docker(cmd, tmpdir, stdin_text, timeout, memory_mb, image):
    started = time.monotonic()
    container_name = f"imit-lab-run-{uuid.uuid4().hex[:12]}"
    docker_cmd = [
        "docker", "run", "--rm", "--name", container_name, "-i",
        "--network", "none",
        "--memory", f"{memory_mb}m", "--memory-swap", f"{memory_mb}m",
        "--cpus", "1", "--pids-limit", "64",
        "--read-only", "--tmpfs", "/tmp:rw,size=16m",
        "--user", "65534:65534",
        "-v", f"{tmpdir}:/work:ro", "-w", "/work",
        image,
    ] + cmd
    try:
        proc = subprocess.run(docker_cmd, input=stdin_text, text=True, capture_output=True, timeout=timeout + 5)
        timed_out = proc.returncode == 124 or "timed out" in (proc.stderr or "").lower()
        return {
            "stdout": _truncate(proc.stdout), "stderr": _truncate(proc.stderr),
            "exit_code": proc.returncode, "timed_out": timed_out,
            "runtime_ms": int((time.monotonic() - started) * 1000), "backend": "docker",
        }
    except subprocess.TimeoutExpired:
        _docker_cleanup(container_name)
        return {"stdout": "", "stderr": f"Execution stopped after {timeout}s timeout.", "exit_code": -9, "timed_out": True,
                "runtime_ms": int((time.monotonic() - started) * 1000), "backend": "docker"}


def run_code(language="python", code="", stdin_text="", time_limit=5, memory_mb=256, compile_timeout=30):
    """Execute a program in isolation and return a result dict.

    Returns {"ok": bool, "stdout", "stderr", "exit_code", "timed_out", "runtime_ms", "backend", "language", "error"}.
    """
    if not settings.LAB_EXECUTION_ENABLED:
        raise SandboxError("Code execution is disabled on this server (LAB_EXECUTION_ENABLED=false).")
    cfg = _language_config(language)
    if not _toolchain_available(language):
        return {"ok": False, "stdout": "", "stderr": "", "exit_code": None, "timed_out": False, "runtime_ms": 0,
                "backend": None, "language": language,
                "error": f"The {language} toolchain is not installed on this machine. This language is unavailable until the toolchain is installed."}
    time_limit = max(1, min(int(time_limit or 5), 30))
    memory_mb = max(64, min(int(memory_mb or 256), 2048))
    use_docker = _docker_available() and os.environ.get("LAB_USE_DOCKER", "auto").lower() == "true" or (os.environ.get("LAB_USE_DOCKER", "auto") == "auto" and _docker_available())
    tmpdir = tempfile.mkdtemp(prefix="imit-lab-")
    try:
        source_path = os.path.join(tmpdir, cfg["source"])
        with open(source_path, "w", encoding="utf-8") as fh:
            fh.write(code or "")
        # The Docker run container uses the unprivileged user nobody (65534),
        # so the temporary directory and source files must be world-readable.
        if use_docker:
            os.chmod(tmpdir, 0o755)
            os.chmod(source_path, 0o644)
        backend = "docker" if use_docker else "local-rlimit"

        if cfg["compile"]:
            if use_docker:
                compile_name = f"imit-lab-compile-{uuid.uuid4().hex[:12]}"
                compile_cmd = ["docker", "run", "--rm", "--name", compile_name, "--network", "none", "--memory", "1024m", "--cpus", "1",
                               "-v", f"{tmpdir}:/work", "-w", "/work", cfg["docker_image"]] + cfg["compile"]
                try:
                    comp = subprocess.run(compile_cmd, text=True, capture_output=True, timeout=compile_timeout)
                except subprocess.TimeoutExpired:
                    _docker_cleanup(compile_name)
                    raise
            else:
                comp = subprocess.run(cfg["compile"], cwd=tmpdir, text=True, capture_output=True, timeout=compile_timeout,
                                      env=_clean_env(tmpdir), preexec_fn=_limit_setter(compile_timeout, 1024))
            if comp.returncode != 0:
                return {"ok": False, "stdout": _truncate(comp.stdout), "stderr": _truncate(comp.stderr), "exit_code": comp.returncode,
                        "timed_out": False, "runtime_ms": 0, "backend": backend, "language": language, "stage": "compile",
                        "error": "Compilation failed."}

        if use_docker:
            result = _run_docker(cfg["run_cmd"], tmpdir, stdin_text, time_limit, memory_mb, cfg["docker_image"])
        else:
            cmd = [sys.executable, "-I", cfg["source"]] if language == "python" else cfg["run_cmd"]
            result = _run_local(cmd, tmpdir, stdin_text, time_limit, memory_mb, time_limit)
        result.update({"ok": result["exit_code"] == 0 and not result["timed_out"], "language": language, "stage": "run", "error": None})
        return result
    except subprocess.TimeoutExpired:
        return {"ok": False, "stdout": "", "stderr": "Compilation timed out.", "exit_code": -9, "timed_out": True, "runtime_ms": 0,
                "backend": "docker" if use_docker else "local-rlimit", "language": language, "stage": "compile", "error": "Compilation timed out."}
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def run_tests(code, language, test_cases, time_limit=5, memory_mb=256):
    """Run code against a list of test cases: [{name, stdin, expected, hidden?, comparison?: 'exact'|'numeric'|'contains'}]."""
    results = []
    for idx, tc in enumerate(test_cases or []):
        name = tc.get("name") or f"Test {idx + 1}"
        res = run_code(language, code, tc.get("stdin", ""), time_limit=time_limit, memory_mb=memory_mb)
        if res.get("error") and res.get("stage") in (None, "compile") and res.get("exit_code") is None:
            results.append({"name": name, "passed": False, "output": res.get("error") or res.get("stderr", ""), "runtime_ms": 0,
                            "expected": tc.get("expected", ""), "hidden": bool(tc.get("hidden")), "error": res.get("error")})
            return results, res
        if res.get("stage") == "compile":
            results.append({"name": name, "passed": False, "output": res.get("stderr", ""), "runtime_ms": 0,
                            "expected": tc.get("expected", ""), "hidden": bool(tc.get("hidden")), "error": "Compilation failed."})
            return results, res
        expected = tc.get("expected", "")
        comparison = tc.get("comparison", "exact")
        actual = (res.get("stdout") or "").strip()
        exp = str(expected).strip()
        if comparison == "numeric":
            try:
                passed = abs(float(actual.split()[-1]) - float(exp)) <= max(1e-6, abs(float(exp)) * 1e-6)
            except (ValueError, IndexError):
                passed = False
        elif comparison == "contains":
            passed = exp in actual
        else:
            passed = actual == exp
        passed = passed and res.get("exit_code") == 0 and not res.get("timed_out")
        results.append({"name": name, "passed": passed, "output": res.get("stdout", "") if not tc.get("hidden") else ("[hidden test]" if passed else _truncate(res.get("stderr") or res.get("stdout") or "wrong answer")),
                        "stderr": _truncate(res.get("stderr", "")), "runtime_ms": res.get("runtime_ms", 0),
                        "expected": exp if not tc.get("hidden") else "[hidden]", "hidden": bool(tc.get("hidden")),
                        "timed_out": res.get("timed_out", False)})
    return results, {"ok": all(r["passed"] for r in results), "timed_out": any(r.get("timed_out") for r in results)}
