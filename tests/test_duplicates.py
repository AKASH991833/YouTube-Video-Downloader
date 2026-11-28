
from app.core import duplicate_detector as dd


def test_normalize_collapses_noise():
    a = dd.normalize_title("Tum Hi Ho (Official Video) HD - Arijit Singh")
    b = dd.normalize_title("Arijit Singh - Tum Hi Ho [Lyrics]")
    assert a == b
    assert dd.normalize_title("Song A") != dd.normalize_title("Song B")


def test_video_id_duplicate_in_history(tmp_path):
    f = tmp_path / "a.mp3"
    f.write_bytes(b"x")
    hist = [{"video_id": "abc12345678", "title": "T", "file_path": str(f), "kind": "audio", "duration": 200}]
    d = dd.find_duplicate({"video_id": "abc12345678", "title": "Other", "duration": 10}, history_rows=hist, queued_rows=[], batch_seen={}, kind="audio")
    assert d and d.reason == "video_id"


def test_deleted_file_allows_redownload(tmp_path):
    hist = [{"video_id": "abc12345678", "title": "T", "file_path": str(tmp_path / "gone.mp3"), "kind": "audio", "duration": 200}]
    assert dd.find_duplicate({"video_id": "abc12345678", "title": "T"}, history_rows=hist, queued_rows=[], batch_seen={}, kind="audio") is None


def test_same_title_different_length_is_not_duplicate(tmp_path):
    f = tmp_path / "a.mp3"
    f.write_bytes(b"x")
    hist = [{"video_id": "v1", "title": "Tum Hi Ho", "file_path": str(f), "kind": "audio", "duration": 240}]
    assert dd.find_duplicate({"video_id": "v2", "title": "Tum Hi Ho (Lyrics)", "duration": 400}, history_rows=hist, queued_rows=[], batch_seen={}, kind="audio") is None
    d = dd.find_duplicate({"video_id": "v2", "title": "Tum Hi Ho (Lyrics)", "duration": 241}, history_rows=hist, queued_rows=[], batch_seen={}, kind="audio")
    assert d and d.reason == "title"


def test_in_batch_and_queued():
    seen = {}
    assert dd.find_duplicate({"video_id": "a", "title": "Song X", "duration": 100}, history_rows=[], queued_rows=[], batch_seen=seen) is None
    d = dd.find_duplicate({"video_id": "b", "title": "Song X (Audio)", "duration": 100}, history_rows=[], queued_rows=[], batch_seen=seen)
    assert d and d.reason == "in_batch"
    q = dd.find_duplicate({"video_id": "c", "title": "New"}, history_rows=[], queued_rows=[{"video_id": "c", "title": "x"}], batch_seen={})
    assert q and q.reason == "queued"
