"""Extract title-led parking rules from a text-based PDF."""

from itertools import groupby
from typing import Any, BinaryIO

import pdfplumber
from fastapi import HTTPException
from pdfminer.pdfexceptions import PDFException
from pdfplumber.utils import extract_text
from pdfplumber.utils.exceptions import MalformedPDFException, PdfminerException

MAX_PDF_PAGES = 100
MAX_EXTRACTED_CHARACTERS = 500_000


class ChunkingService:
    """Group PDF text by its tagged H1–H5 headings."""

    def extract_sections(self, source: BinaryIO) -> list[dict[str, str]]:
        if source.seek(0, 2) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="PDF upload exceeds 10 MiB")
        source.seek(0)
        if source.read(5) != b"%PDF-":
            raise HTTPException(status_code=415, detail="Uploaded file is not a PDF")
        source.seek(0)

        sections: list[dict[str, str]] = []
        title = ""
        body: list[str] = []
        extracted_characters = 0
        try:
            with pdfplumber.open(source, unicode_norm="NFC") as pdf:
                if len(pdf.pages) > MAX_PDF_PAGES:
                    raise HTTPException(status_code=422, detail=f"PDF must have at most {MAX_PDF_PAGES} pages")

                for page in pdf.pages:
                    headings = _heading_mcids(page.structure_tree)
                    for heading, parts in groupby(_page_text(page, headings), key=lambda part: part[0]):
                        text = "\n".join(part[1] for part in parts)
                        extracted_characters += len(text)
                        if extracted_characters > MAX_EXTRACTED_CHARACTERS:
                            raise HTTPException(status_code=422, detail="PDF contains too much text")
                        if heading is not None:
                            if title and body:
                                sections.append({"title": title, "text": "\n".join(body)})
                            title = " ".join(text.splitlines())
                            body = []
                        elif title:
                            body.append(text)
                    page.close()
        except (PDFException, PdfminerException, MalformedPDFException) as exc:
            raise HTTPException(status_code=422, detail="PDF is malformed or encrypted") from exc

        if title and body:
            sections.append({"title": title, "text": "\n".join(body)})
        if not sections:
            raise HTTPException(status_code=422, detail="PDF must contain a tagged heading (H1 to H5) followed by rule text")
        return sections


def _page_text(page, headings):
    """Yield text in reading order with its heading ID, if present."""
    for line in page.extract_text_lines():
        chars = (char for char in line["chars"] if char.get("tag") != "Artifact")
        for heading, group in groupby(chars, key=lambda char: headings.get(char.get("mcid"))):
            text = extract_text(list(group)).strip()
            if text:
                yield heading, text


def _heading_mcids(tree: list[dict[str, Any]]) -> dict[int, int]:
    """Map each page-local marked-content ID to its enclosing heading."""
    headings: dict[int, int] = {}
    pending = [(node, None) for node in tree]
    heading_count = 0
    while pending:
        node, heading = pending.pop()
        if node["type"] in {"H1", "H2", "H3", "H4", "H5"}:
            heading_count += 1
            heading = heading_count
        if heading is not None:
            headings.update((mcid, heading) for mcid in node.get("mcids", []))
        pending.extend((child, heading) for child in node.get("children", []))
    return headings
