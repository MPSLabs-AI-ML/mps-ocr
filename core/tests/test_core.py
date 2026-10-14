import pytest

from pdf_data_extractor import (
    BaseEngine, CapabilityNotSupportedError, ExtractionResult, MarkdownConverter, OCRExtractor,
    PDFExtractor, Table, TableExtractor, UnknownEngineError, describe_engines, engines_supporting,
    list_engines, register_engine,
)
from pdf_data_extractor import registry


class DummyTables(BaseEngine, TableExtractor):
    name = "dummy"
    requires = ()

    def extract(self, path, pages=None, **opts):
        return ExtractionResult(str(path), self.name)

    def extract_tables(self, path, pages=None, **opts):
        return [Table(rows=[["a", "b"]], page=1)]


@pytest.fixture
def pdf(tmp_path):
    f = tmp_path / "x.pdf"
    f.write_bytes(b"%PDF-1.4")
    return f


@pytest.fixture(autouse=True)
def _register():
    register_engine("dummy", DummyTables)


def test_builtin_engines_listed_without_importing_heavy_libs():
    assert set(list_engines()) >= {"pymupdf", "tesseract", "easyocr", "paddleocr", "ocrmypdf", "docling", "mineru"}


def test_capability_matrix():
    d = describe_engines()
    assert "TableExtractor" in d["pymupdf"]["capabilities"]
    assert "OCRExtractor" in d["easyocr"]["capabilities"]
    assert "SearchablePDFMaker" in d["ocrmypdf"]["capabilities"]
    assert {"MarkdownConverter", "LayoutAnalyzer"} <= set(d["docling"]["capabilities"])
    assert "MarkdownConverter" not in d["pymupdf"]["capabilities"]


def test_engines_supporting_includes_custom():
    assert "dummy" in engines_supporting(TableExtractor)
    assert "dummy" not in engines_supporting(OCRExtractor)


def test_use_explicit_engine_ok(pdf):
    assert PDFExtractor().extract_tables(pdf, engine="dummy")[0].rows == [["a", "b"]]


def test_use_explicit_engine_without_capability_raises(pdf):
    with pytest.raises(CapabilityNotSupportedError) as e:
        PDFExtractor().to_markdown(pdf, engine="dummy")
    assert "MarkdownConverter" in str(e.value)


def test_unknown_engine():
    with pytest.raises(UnknownEngineError):
        PDFExtractor().get_engine("nope")


def test_default_engine_falls_back_to_installed(monkeypatch):
    monkeypatch.setattr(registry, "_PREFERENCE", ["pymupdf", "easyocr"])
    avail = {"pymupdf": False, "easyocr": True}
    monkeypatch.setattr(registry, "get_engine_class",
                        lambda n: type("E", (), {"is_available": staticmethod(lambda: avail.get(n, False))}))
    assert registry.default_engine_name() == "easyocr"


def test_pymupdf_text_tables_images_metadata(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Hello extractor, this is a test page")
    f = tmp_path / "t.pdf"
    doc.save(f)
    ex = PDFExtractor(engine="pymupdf")
    assert "Hello extractor" in ex.extract_text(f).text
    assert ex.extract_tables(f) == []
    assert ex.extract_images(f) == []
    assert ex.read_metadata(f)["page_count"] == 1
