"""Envelope regressions alongside the SQLite integration tests."""
import copy
import unittest
from orca_registry.events import EnvelopeError, validate_envelope
from test_store import event

class EnvelopeTests(unittest.TestCase):
    def reject(self,e):
        with self.assertRaises(EnvelopeError): validate_envelope(e)
    def test_valid_without_mutation(self):
        e=event(); before=copy.deepcopy(e); validate_envelope(e); self.assertEqual(e,before)
    def test_required_fields(self):
        for key in event():
            with self.subTest(key=key):
                e=event(); del e[key]; self.reject(e)
    def test_unknown_fields(self):
        for key in (None,"producer","time","subject","transition","claim","governance","payload"):
            with self.subTest(key=key):
                e=event(); target=e if key is None else e[key]; target["unexpected"]=True; self.reject(e)
    def test_unsupported_version_and_type(self):
        for key,value in (("schema_version","99"),("event_type","task.execute_shell"),("schema","other")):
            e=event(); e[key]=value; self.reject(e)
    def test_pinned_revision(self):
        for value in ("main","",None,[],True):
            e=event(); e["subject"]["revision"]=value; self.reject(e)
    def test_utc_required(self):
        for value in ("2026-10-31T03:00:00","invalid",None):
            e=event(); e["time"]["occurred_at"]=value; self.reject(e)
    def test_integer_version(self):
        for value in (True,-1,"1"):
            e=event(); e["transition"]["expected_task_version"]=value; self.reject(e)
    def test_causal_reference(self):
        for value in (None,"", "e1"):
            e=event(); e["causation_id"]=value; self.reject(e)
    def test_authority_and_identity_fail_closed(self):
        e=event(); e["producer"]["identity_status"]="verified"; self.reject(e)
        e=event(); e["governance"]["authorization_ref"]="grant"; self.reject(e)
    def test_review_evidence_required(self):
        e=event("task.review_ready","e3","e2",2); e["claim"]["evidence_refs"]=[]; self.reject(e)
    def test_review_blockers(self):
        e=event("task.review_ready","e3","e2",2); e["payload"]["blockers"]=["unresolved"]; self.reject(e)
    def test_no_execution_transition(self):
        e=event(); e["transition"]["to"]="RUNNING"; self.reject(e)

if __name__=="__main__": unittest.main()
