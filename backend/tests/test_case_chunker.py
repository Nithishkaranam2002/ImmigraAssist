"""Case chunker must keep the caption, holding, and disposition.

Unanchored heading matches used to split inside words such as "withholding"
and "in order", and fragments under 50 characters were discarded.
"""
from app.ingestion.chunker import CaseChunker
from app.ingestion.classifier import DocumentClassifier
from app.ingestion.pdf_parser import ParsedDocument


BIA_OPINION = """CASE: Matter of L-E-A-
SOURCE: BIA Decision
COURT: bia
DATE: 2019-07-29
CITATION: 27 I&N Dec. 581
OUTCOME: denied
URL: https://www.courtlistener.com/opinion/123/matter-of-l-e-a/

============================================================

SYLLABUS:
The Attorney General held that the decision was correct in order to deny asylum.

FULL OPINION:
The respondent appeals the Immigration Judge's decision denying his applications for asylum and withholding of removal.
The Board held that the respondent's proposed social group was not cognizable. The Immigration Judge's decision is affirmed in order to deny both forms of protection.
ORDER
The appeal is dismissed.
"""

HEADED_OPINION = """Matter of A-B-, 27 I&N Dec. 316 (A.G. 2018)

FACTS
The respondent is a native of El Salvador who sought asylum and withholding of removal after entering the United States without inspection.

OPINION
The Board held that private criminal violence, without more, is not persecution on account of a protected ground.

ORDER
The appeal is dismissed.
"""


def _chunk(text: str) -> str:
    doc = ParsedDocument(raw_text=text, pages=[], total_pages=1, doc_title="bia")
    chunks = CaseChunker().chunk(doc)
    return "\n".join(chunk.text for chunk in chunks)


def test_bia_opinion_keeps_caption_holding_and_disposition():
    joined = _chunk(BIA_OPINION)

    assert "Matter of L-E-A-" in joined
    assert "27 I&N Dec. 581" in joined
    assert "The Attorney General held that the decision was correct" in joined
    assert "The Board held that the respondent's proposed social group was not cognizable" in joined
    assert "withholding of removal" in joined
    assert "The appeal is dismissed" in joined


def test_explicit_headings_keep_each_section():
    joined = _chunk(HEADED_OPINION)

    assert "Matter of A-B-" in joined
    assert "sought asylum and withholding of removal" in joined
    assert "private criminal violence, without more, is not persecution" in joined
    assert "The appeal is dismissed" in joined


def test_scraped_bia_opening_is_classified_as_a_case():
    result = DocumentClassifier().classify(BIA_OPINION)
    assert result.doc_type == "case"
