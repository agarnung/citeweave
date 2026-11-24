from __future__ import annotations

from citeweave.graph import GraphStore


def test_ingest_counts(ingested):
    counts = ingested.counts()
    assert counts["papers"] == 5
    assert counts["authors"] == 4
    assert counts["topics"] == 2
    assert counts["fields"] == 1
    assert counts["venues"] == 2
    assert counts["citations"] == 8
    assert counts["authorships"] == 9
    assert counts["about"] == 5
    assert counts["in_field"] == 2
    assert counts["published_in"] == 5


def test_ingest_is_idempotent(ingested, tiny_dataset):
    before = ingested.counts()
    ingested.ingest(tiny_dataset)
    assert ingested.counts() == before


def test_has_data(store):
    assert not store.has_data()


def test_persistence_survives_reopen(store_path, tiny_dataset):
    with GraphStore(store_path) as graph:
        graph.ingest(tiny_dataset)
        assert graph.counts()["papers"] == 5
    with GraphStore(store_path) as graph:
        assert graph.has_data()
        assert graph.counts()["citations"] == 8


def test_reset_removes_existing_store(store_path, tiny_dataset):
    with GraphStore(store_path) as graph:
        graph.ingest(tiny_dataset)
        assert graph.has_data()
    with GraphStore(store_path, reset=True) as graph:
        assert not graph.has_data()


def test_clear_removes_data(ingested):
    ingested.clear()
    assert not ingested.has_data()


def test_schema_indexes_exist(ingested):
    names = {row["name"] for row in ingested.conn.execute("SHOW INDEXES").fetchall()}
    assert {"paper_key", "paper_embed", "paper_text"} <= names


def test_empty_dataset_raises(store):
    from citeweave.data import Dataset

    try:
        store.ingest(Dataset())
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
