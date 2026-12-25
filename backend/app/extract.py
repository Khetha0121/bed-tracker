from extract import quote_found

PAGES = ["intro", "The scheme provides 93\nstudio rooms."]

def test_quote_must_be_on_page_and_hold_the_number():
    assert quote_found(PAGES, 2, "provides 93 studio rooms", 93)
    assert not quote_found(PAGES, 1, "provides 93 studio rooms", 93)
    assert not quote_found(PAGES, 2, "provides 93 studio rooms", 9)
    assert not quote_found(PAGES, 7, "intro", None)
