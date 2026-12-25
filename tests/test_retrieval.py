from retrieval import Paragraph, parse, words


def test_boundaries_and_original_text():
    raw = "Preface\n# First\nA **bold**\nline.\n \nOne more.\n### Next ###\nLast."
    assert list(parse("guide.md", raw)) == [
        Paragraph("guide.md", 1, "", "Preface"),
        Paragraph("guide.md", 2, "First", "A **bold**\nline."),
        Paragraph("guide.md", 3, "First", "One more."),
        Paragraph("guide.md", 4, "Next", "Last."),
    ]


def test_unicode_and_distinct_words():
    assert words("CAFÉ, café 42! side-by_side") == {"café", "42", "side", "by"}
