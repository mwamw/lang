from offergraph.repositories.run_store import SqliteRunStore


def test_sqlite_run_store_round_trip(tmp_path):
    store = SqliteRunStore(f"sqlite:///{tmp_path / 'runs.sqlite3'}")
    record = store.save({"raw_jobs": [], "application_packets": [], "match_scores": []})

    assert store.get(record.id) is not None
    assert store.list(limit=1)[0].id == record.id

