"""Recommendation-only task review loop. No task execution or policy authority."""
from dataclasses import dataclass, replace, asdict
import json

@dataclass(frozen=True)
class Task:
    task_id: str
    context: str
    revision: str
    objective: str
    next_action: str
    assumptions: tuple[str, ...]
    objection: str
    acceptance: tuple[str, ...]
    max_attempts: int = 2
    attempts: int = 0
    state: str = "DRAFT"
    evidence: tuple[str, ...] = ()
    last_verified_step: str = ""
    blocker: str = ""

    def __post_init__(self):
        for name in ("task_id", "context", "revision", "objective", "next_action", "objection"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name).strip():
                raise ValueError("missing " + name)
        for name in ("assumptions", "acceptance", "evidence"):
            items = getattr(self, name)
            if not isinstance(items, tuple) or any(not isinstance(x, str) or not x.strip() for x in items):
                raise ValueError("invalid " + name)
        if not self.assumptions or not self.acceptance:
            raise ValueError("assumptions and acceptance required")
        if type(self.max_attempts) is not int or type(self.attempts) is not int:
            raise ValueError("integer attempt limits required")
        if not 0 <= self.attempts <= self.max_attempts or self.max_attempts < 1:
            raise ValueError("invalid attempt budget")
        if self.state not in {"DRAFT", "PLANNED", "CHALLENGED", "REVIEW_READY", "BLOCKED"}:
            raise ValueError("unsupported state")
        if self.state == "REVIEW_READY" and not self.evidence:
            raise ValueError("review needs evidence")
        if self.state == "BLOCKED" and not self.blocker.strip():
            raise ValueError("blocker required")


def advance(task, current_revision, *, evidence=(), checks_passed=False):
    """Advance a proposal, never execute it. Evidence is caller-reported, not witnessed."""
    if task.state in {"BLOCKED", "REVIEW_READY"}:
        raise ValueError("terminal review state; create a reviewed successor")
    if current_revision != task.revision:
        return replace(task, state="BLOCKED", blocker="source revision changed")
    if task.attempts >= task.max_attempts:
        return replace(task, state="BLOCKED", blocker="attempt budget exhausted")
    if task.state == "DRAFT":
        return replace(task, state="PLANNED")
    if task.state == "PLANNED":
        return replace(task, state="CHALLENGED")
    if type(checks_passed) is not bool:
        raise ValueError("checks_passed must be boolean")
    if not isinstance(evidence, tuple) or any(not isinstance(x, str) or not x.strip() for x in evidence):
        raise ValueError("invalid evidence")
    if not checks_passed or not evidence:
        return replace(task, attempts=task.attempts + 1,
                       blocker="checks failed or evidence missing")
    return replace(task, state="REVIEW_READY", attempts=task.attempts + 1,
                   evidence=evidence, blocker="", last_verified_step="caller-reported checks")


def checkpoint(task):
    """Return a snapshot; caller must persist it. Not tamper-resistant storage."""
    return json.dumps({"schema": 1, "task": asdict(task)}, sort_keys=True)


def resume(snapshot, current_revision):
    data = json.loads(snapshot)
    if not isinstance(data, dict):
        raise ValueError("checkpoint must be a JSON object")
    if data.get("schema") != 1:
        raise ValueError("unsupported checkpoint schema")
    if not isinstance(data.get("task"), dict):
        raise ValueError("checkpoint is missing its task record")
    fields = data["task"]
    for key in ("assumptions", "acceptance", "evidence"):
        if not isinstance(fields.get(key), list):
            raise ValueError("invalid checkpoint sequence")
        fields[key] = tuple(fields[key])
    try:
        task = Task(**fields)
    except TypeError as exc:
        raise ValueError(f"invalid checkpoint record: {exc}") from None
    if task.revision != current_revision:
        return replace(task, state="BLOCKED", blocker="source revision changed")
    return task


def lesson_candidate(task, observation, evidence, target_context=None):
    if task.state != "REVIEW_READY":
        raise ValueError("task not review ready")
    if target_context is not None and target_context != task.context:
        raise ValueError("cross-context transfer requires a separate owner-reviewed workflow")
    if not isinstance(observation, str) or not observation.strip():
        raise ValueError("observation required")
    if not isinstance(evidence, tuple) or not evidence or any(x not in task.evidence for x in evidence):
        raise ValueError("lesson must cite task evidence")
    return {"task_id": task.task_id, "context": task.context,
            "observation": observation, "evidence": list(evidence),
            "status": "CANDIDATE", "authority": "none", "witness": "missing"}
