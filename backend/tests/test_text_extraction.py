from docx import Document

from app.services.text_extraction import extract_text_from_file


def test_extract_docx_text_includes_headers_paragraphs_and_tables(tmp_path):
    path = tmp_path / "cv.docx"
    document = Document()
    document.sections[0].header.paragraphs[0].text = "Header Name"
    document.add_paragraph("Body summary")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Skill"
    table.cell(0, 1).text = "Python"
    table.cell(1, 0).text = "Education"
    table.cell(1, 1).text = "Master"
    document.save(path)

    text = extract_text_from_file(path, ".docx")

    assert "Header Name" in text
    assert "Body summary" in text
    assert "Python" in text
    assert "Master" in text
