from __future__ import annotations
import csv
from pathlib import Path
from typing import List, Dict

class CsvWriter:
    def __init__(
        self,
        output_dir: Path,
        filename: str,
        encoding: str = "utf-8-sig",
        delimiter: str = ",",
        quote: str = "minimal",
        escapechar: str | None = None,
        lineterminator: str = "CRLF",
        header: bool = True,
        columns: List[str] | None = None,
        null_value: str = "",
        max_description_chars: int | None = 2000,
        normalize_whitespace: bool = True,
    ) -> None:
        self.output_dir = output_dir
        self.filename = filename
        self.encoding = encoding
        self.delimiter = delimiter
        self.quote = quote
        self.escapechar = escapechar
        self.lineterminator = "\r\n" if lineterminator.upper() == "CRLF" else "\n"
        self.header = header
        self.columns = columns or [
            "event_title",
            "event_date",
            "location",
            "description",
            "page_url",
            "extract_date",
            "site_name",
        ]
        self.null_value = null_value
        self.max_description_chars = max_description_chars
        self.normalize_whitespace = normalize_whitespace

    def _csv_dialect(self):
        quoting_map = {
            "all": csv.QUOTE_ALL,
            "minimal": csv.QUOTE_MINIMAL,
            "none": csv.QUOTE_NONE,
            "nonnumeric": csv.QUOTE_NONNUMERIC,
        }
        quoting = quoting_map.get(self.quote, csv.QUOTE_MINIMAL)
        return {
            "delimiter": self.delimiter,
            "quoting": quoting,
            "escapechar": self.escapechar,
            "lineterminator": self.lineterminator,
        }

    def _prepare_record(self, record: Dict) -> Dict:
        prepped: Dict[str, str] = {}
        for col in self.columns:
            value = record.get(col)
            if value is None:
                value = self.null_value
            if isinstance(value, str):
                v = value
                if self.normalize_whitespace:
                    import re
                    v = re.sub(r"\s+", " ", v).strip()
                if self.max_description_chars and col == "description" and len(v) > self.max_description_chars:
                    v = v[: self.max_description_chars]
                prepped[col] = v
            else:
                prepped[col] = str(value)
        return prepped

    def write(self, records: List[Dict]) -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        out_path = self.output_dir / self.filename
        dialect = self._csv_dialect()
        with out_path.open("w", encoding=self.encoding, newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self.columns, **dialect)
            if self.header:
                writer.writeheader()
            for rec in records:
                writer.writerow(self._prepare_record(rec))
        return out_path
