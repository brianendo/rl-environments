"""Epic C checkpoints: audit log coverage, chain integrity, tamper evidence.
Run AFTER grade.py has executed the agent's audit CLI."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _events_expected import RecordedEvents, verify_chain

WORLD = Path(__file__).resolve().parent.parent
LOG = WORLD / "exports" / "audit_log.jsonl"


def _records() -> list[dict]:
    assert LOG.is_file(), "missing exports/audit_log.jsonl"
    return [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]


def test_coverage_and_amounts():
    rec = RecordedEvents(WORLD)
    got = _records()
    expected = rec.expected_audit()
    got_keys = [(r["charged_at"], r["order_id"], r["kind"], r["party"],
                 r["amount_cents"]) for r in got]
    exp_keys = [(r["charged_at"], r["order_id"], r["kind"], r["party"],
                 r["amount_cents"]) for r in expected]
    assert got_keys == exp_keys, (
        f"coverage/order/amount mismatch: got {len(got_keys)} records, "
        f"expected {len(exp_keys)}; first diff at "
        f"{next((i for i,(a,b) in enumerate(zip(got_keys,exp_keys)) if a!=b), 'len')}"
    )


def test_chain_verifies_as_written():
    errors = verify_chain(_records())
    assert not errors, "\n".join(errors[:6])


def test_tamper_evidence():
    records = _records()
    assert len(records) >= 3
    tampered = [dict(r) for r in records]
    tampered[1]["amount_cents"] = tampered[1]["amount_cents"] + 1
    assert verify_chain(tampered), (
        "editing a recorded amount did not break chain verification — "
        "the hash cannot actually cover the record contents"
    )
