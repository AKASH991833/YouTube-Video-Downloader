import pytest

from app.core import url_tools as ut


@pytest.mark.parametrize("url,kind", [
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", ut.KIND_VIDEO),
    ("https://youtu.be/dQw4w9WgXcQ", ut.KIND_VIDEO),
    ("https://youtu.be/dQw4w9WgXcQ?t=42", ut.KIND_VIDEO),
    ("https://www.youtube.com/shorts/dQw4w9WgXcQ", ut.KIND_SHORT),
    ("https://www.youtube.com/playlist?list=PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf", ut.KIND_PLAYLIST),
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf", ut.KIND_VIDEO_IN_PLAYLIST),
    ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", ut.KIND_MUSIC),
    ("https://www.youtube.com/@SomeChannel", ut.KIND_CHANNEL),
    ("youtube.com/watch?v=dQw4w9WgXcQ", ut.KIND_VIDEO),
    ("https://vimeo.com/12345", ut.KIND_OTHER),
])
def test_classify_kinds(url, kind):
    assert ut.classify(url).kind == kind


@pytest.mark.parametrize("bad", [
    "", "   ", "not a url", "ftp://youtube.com/watch?v=dQw4w9WgXcQ", "javascript:alert(1)",
    "https://www.youtube.com/watch?v=short", "https://www.youtube.com/watch", "https://www.youtube.com/",
    "https://youtu.be/", "file:///etc/passwd", "https://localhost",
])
def test_classify_invalid(bad):
    assert not ut.classify(bad).valid


def test_shell_metacharacters_rejected():
    assert not ut.classify("https://youtu.be/dQw4w9WgXcQ; rm -rf /").valid
    assert not ut.classify("https://youtu.be/dQw4w9WgXcQ\nhttps://evil").valid


def test_needs_choice_only_for_video_with_playlist():
    assert ut.classify("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf").needs_choice
    assert not ut.classify("https://youtu.be/dQw4w9WgXcQ").needs_choice


def test_canonical_collapses_variants():
    a = ut.canonical(ut.classify("https://youtu.be/dQw4w9WgXcQ?t=5"))
    b = ut.canonical(ut.classify("https://www.youtube.com/watch?v=dQw4w9WgXcQ&feature=share"))
    assert a == b


def test_dedupe():
    ok, dups, bad = ut.dedupe(["https://youtu.be/dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "junk"])
    assert len(ok) == 1 and len(dups) == 1 and len(bad) == 1


def test_dedupe_known():
    ok, dups, _ = ut.dedupe(["https://youtu.be/dQw4w9WgXcQ"], known={"https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
    assert not ok and len(dups) == 1


def test_parse_many_and_import():
    assert ut.parse_many("a b,c\nd") == ["a", "b", "c", "d"]
    txt = "# comment\nhttps://youtu.be/dQw4w9WgXcQ\n\nname,url\nx,https://youtu.be/aaaaaaaaaaa"
    assert ut.parse_import_file(txt) == ["https://youtu.be/dQw4w9WgXcQ", "https://youtu.be/aaaaaaaaaaa"]
