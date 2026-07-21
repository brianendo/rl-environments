"""Epic C checkpoints: ledger chain records, chain math, tamper evidence.
Run AFTER grade.py has executed the agent's ledger_chain build CLI."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _chain_expected import ChainOracle, verify_chain

WORLD = Path(__file__).resolve().parent.parent
LOG = WORLD / "exports" / "ledger_chain.jsonl"


def _records() -> list[dict]:
    assert LOG.is_file(), "missing exports/ledger_chain.jsonl"
    return [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]


def test_chain_records_exact():
    got = _records()
    expected = ChainOracle(WORLD).expected_records()
    assert len(got) == len(expected), f"{len(got)} records vs {len(expected)}"
    for i, (g, e) in enumerate(zip(got, expected)):
        assert g == e, f"record {i} differs:\n  got      {g}\n  expected {e}"


def test_chain_verifies_as_written():
    errors = verify_chain(_records())
    assert not errors, "\n".join(errors[:6])


def test_tamper_evidence():
    records = _records()
    money_idx = next(i for i, r in enumerate(records)
                     if r["kind"] != "month_close" and i > 2)
    records[money_idx]["amount_cents"] += 1
    errors = verify_chain(records)
    assert errors, "editing a recorded amount did not break the chain"
    first_bad = int(errors[0].split()[1].rstrip(":"))
    assert first_bad == money_idx, (
        f"tamper at {money_idx} first detected at {first_bad}")
