"""Pruebas con HTML de ejemplo (imita la estructura de la SEP; no es texto suyo)."""
import datetime

import pytest

import sep
import server

CONTENTS = """<div id="content"><ul>
<li><a href="entries/freewill/"><strong>free will</strong></a></li>
<li>abduction <ul><li><a href="entries/abduction/peirce.html">x</a></li>
<li><a href="entries/abduction/"><strong>logic of</strong></a></li></ul></li>
</ul></div>"""
ENTRY = """<html><head><meta name="DC.creator" content="Doe, Jane"></head><body>
<h1>Sample</h1><div id="pubinfo">First published 2000</div>
<div id="preamble"><p>Intro.</p></div>
<div id="main-text"><h2><a name="A">1. First</a></h2><p>Alpha <em>text</em>.</p>
<h3>1.1 Sub</h3><ul><li><p>Item</p></li></ul><h2>2. Second</h2><p>Beta.</p></div>
<div id="bibliography"><ul><li>Doe, J., 2000, A book.</li><li>Roe, R., 2001, Paper.</li></ul></div>
<div id="related-entries"><p><a href="../other-one/">other</a></p></div></body></html>"""


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    monkeypatch.setattr(sep, "fetch", lambda p: CONTENTS if p == "contents.html" else ENTRY)


def test_search():
    assert sep.search("free will")[0][0] == "freewill"
    assert sep.search("abduction") == [("abduction", "abduction: logic of")]


def test_tools():
    assert "1.1 Sub" in server.indice("sample")
    first = server.leer("sample", "1")
    assert "Alpha text." in first and first.count("Item") == 1 and "Beta" not in first
    assert "Intro." in server.leer("sample", "0")
    assert "Doe, Jane" in server.citar("sample")
    assert "Roe" not in server.bibliografia("sample", "doe")
    assert "other-one" in server.indice("sample")


def test_errors_and_slugs():
    assert sep.slug_of("https://plato.stanford.edu/entries/freewill/") == "freewill"
    with pytest.raises(sep.SepError):
        sep.slug_of("../../etc")
    with pytest.raises(sep.SepError):
        server.leer("sample", "9")


def test_edition():
    assert sep.edition(datetime.date(2026, 12, 3)) == "fall2026"
    assert sep.edition(datetime.date(2027, 1, 5)) == "win2026"
