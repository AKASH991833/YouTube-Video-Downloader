import pytest

from app.core.playlist_manager import PlaylistEntry, Selection, entries_from_info, parse_range_spec


def make(n=500):
    return Selection([PlaylistEntry(i, f"id{i}", f"Video {i}", duration=i * 10) for i in range(1, n + 1)])


def test_select_all_500():
    s = make()
    s.select_all()
    assert len(s.selected()) == 500


def test_range_50_100():
    s = make()
    s.select_range(50, 100)
    assert [e.index for e in s.selected()] == list(range(50, 101))


def test_reversed_range():
    s = make(10)
    s.select_range(8, 3)
    assert [e.index for e in s.selected()] == [3, 4, 5, 6, 7, 8]


def test_twenty_specific():
    s = make()
    s.select_indexes(set(range(1, 500, 25)))
    assert len(s.selected()) == 20


def test_first_last_odd_even_invert():
    s = make(10)
    s.select_first(3)
    assert [e.index for e in s.selected()] == [1, 2, 3]
    s.select_last(2)
    assert [e.index for e in s.selected()] == [9, 10]
    s.select_odd()
    assert [e.index for e in s.selected()] == [1, 3, 5, 7, 9]
    s.select_even()
    assert [e.index for e in s.selected()] == [2, 4, 6, 8, 10]
    s.invert()
    assert [e.index for e in s.selected()] == [1, 3, 5, 7, 9]


def test_first_n_larger_than_playlist_and_zero():
    s = make(5)
    s.select_first(99)
    assert len(s.selected()) == 5
    s.select_first(0)
    assert s.selected() == []
    s.select_last(0)
    assert s.selected() == []


def test_available_and_not_downloaded():
    s = make(6)
    s.entries[1].available = False
    s.entries[2].downloaded = True
    s.select_available()
    assert 2 not in [e.index for e in s.selected()]
    s.select_not_downloaded()
    assert [e.index for e in s.selected()] == [1, 4, 5, 6]


def test_filters_and_sort():
    s = make(20)
    assert [e.index for e in s.filtered(search="video 1")] == [1, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19]
    assert all(50 <= e.duration <= 80 for e in s.filtered(min_dur=50, max_dur=80))
    assert s.filtered(sort="duration", reverse=True)[0].index == 20
    assert s.filtered(sort="title")[0].title == "Video 1"
    s.entries[0].available = False
    assert len(s.filtered(availability="unavailable")) == 1


def test_summary():
    s = make(10)
    s.entries[0].available = False
    s.select_range(1, 4)
    sm = s.summary(free_bytes=123)
    assert sm["selected"] == 4 and sm["selected_duration"] == 100 and sm["unavailable"] == 1 and sm["free_bytes"] == 123


def test_parse_range_spec():
    assert parse_range_spec("1-3, 7, 10-12", 11) == {1, 2, 3, 7, 10, 11}
    assert parse_range_spec("5-2", 10) == {2, 3, 4, 5}
    assert parse_range_spec("0, 99", 10) == set()
    with pytest.raises(ValueError):
        parse_range_spec("abc", 10)


def test_entries_from_info_flags_private_and_deleted():
    info = {"entries": [
        {"id": "a1", "title": "Good", "duration": 60, "channel": "C"},
        {"id": "b2", "title": "[Private video]"},
        {"id": "c3", "title": "[Deleted video]"},
        None,
        {"id": "d4", "title": "Seen"},
    ]}
    es = entries_from_info(info, downloaded_ids={"d4"})
    assert [e.available for e in es] == [True, False, False, False, True]
    assert es[1].status_note == "private"
    assert es[4].downloaded and es[3].title == "[unavailable]"
    assert [e.index for e in es] == [1, 2, 3, 4, 5]


def test_large_playlist_is_fast():
    import time
    s = make(20000)
    t = time.time()
    s.select_all()
    s.filtered(search="9999")
    s.summary()
    assert time.time() - t < 1.5
