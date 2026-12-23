"""Compile and run a program with time and output limits.

WARNING: this limits runaway programs; it is NOT a security sandbox. Submitted
code can read and change files the server account can. Local demo use only.
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

RUN_TIMEOUT, COMPILE_TIMEOUT, MAX_OUTPUT = 5, 30, 10_000
# Only these variables reach submitted code, so API keys and passwords do not.
SAFE_ENV = ("PATH", "SYSTEMROOT", "SystemRoot", "COMSPEC", "PATHEXT", "TEMP", "TMP", "WINDIR", "LANG")
LANGUAGES = ("Python", "Java", "C", "C++")


def toolchain(language):
    """Return the executables needed, or None if not installed."""
    if language == "Python":
        return [sys.executable]
    names = {"Java": ("javac", "java"), "C": ("gcc",), "C++": ("g++",)}[language]
    found = [shutil.which(n) for n in names]
    return found if all(found) else None


def _execute(cmd, cwd, stdin, timeout):
    env = {k: os.environ[k] for k in SAFE_ENV if k in os.environ}
    env.update(HOME=cwd, PYTHONIOENCODING="utf-8")
    with open(os.path.join(cwd, "_in"), "w", encoding="utf-8", newline="\n") as f:
        f.write(stdin)
    out_path, err_path = os.path.join(cwd, "_out"), os.path.join(cwd, "_err")
    kwargs = {}
    if os.name == "posix":
        def limit():
            import resource
            resource.setrlimit(resource.RLIMIT_FSIZE, (1_000_000, 1_000_000))
            resource.setrlimit(resource.RLIMIT_CPU, (timeout + 1, timeout + 2))
        # Compilers need to write large binaries, so only limit program runs.
        kwargs = {"start_new_session": True, "preexec_fn": limit if timeout == RUN_TIMEOUT else None}
    timed_out = False
    with open(os.path.join(cwd, "_in"), "rb") as i, open(out_path, "wb") as o, open(err_path, "wb") as e:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=i, stdout=o, stderr=e, **kwargs)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            # Also stop any child processes the program started.
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            elif proc.poll() is None:
                try:
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        capture_output=True,
                        timeout=3,
                    )
                except (OSError, subprocess.SubprocessError):
                    pass
                if proc.poll() is None:
                    proc.kill()
            proc.wait(timeout=5)

    def read(path):
        with open(path, "rb") as f:
            text = f.read(MAX_OUTPUT + 1).decode("utf-8", errors="replace").replace("\r\n", "\n")
        return text[:MAX_OUTPUT] + ("\n[output truncated]" if len(text) > MAX_OUTPUT else "")

    return {"stdout": read(out_path), "stderr": read(err_path), "code": proc.returncode,
            "timed_out": timed_out}


def run_program(language, code, inputs):
    """Compile once, then run for each input. Returns (compile_error, results)."""
    tools = toolchain(language)
    if not tools:
        return "%s is not installed on this computer (see README)." % language, []
    with tempfile.TemporaryDirectory(prefix="cg_code_", ignore_cleanup_errors=True) as tmp:
        exe = os.path.join(tmp, "program.exe" if os.name == "nt" else "program")
        compile_cmd = None
        if language == "Python":
            name, run_cmd = "main.py", [tools[0], "-I", "main.py"]
        elif language == "Java":
            found = (re.search(r"public\s+(?:final\s+)?class\s+([A-Za-z_]\w*)", code)
                     or re.search(r"\bclass\s+([A-Za-z_]\w*)", code))
            cls = found.group(1) if found else "Main"
            name = cls + ".java"
            compile_cmd = [tools[0], "-encoding", "UTF-8", name]
            run_cmd = [tools[1], "-Xmx256m", "-cp", tmp, cls]
        else:
            name = "main.c" if language == "C" else "main.cpp"
            compile_cmd = [tools[0], name, "-O1", "-o", exe] + (["-lm"] if language == "C" else [])
            run_cmd = [exe]
        with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
            f.write(code)
        if compile_cmd:
            built = _execute(compile_cmd, tmp, "", COMPILE_TIMEOUT)
            if built["timed_out"] or built["code"] != 0:
                message = built["stderr"] or built["stdout"] or "Compilation timed out."
                return message.replace(tmp + os.sep, ""), []
        results = []
        for text in inputs:
            r = _execute(run_cmd, tmp, text, RUN_TIMEOUT)
            r["stderr"] = r["stderr"].replace(tmp + os.sep, "")
            results.append(r)
            if r["timed_out"]:
                break  # do not wait for every remaining test
        return None, results
