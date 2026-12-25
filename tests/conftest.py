import os
from pathlib import Path

from openpyxl import Workbook
import pytest

os.environ.setdefault("DB_ENGINE", "sqlite3")


@pytest.fixture
def make_excel_file(tmp_path: Path):
    def _create(rows: list[list], headers: list[str] | None = None, name: str = "fuel.xlsx") -> Path:
        wb = Workbook()
        ws = wb.active
        if headers is None:
            headers = [
                "OPIS Truckstop ID",
                "Truckstop Name",
                "Address",
                "City",
                "State",
                "Rack ID",
                "Retail Price",
            ]
        ws.append(headers)
        for row in rows:
            ws.append(row)
        path = tmp_path / name
        wb.save(path)
        return path

    return _create
