from scripts.dictionaries.fetch_census_names import surnames


def row(name, rank, count, share):
    return {"name": name, "rank": rank, "count": count, "pcthispanic": share}


def test_frequent_and_hispanic_surnames_are_kept():
    rows = [
        row("QUILL", "20000", "900", "2.4"),
        row("RAREONE", "20001", "890", "2.4"),
        row("MEJORADO", "30000", "500", "91.0"),
        row("TINYONE", "160000", "150", "91.0"),
        row("HIDDEN", "30001", "500", "(S)"),
        row("ALL OTHER NAMES", "", "1", "(S)"),
    ]
    assert list(surnames(rows)) == ["Quill", "Mejorado"]
