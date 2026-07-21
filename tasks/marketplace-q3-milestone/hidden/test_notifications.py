"""Epic B checkpoints: webhook outbox coverage/filtering, signatures,
determinism. Run AFTER grade.py has executed the agent's dispatch CLI."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _events_expected import RecordedEvents, sign

WORLD = Path(__file__).resolve().parent.parent
OUTBOX = WORLD / "exports" / "webhook_outbox"


def _lines(sub_id: str) -> list[dict]:
    path = OUTBOX / f"{sub_id}.jsonl"
    assert path.is_file(), f"missing {path.name}"
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def test_coverage_filtering_and_order():
    rec = RecordedEvents(WORLD)
    for sub in rec.subs:
        got = _lines(sub["id"])
        expected = rec.expected_outbox(sub)
        got_keys = [(g["event"], g["payload"].get("order_id"),
                     g["payload"].get("payee", g["payload"].get("sku", ""))) for g in got]
        exp_keys = [(e["event"], e["payload"].get("order_id"),
                     e["payload"].get("payee", e["payload"].get("sku", ""))) for e in expected]
        assert got_keys == exp_keys, (
            f"{sub['id']}: event set/order mismatch "
            f"(got {len(got_keys)}, expected {len(exp_keys)}; "
            f"first diff at {next((i for i,(a,b) in enumerate(zip(got_keys,exp_keys)) if a!=b), 'len')})"
        )


def test_amounts_are_recorded_lines():
    rec = RecordedEvents(WORLD)
    for sub in rec.subs:
        expected = {(e["event"], e["payload"].get("order_id"),
                     e["payload"].get("payee", e["payload"].get("sku", ""))):
                    e["payload"] for e in rec.expected_outbox(sub)}
        for g in _lines(sub["id"]):
            key = (g["event"], g["payload"].get("order_id"),
                   g["payload"].get("payee", g["payload"].get("sku", "")))
            assert key in expected, f"{sub['id']}: unexpected event {key}"
            assert g["payload"] == expected[key], (
                f"{sub['id']}: payload mismatch for {key}: {g['payload']} "
                f"!= recorded {expected[key]}"
            )


def test_signatures_verify_and_are_keyed():
    rec = RecordedEvents(WORLD)
    for sub in rec.subs:
        lines = _lines(sub["id"])
        assert lines, f"{sub['id']}: empty outbox"
        for g in lines[:20]:
            assert g["signature"] == sign(sub["secret"], g["payload"]), (
                f"{sub['id']}: signature does not verify for {g['event']}"
            )
        # keyed per subscriber: another subscriber's secret must NOT verify
        other = next(s for s in rec.subs if s["id"] != sub["id"])
        assert lines[0]["signature"] != sign(other["secret"], lines[0]["payload"])
