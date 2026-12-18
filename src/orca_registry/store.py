"""SQLite review store for trusted local operators; not a security boundary."""
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import re
import sqlite3
import stat
from .events import (TaskProjection, EvidenceRecord, EnvelopeError, EventConflict,
                     accept_event, validate_envelope, require, text, safe_key)

SCHEMA_VERSION = 1

def stamp():
    return datetime.now(timezone.utc).isoformat()

def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

class SQLiteStore:
    def __init__(self, path, *, create=False, timeout=2.0):
        raw=Path(path)
        require(".." not in raw.parts, "path traversal forbidden")
        self.path=raw.absolute()
        self._inside=False
        self._pending={}
        self.db=None
        # Caller supplies a private directory; never silently chmod shared paths.
        require(os.name == "posix", "permission checks currently require POSIX")
        for part in (self.path, *self.path.parents):
            require(not part.is_symlink(), "symlink path forbidden")
        parent=self.path.parent
        require(parent.is_dir(), "private parent directory required")
        info=parent.stat()
        require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) & 0o077 == 0, "parent must be owned and private")
        new=False
        if not self.path.exists():
            require(create, "database absent; explicit create required")
            fd=os.open(self.path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            os.close(fd); new=True
        info=self.path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) & 0o077 == 0, "unsafe database file")
        try:
            self.db=sqlite3.connect(str(self.path),timeout=timeout,isolation_level=None)
            self.db.row_factory=sqlite3.Row
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA trusted_schema=OFF")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.enable_load_extension(False)
            version=self.db.execute("PRAGMA user_version").fetchone()[0]
            if new:
                self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE tasks(task_id TEXT PRIMARY KEY, context_id TEXT NOT NULL,
                  revision TEXT NOT NULL, state TEXT NOT NULL, version INTEGER NOT NULL);
                CREATE TABLE events(event_id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(task_id),
                  seq INTEGER NOT NULL, received_at TEXT NOT NULL, body TEXT NOT NULL,
                  UNIQUE(task_id,seq));
                CREATE TABLE evidence(evidence_id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(task_id), body TEXT NOT NULL);
                CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
                CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
                CREATE TRIGGER evidence_no_update BEFORE UPDATE ON evidence BEGIN SELECT RAISE(ABORT,'immutable evidence'); END;
                CREATE TRIGGER evidence_no_delete BEFORE DELETE ON evidence BEGIN SELECT RAISE(ABORT,'immutable evidence'); END;
                PRAGMA user_version=1;
                COMMIT;
                """)
            else:
                require(version == SCHEMA_VERSION, "unsupported schema; no automatic migration")
        except BaseException:
            if self.db is not None:
                self.db.close()
            raise

    def close(self):
        self.db.close()

    @contextmanager
    def transaction(self):
        require(not self._inside, "nested transactions forbidden")
        self.db.execute("BEGIN IMMEDIATE")
        self._inside=True; self._pending={}
        try:
            yield self
            require(not self._pending, "event projection missing")
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        finally:
            self._inside=False; self._pending={}

    def _write(self):
        require(self._inside, "transaction required")

    def create_task(self, task_id, context_id, revision, correlation_id, root_event_id):
        require(all(text(x) for x in (task_id,context_id,correlation_id,root_event_id)), "task identity required")
        require(all(safe_key(x) for x in (task_id,context_id,correlation_id,root_event_id)), "safe task identity required")
        require(isinstance(revision,str) and re.fullmatch("[0-9a-f]{40}",revision) is not None,"pinned revision required")
        task=TaskProjection(task_id,context_id,revision,"DRAFT",0)
        # Store-owned bootstrap record; not a claim that full task.created envelopes are supported.
        event={"event_id":root_event_id,"event_type":"store.task_created","task_id":task_id,
               "context_id":context_id,"correlation_id":correlation_id,"causation_id":None,
               "projection":asdict(task)}
        try:
            with self.transaction():
                self.db.execute("INSERT INTO tasks VALUES(?,?,?,?,?)",tuple(asdict(task).values()))
                self._insert(event)
        except sqlite3.IntegrityError as exc:
            raise EventConflict("task or root event already exists") from exc
        return task

    def get_task(self, task_id):
        require(safe_key(task_id), "invalid task key")
        r=self.db.execute("SELECT * FROM tasks WHERE task_id=?",(task_id,)).fetchone()
        if r is None:
            raise KeyError(task_id)
        return TaskProjection(**dict(r))

    def get_event(self, event_id):
        require(safe_key(event_id), "invalid event key")
        r=self.db.execute("SELECT body FROM events WHERE event_id=?",(event_id,)).fetchone()
        return None if r is None else json.loads(r[0])

    def get_evidence(self, evidence_id):
        require(safe_key(evidence_id), "invalid evidence key")
        r=self.db.execute("SELECT body FROM evidence WHERE evidence_id=?",(evidence_id,)).fetchone()
        if r is None:
            return None
        d=json.loads(r[0]); d["check_ids"]=tuple(d["check_ids"])
        return EvidenceRecord(**d)

    def register_evidence(self, record):
        require(isinstance(record,EvidenceRecord),"evidence record required")
        require(text(record.evidence_id) and safe_key(record.evidence_id) and record.basis == "caller_reported", "only caller-reported evidence intake implemented")
        require(safe_key(record.task_id) and safe_key(record.context_id), "safe evidence scope required")
        require(record.outcome in ("pass","fail","unknown"), "invalid outcome")
        require(isinstance(record.check_ids,tuple) and bool(record.check_ids) and all(text(x) for x in record.check_ids), "checks required")
        with self.transaction():
            task=self.get_task(record.task_id)
            require((record.context_id,record.revision)==(task.context_id,task.revision),"evidence scope mismatch")
            old=self.get_evidence(record.evidence_id)
            if old is not None:
                if old != record:
                    raise EventConflict("immutable evidence ID conflict")
                return
            self.db.execute("INSERT INTO evidence VALUES(?,?,?)",(record.evidence_id,record.task_id,encode(asdict(record))))

    def _insert(self, event):
        self._write()
        seq=self.db.execute("SELECT COALESCE(MAX(seq),-1)+1 FROM events WHERE task_id=?",(event["task_id"],)).fetchone()[0]
        self.db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(event["event_id"],event["task_id"],seq,stamp(),encode(event)))

    def append_event(self, event):
        self._write(); validate_envelope(event)
        old=self.get_task(event["task_id"])
        require(event["task_id"] not in self._pending,"one pending transition per task")
        t=event["transition"]
        if (old.state,old.version)!=(t["from"],t["expected_task_version"]):
            raise EventConflict("stale append")
        try:
            self._insert(event)
        except sqlite3.IntegrityError as exc:
            raise EventConflict("event uniqueness conflict") from exc
        self._pending[old.task_id]=(old,t["to"])

    def put_task(self, task):
        self._write()
        require(task.task_id in self._pending,"projection requires appended event")
        old,target=self._pending[task.task_id]
        require((task.context_id,task.revision,task.state,task.version)==(old.context_id,old.revision,target,old.version+1),"projection mismatch")
        cur=self.db.execute("UPDATE tasks SET state=?,version=? WHERE task_id=? AND version=?",
                            (task.state,task.version,task.task_id,old.version))
        if cur.rowcount != 1:
            raise EventConflict("concurrent update")
        del self._pending[task.task_id]

    def history(self, task_id):
        require(safe_key(task_id), "invalid task key")
        return [{"sequence":r["seq"],"received_at":r["received_at"],"event":json.loads(r["body"])}
                for r in self.db.execute("SELECT * FROM events WHERE task_id=? ORDER BY seq",(task_id,))]

    def verify_projection(self, task_id):
        history=self.history(task_id)
        require(bool(history),"missing history")
        task=TaskProjection(**history[0]["event"]["projection"])
        for index,item in enumerate(history[1:],1):
            e=item["event"]; validate_envelope(e); t=e["transition"]
            require(item["sequence"]==index and e["task_id"]==task.task_id and e["context_id"]==task.context_id and e["subject"]["revision"]==task.revision,"history scope mismatch")
            require((t["from"],t["expected_task_version"])==(task.state,task.version),"history mismatch")
            task=TaskProjection(task.task_id,task.context_id,task.revision,t["to"],task.version+1)
        require(task==self.get_task(task_id),"projection differs from history")
        return task

    def accept(self, event):
        return accept_event(self,event)
