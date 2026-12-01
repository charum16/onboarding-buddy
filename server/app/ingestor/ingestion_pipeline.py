import csv
import json
from pathlib import Path
from typing import Callable
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from fastapi.concurrency import run_in_threadpool
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from pypdf import PdfReader

from app.core.config import DEFAULT_CHUNK_STRATEGY
from app.repository.chunk_repo import ChunkRepo
from app.repository.document_repo import DocumentRepo
from app.utils.ai_provider import AIProvider

ChunkFn = Callable[[str], list[tuple[str, list[float]]]]


class IngestionPipeline:
    def __init__(
        self, document_repo: DocumentRepo, chunk_repo: ChunkRepo, ai: AIProvider
    ) -> None:
        self._documents = document_repo
        self._chunks = chunk_repo
        self._ai = ai

    async def ingest(self, file_path: str, strategy: str = DEFAULT_CHUNK_STRATEGY) -> int:
        path = Path(file_path)
        chunk_fn = self._resolve_chunker(strategy)
        pages = await run_in_threadpool(self._read_pages, path)

        # Read, chunk and embed everything BEFORE touching the database,
        # so a failure here leaves nothing behind.
        rows = await run_in_threadpool(self._chunk_pages, pages, chunk_fn)
        if not rows:
            raise ValueError(f"No chunks produced from {path.name}")

        document = await self._documents.add_document(path.name)
        doc_id = document.id
        try:
            await self._chunks.add_chunks(doc_id, rows)
        except Exception:
            await self._documents.delete_document(doc_id)  # no orphan document
            raise
        return doc_id

    @staticmethod
    def _chunk_pages(
        pages: list[str], chunk_fn: ChunkFn
    ) -> list[tuple[str, int, list[float]]]:
        return [
            (content, page_number, embedding)
            for page_number, page_text in enumerate(pages, start=1)
            for content, embedding in chunk_fn(page_text)
        ]

    @staticmethod
    def _read_pages(path: Path) -> list[str]:
        if not path.is_file():
            raise FileNotFoundError(path)
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            pages = [page.extract_text() or "" for page in PdfReader(path).pages]
        elif suffix == ".csv":
            try:
                with path.open(encoding="utf-8", newline="") as file:
                    pages = ["\n".join(" | ".join(row) for row in csv.reader(file))]
            except csv.Error as exc:
                raise ValueError(f"Unable to read CSV file {path.name}: {exc}") from exc
        elif suffix == ".json":
            content = json.loads(path.read_text(encoding="utf-8"))
            pages = [json.dumps(content, indent=2, ensure_ascii=False)]
        elif suffix == ".xlsx":
            pages = IngestionPipeline._read_excel_pages(path)
        elif suffix in {".txt", ".md"}:
            pages = [path.read_text(encoding="utf-8")]
        else:
            raise ValueError(f"Unsupported file type: {suffix or '(no extension)'}")
        if not any(page.strip() for page in pages):
            raise ValueError(f"No extractable text in {path.name}")
        return pages

    @staticmethod
    def _read_excel_pages(path: Path) -> list[str]:
        try:
            workbook = load_workbook(path, read_only=True, data_only=True)
            try:
                pages = []
                for sheet in workbook.worksheets:
                    rows = [
                        " | ".join(
                            str(value)
                            for value in row
                            if value is not None and str(value).strip()
                        )
                        for row in sheet.iter_rows(values_only=True)
                    ]
                    rows = [row for row in rows if row]
                    if rows:
                        pages.append(f"Sheet: {sheet.title}\n" + "\n".join(rows))
                return pages
            finally:
                workbook.close()
        except (BadZipFile, InvalidFileException, ParseError) as exc:
            raise ValueError(f"Unable to read Excel file {path.name}: {exc}") from exc

    def _resolve_chunker(self, strategy: str) -> ChunkFn:
        chunker = getattr(self, f"chunk_{strategy}", None)
        if chunker is None:
            raise ValueError(f"Unknown chunking strategy: {strategy!r}")
        return chunker
