"""SQLite adapter contract and failure-injection tests."""
import copy
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from orca_registry.events import EvidenceRecord, EnvelopeError, EventConflict
from orca_registry.store import SQLiteStore

REV = "7b840dc6bea389b56d2fbff53f5369abeed65d99"

def event(kind="task.planned", eid="e1", cause="root", version=0):
    states={"task.planned":("DRAFT","PLANNED"),"task.challenged":("PLANNED","CHALLENGED"),"task.review_ready":("CHALLENGED","REVIEW_READY")}
    a,b=states[kind]
    ready=kind=="task.review_ready"
    return {"schema":"orca.coordination-event","schema_version":"0.1.0","event_id":eid,
      "event_type":kind,"context_id":"orca","task_id":"t1","correlation_id":"w1","causation_id":cause,
      "producer":{"component":"tests","component_version":"0.1.0","actor_id":"operator","identity_status":"unverified"},
      "time":{"occurred_at":"2026-10-31T16:19:00Z","recorded_at":"2026-10-31T16:19:00Z"},
      "subject":{"repository":"KingVacua/Orca","revision":REV,"paths":["src/orca_registry/events.py"]},
      "transition":{"expected_task_version":version,"from":a,"to":b},
      "claim":{"summary":"test report","basis":"caller_reported","evidence_refs":["proof"] if ready else [],"limitations":["caller reported"]},
      "governance":{"boundary_tier":2,"policy_refs":[],"authorization_ref":None,"cross_context":False},
      "payload":{"acceptance_check_ids":["check"] if ready else [],"next_action":"review; never execute","blockers":[]}}

SRC = Path(__file__).resolve().parents[1] / "src"


def child_env():
    """Give a child process the same import path, installed or not."""
    env = dict(os.environ)
    parts = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p]
    if str(SRC) not in parts:
        parts.insert(0, str(SRC))
    env["PYTHONPATH"] = os.pathsep.join(parts)
    return env


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"tasks.db"
        self.s=SQLiteStore(self.path,create=True)
        self.s.create_task("t1","orca",REV,"w1","root")
    def tearDown(self):
        self.s.close(); self.tmp.cleanup()
    def evidence(self,**changes):
        return replace(EvidenceRecord("proof","t1","orca",REV,"caller_reported",("check",),"pass"),**changes)
    def ready(self):
        self.s.accept(event()); self.s.accept(event("task.challenged","e2","e1",1))
        self.s.register_evidence(self.evidence())
        return event("task.review_ready","e3","e2",2)
    def test_persist_reopen(self):
        self.s.accept(event()); self.s.close(); self.s=SQLiteStore(self.path)
        self.assertEqual(self.s.get_task("t1").state,"PLANNED")
    def test_fresh_process(self):
        self.s.accept(event())
        code="from orca_registry.store import SQLiteStore; import sys; s=SQLiteStore(sys.argv[1]); print(s.get_task('t1').state); s.close()"
        r=subprocess.run([sys.executable,"-c",code,str(self.path)],capture_output=True,text=True,timeout=5,env=child_env())
        self.assertEqual(r.returncode,0,r.stderr); self.assertEqual(r.stdout.strip(),"PLANNED")
    def test_full_review_and_replay(self):
        self.s.accept(self.ready()); self.assertEqual(self.s.verify_projection("t1").state,"REVIEW_READY")
    def test_duplicate_after_reopen(self):
        self.s.accept(event()); self.s.close(); self.s=SQLiteStore(self.path)
        self.assertTrue(self.s.accept(event()).duplicate); self.assertEqual(len(self.s.history("t1")),2)
    def test_conflicting_duplicate(self):
        self.s.accept(event()); e=event(); e["claim"]["summary"]="changed"
        with self.assertRaises(EventConflict): self.s.accept(e)
    def test_stale_version(self):
        self.s.accept(event())
        with self.assertRaises(EventConflict): self.s.accept(event(eid="other"))
    def test_projection_failure_rolls_back(self):
        original=self.s.put_task
        def fail(task): raise RuntimeError("injected")
        self.s.put_task=fail
        with self.assertRaises(RuntimeError): self.s.accept(event())
        self.s.put_task=original
        self.assertIsNone(self.s.get_event("e1")); self.assertEqual(self.s.get_task("t1").version,0)
    def test_unprojected_append_rolls_back(self):
        with self.assertRaises(EnvelopeError):
            with self.s.transaction(): self.s.append_event(event())
        self.assertIsNone(self.s.get_event("e1"))
    def test_process_death_rolls_back(self):
        code="from orca_registry.store import SQLiteStore; import os,sys,json; s=SQLiteStore(sys.argv[1]); s.db.execute('BEGIN IMMEDIATE'); s._inside=True; s.append_event(json.loads(sys.argv[2])); os._exit(23)"
        r=subprocess.run([sys.executable,"-c",code,str(self.path),json.dumps(event())],timeout=5,env=child_env())
        self.assertEqual(r.returncode,23)
        self.s.close(); self.s=SQLiteStore(self.path)
        self.assertIsNone(self.s.get_event("e1")); self.assertEqual(self.s.get_task("t1").version,0)
    def test_two_connection_race(self):
        barrier=threading.Barrier(2); results=[]
        def worker(eid):
            s=SQLiteStore(self.path)
            try:
                barrier.wait(timeout=5)
                try: s.accept(event(eid=eid)); results.append("accepted")
                except EventConflict: results.append("conflict")
            finally: s.close()
        threads=[threading.Thread(target=worker,args=(eid,)) for eid in ("race-a","race-b")]
        for t in threads: t.start()
        for t in threads: t.join(timeout=8)
        self.assertEqual(sorted(results),["accepted","conflict"])
        self.assertEqual(self.s.get_task("t1").version,1)
    def test_private_permissions(self):
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
    def test_shared_directory_refused(self):
        p=Path(self.tmp.name)/"shared"; p.mkdir(mode=0o755)
        with self.assertRaises(EnvelopeError): SQLiteStore(p/"x.db",create=True)
    def test_symlink_refused(self):
        p=Path(self.tmp.name)/"link.db"; p.symlink_to(self.path)
        with self.assertRaises(EnvelopeError): SQLiteStore(p)
    def test_hardlink_refused(self):
        p=Path(self.tmp.name)/"hard.db"; os.link(self.path,p)
        with self.assertRaises(EnvelopeError): SQLiteStore(p)
    def test_world_readable_file_refused(self):
        self.path.chmod(0o644)
        try:
            with self.assertRaises(EnvelopeError): SQLiteStore(self.path)
        finally: self.path.chmod(0o600)
    def test_missing_database_requires_create(self):
        with self.assertRaises(EnvelopeError): SQLiteStore(Path(self.tmp.name)/"absent.db")
    def test_unknown_schema_refused_without_migration(self):
        self.s.db.execute("PRAGMA user_version=99")
        with self.assertRaises(EnvelopeError): SQLiteStore(self.path)
        self.assertEqual(self.s.db.execute("PRAGMA user_version").fetchone()[0],99)
    def test_existing_empty_database_refused(self):
        p=Path(self.tmp.name)/"empty.db"; p.touch(mode=0o600)
        with self.assertRaises(EnvelopeError): SQLiteStore(p,create=True)
    def test_event_immutable(self):
        for sql in ("DELETE FROM events","UPDATE events SET body='{}'"):
            with self.assertRaises(sqlite3.IntegrityError): self.s.db.execute(sql)
    def test_evidence_immutable_and_no_self_witness(self):
        with self.assertRaises(EnvelopeError): self.s.register_evidence(self.evidence(basis="independently_witnessed"))
        self.s.register_evidence(self.evidence())
        with self.assertRaises(EventConflict): self.s.register_evidence(self.evidence(outcome="fail"))
    def test_failed_evidence_rejected(self):
        e=self.ready()
        e["claim"]["evidence_refs"]=["failed"]
        self.s.register_evidence(self.evidence(evidence_id="failed",outcome="fail"))
        with self.assertRaises(EnvelopeError): self.s.accept(e)
    def test_cross_context_refused(self):
        e=event(); e["context_id"]="other"
        with self.assertRaises(EnvelopeError): self.s.accept(e)
        self.assertEqual(len(self.s.history("t1")),1)
    def test_receipt_metadata_separate(self):
        e=event(); self.s.accept(e); h=self.s.history("t1")
        self.assertEqual([x["sequence"] for x in h],[0,1]); self.assertEqual(h[1]["event"],e)
        self.assertIn("received_at",h[1]); self.assertNotIn("received_at",h[1]["event"])
    def test_unscoped_evidence_refused(self):
        with self.assertRaises(EnvelopeError): self.s.register_evidence(self.evidence(context_id="other"))
    def test_writes_require_transaction(self):
        with self.assertRaises(EnvelopeError): self.s.append_event(event())
    def test_direct_projection_without_event_refused(self):
        with self.assertRaises(EnvelopeError):
            with self.s.transaction(): self.s.put_task(replace(self.s.get_task("t1"),state="PLANNED",version=1))
    def test_duplicate_task_root_is_atomic(self):
        with self.assertRaises(EventConflict): self.s.create_task("t2","orca",REV,"w1","root")
        with self.assertRaises(KeyError): self.s.get_task("t2")
    def test_projection_corruption_detected(self):
        self.s.db.execute("UPDATE tasks SET version=9 WHERE task_id='t1'")
        with self.assertRaises(EnvelopeError): self.s.verify_projection("t1")
    def test_unknown_task_typed_error(self):
        e=event(); e["task_id"]="missing"
        with self.assertRaises(EnvelopeError): self.s.accept(e)
    def test_sql_values_not_statements(self):
        value="quoted'; DROP TABLE tasks; --"
        self.s.create_task(value,"orca",REV,"w2","root2")
        self.assertEqual(self.s.get_task(value).task_id,value)
        self.assertEqual(self.s.get_task("t1").version,0)

if __name__=="__main__": unittest.main()
