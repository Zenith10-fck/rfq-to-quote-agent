"""Real sheets have merged title cells. They broke the reader in the first practice run."""
import io

import openpyxl

from rfq_agent.intake import Request, _add_excel


def _read(book) -> Request:
    buffer = io.BytesIO()
    book.save(buffer)
    request = Request(id="x")
    _add_excel("list.xlsx", buffer.getvalue(), request, False)
    return request


def test_merged_title_cells_are_read():
    book = openpyxl.Workbook()
    sheet = book.active
    sheet["A1"] = "Refill list"
    sheet.merge_cells("A1:C1")
    sheet.append([])
    sheet.append(["Hex nut M6 zinc", 100, "ea"])
    text = _read(book).sources[0].text
    assert "Refill list" in text and "Hex nut M6 zinc | 100 | ea" in text


def test_hidden_columns_and_rows_stay_out_of_the_text():
    book = openpyxl.Workbook()
    sheet = book.active
    sheet["A1"], sheet["B1"], sheet["A2"] = "seen", "secret column", "secret row"
    sheet.column_dimensions["B"].hidden = True
    sheet.row_dimensions[2].hidden = True
    request = _read(book)
    assert "secret" not in request.sources[0].text
    assert any("secret column" in t for t in request.hidden_text) and any("secret row" in t for t in request.hidden_text)
