
import pytest

from app.core import filename_manager as fm


def test_sanitize_windows_chars_and_reserved():
    assert fm.sanitize('a<b>c:d"e/f\\g|h?i*j') == "a_b_c_d_e_f_g_h_i_j"
    assert fm.sanitize("CON") == "_CON"
    assert fm.sanitize("nul.txt") == "_nul.txt"
    assert fm.sanitize("trailing dot. ") == "trailing dot"
    assert fm.sanitize("") == "untitled"
    assert fm.sanitize("..") == "untitled"


def test_sanitize_keeps_hindi_and_unicode():
    assert fm.sanitize("मेरा गाना - तुम हो") == "मेरा गाना - तुम हो"
    assert fm.sanitize("日本語 😀") == "日本語 😀"


def test_sanitize_long_name():
    assert len(fm.sanitize("x" * 500)) <= fm.MAX_COMPONENT


def test_path_separators_cannot_survive():
    n = fm.sanitize("../../etc/passwd")
    assert "/" not in n and "\\" not in n


def _items(*pos):
    return [fm.ItemInfo(title=f"Song {chr(65 + i)}", video_id=f"id{i}", playlist_index=p, channel="Ch") for i, p in enumerate(pos)]


def test_numbering_original_playlist(tmp_path):
    names = fm.plan_names(_items(5, 12, 27), "mp3", str(tmp_path), fm.NamingOptions(numbering=fm.NUM_PLAYLIST))
    assert names == ["005 - Song A.mp3", "012 - Song B.mp3", "027 - Song C.mp3"]


def test_numbering_continuous_selected(tmp_path):
    names = fm.plan_names(_items(5, 12, 27), "mp3", str(tmp_path), fm.NamingOptions(numbering=fm.NUM_CONTINUOUS))
    assert names == ["001 - Song A.mp3", "002 - Song B.mp3", "003 - Song C.mp3"]


@pytest.mark.parametrize("pad,expect", [(1, "1 - Song A.mp3"), (2, "01 - Song A.mp3"), (4, "0001 - Song A.mp3")])
def test_padding(tmp_path, pad, expect):
    n = fm.plan_names(_items(1), "mp3", str(tmp_path), fm.NamingOptions(numbering=fm.NUM_CONTINUOUS, padding=pad))
    assert n[0] == expect


def test_custom_start(tmp_path):
    n = fm.plan_names(_items(1, 2), "mp3", str(tmp_path), fm.NamingOptions(numbering=fm.NUM_CONTINUOUS, start=40))
    assert n == ["040 - Song A.mp3", "041 - Song B.mp3"]


def test_no_numbering(tmp_path):
    assert fm.plan_names(_items(1), "mp3", str(tmp_path), fm.NamingOptions()) == ["Song A.mp3"]


def test_continue_from_existing(tmp_path):
    (tmp_path / "007 - old.mp3").write_text("x")
    (tmp_path / "003 - older.mp3").write_text("x")
    n = fm.plan_names(_items(1, 2), "mp3", str(tmp_path), fm.NamingOptions(numbering=fm.NUM_CONTINUE_EXISTING))
    assert n == ["008 - Song A.mp3", "009 - Song B.mp3"]


def test_templates(tmp_path):
    it = [fm.ItemInfo(title="T", video_id="vid", channel="Chan", artist="Art", resolution="1080p", playlist_index=3)]
    o = lambda t, **k: fm.plan_names(it, "mp4", str(tmp_path), fm.NamingOptions(template=t, **k))[0]  # noqa: E731
    assert o("{channel} - {title}") == "Chan - T.mp4"
    assert o("{title} - {resolution}") == "T - 1080p.mp4"
    assert o("{title} [{id}]") == "T [vid].mp4"
    assert o("{serial} - {artist} - {title}", numbering=fm.NUM_PLAYLIST, padding=2) == "03 - Art - T.mp4"
    assert o("{title}", prefix="P_", suffix="_S") == "P_T_S.mp4"


def test_unknown_template_field_reported():
    assert fm.validate_template("{title} {bogus}") == ["bogus"]
    assert fm.validate_template("{title} {serial}") == []


def test_duplicate_titles_get_suffix(tmp_path):
    items = [fm.ItemInfo(title="Same"), fm.ItemInfo(title="Same"), fm.ItemInfo(title="same")]
    n = fm.plan_names(items, "mp3", str(tmp_path), fm.NamingOptions())
    assert n == ["Same.mp3", "Same (2).mp3", "same (3).mp3"]  # case-insensitive like Windows


def test_existing_file_never_overwritten(tmp_path):
    (tmp_path / "Song A.mp3").write_text("mine")
    n = fm.plan_names(_items(1), "mp3", str(tmp_path), fm.NamingOptions())
    assert n == ["Song A (2).mp3"]
    assert (tmp_path / "Song A.mp3").read_text() == "mine"


def test_case_insensitive_existing(tmp_path):
    (tmp_path / "SONG A.MP3").write_text("x")
    n = fm.plan_names(_items(1), "mp3", str(tmp_path), fm.NamingOptions())
    assert n == ["Song A (2).mp3"]
