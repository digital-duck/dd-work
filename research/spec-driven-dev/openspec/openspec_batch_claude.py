#!/usr/bin/env python3
"""Run the OpenSpec workflow for a batch of tasks, unattended (e.g. as a container background job).

    python3 openspec_batch_claude.py JOB.task-in.yaml [--out JOB.task-out.yaml] [--check]

Files are named <job>.task-in.yaml and <job>.task-out.yaml: `task-in` / `task-out` say what the file is, yaml is
its format, and <job> is the name of the batch job. The report is written next to the input unless --out is given;
the step logs go to <job>.task-logs/<timestamp>/.

For every task, in order:  propose (claude) -> check the change files exist -> validate (openspec)
-> apply (claude) -> check every task is ticked -> run the tests yourself -> archive (openspec) -> check it moved.
A step that fails stops THAT task (the later steps never run) and is recorded; the next task still runs unless
`stop_on_failure: true`. Nothing the model says is trusted: each step is checked from files and exit codes.

<job>.task-in.yaml
    project_dir: /work/app            # an OpenSpec project (has openspec/); default: the current folder
    model: claude-sonnet-5-5          # optional, passed to claude --model
    permission_mode: acceptEdits      # claude --permission-mode (default acceptEdits)
    allowed_tools: ["Bash(npm:*)"]    # extra tools for claude --allowedTools, ADDED to the defaults: Read, Glob, Grep,
                                      # Edit, Write, Bash(openspec:*) and Bash(<program>:*) for each test_command
    max_budget_usd: 10                # per claude call (default 10; 0 = no cap)
    step_timeout_s: 1800              # per step (default 1800)
    stop_on_failure: false            # true: skip the remaining tasks after a failure
    tasks:
      - name: add-search              # the change name: lower-case words joined by "-"
        description: |                # what to build; the proposal is written from this
          Full-text search over tasks ...
        test_command: "pytest -q"     # optional; run after apply, must exit 0
        archive: true                 # default true
        require_spec_delta: true      # default true: the proposal must carry at least one specs/**/spec.md
        resume: false                 # true: the change already exists, skip propose

<job>.task-out.yaml  (rewritten after every step, so a watcher sees progress)
    state: running | finished | interrupted
    summary: {total, completed, failed, skipped}
    tasks: [{name, status: pending|running|completed|failed|skipped, stage, error, steps: {stage: seconds}, log_dir}]

Exit code: 0 all tasks completed; 1 some failed; 2 bad input.
"""
from __future__ import annotations

import re
import shlex
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import click
import yaml

NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# What a headless run may do without anyone to ask: edit files and run `openspec`, plus the program of each task's
# test_command. Everything else (other shell commands, network) is refused, not prompted for.
BASE_TOOLS = ["Read", "Glob", "Grep", "Edit", "Write", "Bash(openspec:*)"]
DEFAULTS = {"permission_mode": "acceptEdits", "step_timeout_s": 1800, "stop_on_failure": False, "max_budget_usd": 10}


class StepFailed(Exception):
    def __init__(self, stage: str, error: str):
        super().__init__(error)
        self.stage, self.error = stage, error


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


SUFFIX_IN, SUFFIX_OUT = ".task-in.yaml", ".task-out.yaml"


def job_name(path: Path) -> str:
    """The batch job name: the file name without its .task-in.yaml / .task-out.yaml."""
    n = path.name
    return n[: -len(SUFFIX_IN)] if n.endswith(SUFFIX_IN) else n[: -len(SUFFIX_OUT)] if n.endswith(SUFFIX_OUT) else n


def write_yaml(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    tmp.replace(path)  # a reader never sees half a file


def load_input(path: Path) -> dict:
    try:
        cfg = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError) as e:
        raise ValueError(f"cannot read {path}: {e}")
    if not isinstance(cfg, dict) or not isinstance(cfg.get("tasks"), list) or not cfg["tasks"]:
        raise ValueError("the input needs a non-empty `tasks:` list")
    cfg = {**DEFAULTS, **cfg}
    seen = set()
    for i, t in enumerate(cfg["tasks"], 1):
        if not isinstance(t, dict):
            raise ValueError(f"task {i} is not a mapping")
        name = t.get("name")
        if not isinstance(name, str) or not NAME.match(name):
            raise ValueError(f"task {i}: name must be lower-case words joined by '-', got {name!r}")
        if name in seen:
            raise ValueError(f"task name {name!r} is used twice")
        seen.add(name)
        if not t.get("resume") and not str(t.get("description", "")).strip():
            raise ValueError(f"task {name}: a description is required (unless resume: true)")
    return cfg


class Runner:
    def __init__(self, cfg: dict, out: Path):
        self.cfg, self.out = cfg, out
        self.project = Path(cfg.get("project_dir") or ".").resolve()
        self.logs = out.resolve().parent / f"{job_name(out)}.task-logs" / datetime.now().strftime("%Y%m%dT%H%M%S")
        self.state = {
            "state": "running", "started": now(), "finished": None, "project_dir": str(self.project),
            "summary": {}, "tasks": [{"name": t["name"], "status": "pending", "stage": None, "error": None, "steps": {}, "log_dir": None}
                                     for t in cfg["tasks"]],
        }
        self.interrupted = False

    # ---- reporting
    def save(self) -> None:
        counts = {s: sum(t["status"] == s for t in self.state["tasks"]) for s in ("completed", "failed", "skipped")}
        self.state["summary"] = {"total": len(self.state["tasks"]), **counts}
        write_yaml(self.out, self.state)

    # ---- running programs (a list, never a shell string)
    def run(self, task_log: Path, stage: str, argv: list[str]) -> str:
        task_log.mkdir(parents=True, exist_ok=True)
        log = task_log / f"{stage}.log"
        try:
            p = subprocess.run(argv, cwd=self.project, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=self.cfg["step_timeout_s"])
        except FileNotFoundError:
            raise StepFailed(stage, f"program not found: {argv[0]}")
        except subprocess.TimeoutExpired:
            raise StepFailed(stage, f"timed out after {self.cfg['step_timeout_s']}s (see {log})")
        log.write_text(f"$ {shlex.join(argv)}\n[exit {p.returncode}]\n--- stdout\n{p.stdout}\n--- stderr\n{p.stderr}\n")
        if p.returncode != 0:
            tail = " ".join((p.stderr.strip() or p.stdout.strip()).split())[-300:]  # one line
            raise StepFailed(stage, f"exit {p.returncode}: {tail} (see {log})")
        return p.stdout

    def claude(self, task_log: Path, stage: str, prompt: str) -> str:
        # no session files are kept (a throwaway container), a missing stdin never blocks, and the tools are listed
        argv = ["claude", "-p", prompt, "--permission-mode", self.cfg["permission_mode"], "--no-session-persistence"]
        if self.cfg.get("model"):
            argv += ["--model", str(self.cfg["model"])]
        argv += ["--allowedTools", *self.allowed_tools()]
        if self.cfg.get("max_budget_usd"):
            argv += ["--max-budget-usd", str(self.cfg["max_budget_usd"])]
        return self.run(task_log, stage, argv)

    def allowed_tools(self) -> list[str]:
        tools = list(BASE_TOOLS) + [str(t) for t in self.cfg.get("allowed_tools") or []]
        for t in self.cfg["tasks"]:
            if t.get("test_command"):
                tools.append(f"Bash({shlex.split(t['test_command'])[0]}:*)")
        return list(dict.fromkeys(tools))

    # ---- the checks
    def change_dir(self, name: str) -> Path:
        return self.project / "openspec" / "changes" / name

    def check_proposed(self, task: dict) -> None:
        d = self.change_dir(task["name"])
        if not d.is_dir():
            raise StepFailed("check_proposal", f"claude exited 0 but {d.relative_to(self.project)}/ does not exist")
        missing = [f for f in ("proposal.md", "tasks.md") if not (d / f).is_file()]
        if missing:
            raise StepFailed("check_proposal", f"the change lacks {', '.join(missing)}")
        if task.get("require_spec_delta", True) and not list((d / "specs").glob("**/spec.md")):
            raise StepFailed("check_proposal", "the change has no spec delta (specs/**/spec.md)")

    def check_applied(self, task: dict) -> None:
        text = (self.change_dir(task["name"]) / "tasks.md").read_text()
        open_items = re.findall(r"^\s*[-*] \[ \] .*$", text, re.M)
        done = re.findall(r"^\s*[-*] \[[xX]\] ", text, re.M)
        if open_items or not done:
            raise StepFailed("check_apply", f"{len(open_items)} task(s) still open in tasks.md" if open_items else "tasks.md has no ticked task")

    def check_archived(self, task: dict) -> None:
        if self.change_dir(task["name"]).exists():
            raise StepFailed("check_archive", "the change is still under openspec/changes/")
        if not list((self.project / "openspec" / "changes" / "archive").glob(f"*{task['name']}")):
            raise StepFailed("check_archive", "the change is not in openspec/changes/archive/")

    # ---- one task
    def do_task(self, task: dict, rec: dict) -> None:
        name = task["name"]
        tlog = self.logs / name
        rec["log_dir"] = str(tlog)

        def step(stage: str, fn):
            if self.interrupted:
                raise StepFailed(stage, "interrupted")
            rec["stage"] = stage
            self.save()
            t0 = time.monotonic()
            try:
                return fn()
            finally:
                rec["steps"][stage] = round(time.monotonic() - t0, 1)

        exists = self.change_dir(name).exists()
        if task.get("resume"):
            if not exists:
                raise StepFailed("preflight", "resume: true but the change does not exist")
        else:
            if exists:
                raise StepFailed("preflight", f"change {name!r} already exists (set resume: true to continue it)")
            step("propose", lambda: self.claude(
                tlog, "propose",
                f"Use the openspec-propose skill to create the change named '{name}'. Use exactly this name. "
                f"Create all artifacts (proposal, design if needed, spec deltas, tasks). Do not implement anything.\n\n"
                f"What to build:\n{str(task['description']).strip()}"))
            step("check_proposal", lambda: self.check_proposed(task))
        step("validate", lambda: self.run(tlog, "validate", ["openspec", "validate", name, "--strict", "--json", "--no-interactive"]))
        step("apply", lambda: self.claude(
            tlog, "apply",
            f"Use the openspec-apply-change skill to implement every task of the change '{name}'. "
            f"Tick each task in tasks.md only when it is done and verified. Stop and say why if you are blocked."))
        step("check_apply", lambda: self.check_applied(task))
        if task.get("test_command"):
            step("test", lambda: self.run(tlog, "test", shlex.split(task["test_command"])))
        if task.get("archive", True):
            step("archive", lambda: self.run(tlog, "archive", ["openspec", "archive", name, "--yes"]))
            step("check_archive", lambda: self.check_archived(task))

    def main(self) -> int:
        if not (self.project / "openspec").is_dir():
            self.state.update(state="finished", finished=now(), error=f"{self.project} has no openspec/ folder (run `openspec init`)")
            self.save()
            return 2
        self.save()
        stop = False
        for task, rec in zip(self.cfg["tasks"], self.state["tasks"]):
            if stop or self.interrupted:
                rec.update(status="skipped", error="an earlier task failed" if stop else "interrupted")
                self.save()
                continue
            rec["status"] = "running"
            try:
                self.do_task(task, rec)
                rec.update(status="completed", stage="done", error=None)
            except StepFailed as e:
                rec.update(status="failed", stage=e.stage, error=e.error)
                stop = bool(self.cfg["stop_on_failure"])
            except Exception as e:  # a bug here must not lose the other tasks' results
                rec.update(status="failed", stage=rec.get("stage"), error=f"{type(e).__name__}: {e}")
                stop = bool(self.cfg["stop_on_failure"])
            self.save()
        self.state.update(state="interrupted" if self.interrupted else "finished", finished=now())
        self.save()
        return 0 if all(t["status"] == "completed" for t in self.state["tasks"]) else 1


@click.command(help=__doc__.split("\n")[0], epilog="Exit code: 0 all tasks completed, 1 some failed, 2 bad input.")
@click.argument("inp", metavar="JOB.task-in.yaml", type=click.Path(dir_okay=False, path_type=Path))
@click.option("--out", type=click.Path(dir_okay=False, path_type=Path), help="Report file (default: JOB.task-out.yaml beside the input).")
@click.option("--check", is_flag=True, help="Only validate the input file, then exit (0 valid, 2 not).")
def main(inp: Path, out: Path | None, check: bool) -> None:
    if not inp.name.endswith(SUFFIX_IN):
        sys.exit(_fail(ValueError(f"the input must be named <job>{SUFFIX_IN}, got {inp.name}")))
    out = out or inp.with_name(job_name(inp) + SUFFIX_OUT)
    try:
        cfg = load_input(inp)
    except ValueError as e:
        write_yaml(out, {"state": "finished", "error": str(e), "summary": {}, "tasks": []})
        sys.exit(_fail(e))
    if check:
        click.echo(f"ok: {len(cfg['tasks'])} task(s)")
        return
    r = Runner(cfg, out)

    def stop(*_signal_args):  # `docker stop` sends SIGTERM: finish the report, let the running step end
        r.interrupted = True
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    sys.exit(r.main())


def _fail(e: Exception) -> int:
    click.echo(f"error: {e}", err=True)
    return 2


if __name__ == "__main__":
    main()
