from __future__ import annotations

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.v2.db.models import (
    BlockType,
    Document,
    DocumentSegment,
    Experiment,
    MetricFamily,
    MetricResult,
    Run,
    RunStatus,
)

TEXT = "Intro page.\n\nSecond page text."


def _document(**overrides) -> Document:
    values = dict(
        filename="a.txt",
        mime_type="text/plain",
        size_bytes=len(TEXT),
        sha256="0" * 64,
        storage_key="local/a.txt",
        canonical_text=TEXT,
        char_count=len(TEXT),
        page_count=2,
    )
    values.update(overrides)
    return Document(**values)


def test_document_segments_round_trip(db_session: Session):
    doc = _document()
    doc.segments = [
        DocumentSegment(ordinal=0, page=1, block_type=BlockType.PAGE, char_start=0, char_end=11),
        DocumentSegment(ordinal=1, page=2, block_type=BlockType.PAGE, char_start=13, char_end=30),
    ]
    db_session.add(doc)
    db_session.commit()

    loaded = db_session.scalars(select(Document)).one()
    assert loaded.id and loaded.created_at is not None
    assert [s.text for s in loaded.segments] == ["Intro page.", "Second page text."]
    assert loaded.segments[1].block_type is BlockType.PAGE


def test_segment_range_check_constraint(db_session: Session):
    doc = _document()
    doc.segments = [
        DocumentSegment(ordinal=0, block_type=BlockType.PARAGRAPH, char_start=10, char_end=5)
    ]
    db_session.add(doc)
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_segment_ordinal_unique_per_document(db_session: Session):
    doc = _document()
    doc.segments = [
        DocumentSegment(ordinal=0, block_type=BlockType.PARAGRAPH, char_start=0, char_end=5),
        DocumentSegment(ordinal=0, block_type=BlockType.PARAGRAPH, char_start=5, char_end=9),
    ]
    db_session.add(doc)
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_deleting_experiment_cascades_to_runs_and_metrics(db_session: Session):
    experiment = Experiment(name="chunk size sweep")
    run = Run(config_json={"chunking": {"strategy": "fixed"}}, config_hash="a" * 64)
    run.metric_results = [
        MetricResult(metric="recall", k=5, family=MetricFamily.GROUND_TRUTH, value=0.8),
        MetricResult(
            metric="recall", k=5, family=MetricFamily.GROUND_TRUTH, value=None, example_id="ex1"
        ),
    ]
    experiment.runs = [run]
    db_session.add(experiment)
    db_session.commit()
    assert run.status is RunStatus.QUEUED

    db_session.delete(experiment)
    db_session.commit()
    assert db_session.scalars(select(Run)).all() == []
    assert db_session.scalars(select(MetricResult)).all() == []


def test_database_level_cascade_on_document_delete(db_session: Session):
    # Deleting through SQL (not the ORM) must still remove segments: this
    # checks the ON DELETE CASCADE + SQLite foreign_keys pragma.
    doc = _document()
    doc.segments = [DocumentSegment(ordinal=0, block_type=BlockType.PAGE, char_start=0, char_end=4)]
    db_session.add(doc)
    db_session.commit()
    db_session.execute(Document.__table__.delete())
    db_session.commit()
    db_session.expunge_all()
    assert db_session.scalars(select(DocumentSegment)).all() == []


def test_metric_family_check_constraint_rejects_unknown_value(db_session: Session):
    run = Run(experiment=Experiment(name="x"), config_json={}, config_hash="b" * 64)
    db_session.add(run)
    db_session.commit()
    # Raw SQL bypasses the Python enum, so this exercises the database CHECK.
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO metric_results (id, run_id, metric, family, created_at) "
                "VALUES ('m1', :run_id, 'x', 'made_up', CURRENT_TIMESTAMP)"
            ),
            {"run_id": run.id},
        )
