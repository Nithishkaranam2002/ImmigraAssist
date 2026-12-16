import re
from dataclasses import dataclass, field
from typing import Optional
from app.ingestion.pdf_parser import ParsedDocument
from app.utils.logger import logger


@dataclass
class Chunk:
    text: str
    chunk_index: int
    section: Optional[str] = None
    clause: Optional[str] = None
    page_number: Optional[int] = None
    chunk_type: str = "law"           # "law" or "case"
    block_type: Optional[str] = None  # for cases: "facts", "ruling", "opinion" etc


class LawChunker:
    """
    Chunks law/policy documents by clause boundary.
    Each clause becomes one chunk.
    Falls back to section-level chunking if no clauses found.
    """

    # matches "Clause 1.1", "Clause 1.2.3", "§ 1.1" etc
    CLAUSE_SPLIT_PATTERN = re.compile(
        r"(?=Clause\s+\d+[\.\d]*|§\s*\d+[\.\d]*)",
        re.IGNORECASE
    )

    # matches "Section 1", "Section 2.1" etc
    SECTION_SPLIT_PATTERN = re.compile(
        r"(?=Section\s+\d+[\.\d]*)",
        re.IGNORECASE
    )

    # current heading tracker
    CLAUSE_HEADER = re.compile(
        r"^(Clause\s+\d+[\.\d]*|§\s*\d+[\.\d]*)(.*?)$",
        re.IGNORECASE | re.MULTILINE
    )
    SECTION_HEADER = re.compile(
        r"^(Section\s+\d+[\.\d]*)(.*?)$",
        re.IGNORECASE | re.MULTILINE
    )

    MAX_CHUNK_TOKENS = 512   # max tokens per chunk

    def chunk(self, doc: ParsedDocument) -> list[Chunk]:
        logger.info(f"Law chunking: '{doc.doc_title}'")
        chunks = []
        current_section = None
        chunk_index = 0

        # try splitting by clause first
        splits = self.CLAUSE_SPLIT_PATTERN.split(doc.raw_text)

        if len(splits) <= 2:
            # no clauses found — fall back to section splitting
            logger.warning("No clauses found, falling back to section splitting")
            splits = self.SECTION_SPLIT_PATTERN.split(doc.raw_text)

        for split in splits:
            split = split.strip()
            if not split or len(split) < 50:
                continue

            # detect section from content
            section_match = self.SECTION_HEADER.search(split)
            if section_match:
                current_section = section_match.group(1).strip()

            # detect clause label
            clause_match = self.CLAUSE_HEADER.search(split)
            clause = clause_match.group(1).strip() if clause_match else None

            # if chunk is too long, split it further by paragraph
            sub_chunks = self._split_if_too_long(split)

            for sub in sub_chunks:
                chunks.append(Chunk(
                    text=sub,
                    chunk_index=chunk_index,
                    section=current_section,
                    clause=clause,
                    chunk_type="law",
                ))
                chunk_index += 1

        logger.info(f"Law chunker produced {len(chunks)} chunks")
        return chunks

    def _split_if_too_long(self, text: str) -> list[str]:
        """Split oversized chunks by paragraph."""
        # rough token estimate: 1 token ≈ 4 chars
        if len(text) / 4 <= self.MAX_CHUNK_TOKENS:
            return [text]

        paragraphs = text.split("\n\n")
        result = []
        current = ""

        for para in paragraphs:
            if len((current + para)) / 4 > self.MAX_CHUNK_TOKENS and current:
                result.append(current.strip())
                current = para
            else:
                current += "\n\n" + para

        if current.strip():
            result.append(current.strip())

        return result


class CaseChunker:
    """
    Chunks case files by legal argument block:
    FACTS → OPINION → RULING → CITED STATUTES
    Falls back to paragraph chunking if no blocks found.
    """

    # Line-start headings only. A bare lookahead also matches inside ordinary
    # words ("withholding", "in order", "the Board held") and the short-fragment
    # filter then drops the holding and the disposition.
    BLOCK_PATTERNS = {
        "facts": re.compile(
            r"(?im)^[ \t]*(?:FACTS|BACKGROUND|STATEMENT OF FACTS)\b"
        ),
        "opinion": re.compile(
            r"(?im)^[ \t]*(?:OPINION|ANALYSIS|DISCUSSION)\b"
        ),
        "ruling": re.compile(
            r"(?im)^[ \t]*(?:RULING|DECISION|HELD|HOLDING|ORDER)\b"
        ),
        "statutes": re.compile(
            r"(?im)^[ \t]*(?:CITED|REFERENCES|STATUTES CITED|AUTHORITIES)\b"
        ),
    }

    MAX_CHUNK_TOKENS = 768  # cases can be slightly larger chunks

    def chunk(self, doc: ParsedDocument) -> list[Chunk]:
        logger.info(f"Case chunking: '{doc.doc_title}'")
        chunks = []
        chunk_index = 0
        text = doc.raw_text

        # find heading lines only; text before the first heading is kept
        block_positions = []
        for block_type, pattern in self.BLOCK_PATTERNS.items():
            for match in pattern.finditer(text):
                block_positions.append((match.start(), block_type))

        block_positions.sort(key=lambda x: x[0])

        if not block_positions:
            # no blocks found — fall back to paragraph chunking
            logger.warning("No case blocks found, falling back to paragraph chunking")
            return self._paragraph_fallback(text)

        spans: list[tuple[int, str]] = []
        seen_starts: set[int] = set()
        for start_pos, block_type in block_positions:
            if start_pos in seen_starts:
                continue
            seen_starts.add(start_pos)
            spans.append((start_pos, block_type))
        if spans[0][0] > 0:
            spans.insert(0, (0, "preamble"))

        # Attach a short heading line (often just "ORDER: The appeal is dismissed.")
        # to the neighboring block instead of discarding it.
        pieces: list[tuple[str, str]] = []
        pending = ""
        for i, (start_pos, block_type) in enumerate(spans):
            end_pos = spans[i + 1][0] if i + 1 < len(spans) else len(text)
            piece = text[start_pos:end_pos].strip()
            if not piece:
                continue
            if len(piece) < 50:
                pending = f"{pending}\n\n{piece}".strip() if pending else piece
                continue
            if pending:
                piece = f"{pending}\n\n{piece}"
                pending = ""
            pieces.append((piece, block_type))
        if pending:
            if pieces:
                prev_text, prev_type = pieces[-1]
                pieces[-1] = (f"{prev_text}\n\n{pending}", prev_type)
            else:
                pieces.append((pending, "preamble"))

        for piece, block_type in pieces:
            sub_chunks = self._split_if_too_long(piece)
            for sub in sub_chunks:
                chunks.append(Chunk(
                    text=sub,
                    chunk_index=chunk_index,
                    chunk_type="case",
                    block_type=block_type,
                ))
                chunk_index += 1

        logger.info(f"Case chunker produced {len(chunks)} chunks")
        return chunks

    def _paragraph_fallback(self, text: str) -> list[Chunk]:
        """Split by paragraph when no blocks are detected."""
        paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 100]
        return [
            Chunk(
                text=para,
                chunk_index=i,
                chunk_type="case",
                block_type="paragraph",
            )
            for i, para in enumerate(paragraphs)
        ]

    def _split_if_too_long(self, text: str) -> list[str]:
        if len(text) / 4 <= self.MAX_CHUNK_TOKENS:
            return [text]

        paragraphs = text.split("\n\n")
        result = []
        current = ""

        for para in paragraphs:
            if len((current + para)) / 4 > self.MAX_CHUNK_TOKENS and current:
                result.append(current.strip())
                current = para
            else:
                current += "\n\n" + para

        if current.strip():
            result.append(current.strip())

        return result


def get_chunker(doc_type: str) -> LawChunker | CaseChunker:
    """Factory — returns the right chunker based on doc type."""
    if doc_type == "law":
        return LawChunker()
    return CaseChunker()