import pytest
from pathlib import Path
from scripts.check_normal_forms import generate_normalization_report, get_ev_relations


def test_schema_normalization_3nf_and_bcnf():
    relations = get_ev_relations()
    assert len(relations) >= 15

    for rel in relations:
        ok_1, m1 = rel.check_1nf()
        assert ok_1 is True, f"Relation {rel.name} failed 1NF: {m1}"

        ok_2, m2 = rel.check_2nf()
        assert ok_2 is True, f"Relation {rel.name} failed 2NF: {m2}"

        ok_3, m3 = rel.check_3nf()
        assert ok_3 is True, f"Relation {rel.name} failed 3NF: {m3}"

        ok_b, mb = rel.check_bcnf()
        assert ok_b is True, f"Relation {rel.name} failed BCNF: {mb}"


def test_normalization_report_file_generation():
    doc_path = Path("docs/NORMALIZATION.md")
    assert doc_path.exists()
    content = doc_path.read_text(encoding="utf-8")
    assert "Akasic-Hybrid: Relational Normalization Audit Report" in content
    assert "PASSED (BCNF)" in content

