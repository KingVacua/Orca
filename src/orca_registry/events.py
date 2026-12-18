"""Review-only event receiver. No execution or authorization adapter."""
from dataclasses import dataclass, replace
from datetime import datetime
from copy import deepcopy
import re

class EnvelopeError(ValueError):
    pass

class EventConflict(EnvelopeError):
    pass

@dataclass(frozen=True)
class TaskProjection:
    task_id: str
    context_id: str
    revision: str
    state: str
    version: int

@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    task_id: str
    context_id: str
    revision: str
    basis: str
    check_ids: tuple[str, ...]
    outcome: str

@dataclass(frozen=True)
class AcceptanceResult:
    event_id: str
    duplicate: bool
    evidence_basis: str

TRANSITIONS = {"task.planned": ("DRAFT", "PLANNED"),
               "task.challenged": ("PLANNED", "CHALLENGED"),
               "task.review_ready": ("CHALLENGED", "REVIEW_READY")}
BASES = {"caller_reported", "runner_captured", "independently_witnessed", "unavailable"}

def require(ok, message):
    if not ok:
        raise EnvelopeError(message)

def text(value):
    return isinstance(value, str) and bool(value.strip())

def safe_key(value):
    if not text(value) or value in (".", ".."):
        return False
    if value.startswith(("/", "\\")):
        return False
    if len(value) >= 3 and value[1] == ":" and value[2] in ("/", "\\"):
        return False
    return ".." not in re.split(r"[\\/]", value)

def fields(value, names):
    require(isinstance(value, dict) and set(value) == set(names.split()), "missing/unknown fields")

def strings(value, nonempty=False):
    return isinstance(value, list) and (bool(value) or not nonempty) and all(text(x) for x in value)

def utc(value):
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return "T" in value and d.utcoffset() is not None and d.utcoffset().total_seconds() == 0
    except (ValueError, TypeError, AttributeError):
        return False

def validate_envelope(e):
    fields(e, "schema schema_version event_id event_type context_id task_id correlation_id causation_id producer time subject transition claim governance payload")
    require(e["schema"] == "orca.coordination-event" and e["schema_version"] == "0.1.0", "unsupported schema")
    for k in ("event_id", "event_type", "context_id", "task_id", "correlation_id", "causation_id"):
        require(text(e[k]), "missing " + k)
        require(safe_key(e[k]), "invalid " + k)
    require(e["event_type"] in TRANSITIONS, "unsupported event type")
    require(e["event_id"] != e["causation_id"], "self causation")
    p=e["producer"]; fields(p, "component component_version actor_id identity_status")
    require(all(text(x) for x in p.values()) and p["identity_status"] == "unverified", "identity verifier unavailable")
    t=e["time"]; fields(t, "occurred_at recorded_at")
    require(all(utc(x) for x in t.values()), "UTC required")
    s=e["subject"]; fields(s, "repository revision paths")
    require(text(s["repository"]) and isinstance(s["revision"], str) and re.fullmatch("[0-9a-f]{40}", s["revision"]) is not None, "pinned revision required")
    require(strings(s["paths"], True), "paths required")
    t=e["transition"]; fields(t, "expected_task_version from to")
    require(type(t["expected_task_version"]) is int and t["expected_task_version"] >= 0, "invalid version")
    require((t["from"],t["to"]) == TRANSITIONS[e["event_type"]], "illegal transition")
    c=e["claim"]; fields(c, "summary basis evidence_refs limitations")
    require(text(c["summary"]) and isinstance(c["basis"], str) and c["basis"] in BASES, "invalid claim")
    require(strings(c["evidence_refs"]) and strings(c["limitations"]), "invalid evidence refs")
    require(len(c["evidence_refs"]) == len(set(c["evidence_refs"])), "duplicate evidence")
    g=e["governance"]; fields(g, "boundary_tier policy_refs authorization_ref cross_context")
    require(type(g["boundary_tier"]) is int and g["boundary_tier"] == 2, "Tier 2 only")
    require(strings(g["policy_refs"]) and g["authorization_ref"] is None and g["cross_context"] is False, "authority/cross-context unavailable")
    p=e["payload"]; fields(p, "acceptance_check_ids next_action blockers")
    require(strings(p["acceptance_check_ids"]) and text(p["next_action"]) and strings(p["blockers"]), "invalid payload")
    if e["event_type"] == "task.review_ready":
        require(bool(c["evidence_refs"]) and bool(p["acceptance_check_ids"]) and not p["blockers"], "review prerequisites missing")

def accept_event(store, event):
    e=deepcopy(event); validate_envelope(e)
    with store.transaction():
        prior=store.get_event(e["event_id"])
        if prior is not None:
            if prior != e:
                raise EventConflict("conflicting event ID")
            return AcceptanceResult(e["event_id"], True, e["claim"]["basis"])
        try:
            task=store.get_task(e["task_id"])
        except KeyError as exc:
            raise EnvelopeError("unknown task") from exc
        require(task.task_id == e["task_id"] and task.context_id == e["context_id"], "task/context mismatch")
        require(task.revision == e["subject"]["revision"], "revision mismatch")
        t=e["transition"]
        if task.version != t["expected_task_version"]:
            raise EventConflict("stale task version")
        require(task.state == t["from"], "state mismatch")
        parent=store.get_event(e["causation_id"])
        require(isinstance(parent, dict), "missing cause")
        for k in ("task_id", "context_id", "correlation_id"):
            require(parent.get(k) == e[k], "causal scope mismatch")
        covered=set()
        for ref in e["claim"]["evidence_refs"]:
            r=store.get_evidence(ref)
            require(isinstance(r,EvidenceRecord), "missing evidence")
            require((r.evidence_id,r.task_id,r.context_id,r.revision) == (ref,task.task_id,task.context_id,task.revision), "evidence scope mismatch")
            require(r.basis == e["claim"]["basis"], "provenance mismatch")
            require(isinstance(r.check_ids,tuple) and all(text(x) for x in r.check_ids), "invalid checks")
            if e["event_type"] == "task.review_ready":
                require(r.outcome == "pass", "failed evidence")
            covered.update(r.check_ids)
        if e["event_type"] == "task.review_ready":
            require(e["claim"]["basis"] != "unavailable" and set(e["payload"]["acceptance_check_ids"]) <= covered, "unsupported checks")
        store.append_event(e)
        store.put_task(replace(task,state=t["to"],version=task.version+1))
    return AcceptanceResult(e["event_id"], False, e["claim"]["basis"])
