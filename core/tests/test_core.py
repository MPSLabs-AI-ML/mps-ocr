import pytest
from pdf_data_extractor import PDFExtractor, UnknownEngineError, list_engines
from pdf_data_extractor import registry


def test_list_engines():
    assert set(list_engines()) >= {"pymupdf", "easyocr", "tesseract", "paddleocr", "ocrmypdf", "docling", "mineru"}


def test_unknown_engine():
    with pytest.raises(UnknownEngineError):
        PDFExtractor().get_engine("nope")


def test_default_engine_falls_back_to_installed(monkeypatch):
    # Pretend only easyocr is installed: default must become easyocr, not pymupdf.
    monkeypatch.setattr(registry, "_PREFERENCE", ["pymupdf", "easyocr"])
    avail = {"pymupdf": False, "easyocr": True}
    monkeypatch.setattr(registry, "get_engine_class",
                        lambda n: type("E", (), {"is_available": staticmethod(lambda: avail.get(n, False))}))
    assert registry.default_engine_name() == "easyocr"


def test_pymupdf_roundtrip(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Hello extractor, this is a test page")
    pdf = tmp_path / "t.pdf"
    doc.save(pdf)
    res = PDFExtractor().extract(pdf)
    assert "Hello extractor" in res.text
