"""Parse the FG (finished goods) tab of the GOPL cost sheet.

The tab holds one costing block per product. Blocks sit side by side in column
groups (title in column A, I or P) and are stacked vertically. Every block has
the same internal layout relative to its title column:

    title cell        -> column c
    label column      -> column c + 2
    value column      -> column c + 5

so the parser finds blocks by their *text labels*, never by absolute row numbers.
The only prices it reads are the Minimum Selling Price (MSP) rows. MSP is private:
only the MSP and add-on rows are read; all other costing rows are ignored.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

LABEL_OFFSET = 2
VALUE_OFFSET = 5
MAX_BLOCK_ROWS = 420

_TITLE_RE = re.compile(r"part\s*no\.?\s*[:\-]*\s*([A-Za-z0-9.]{6,})", re.I)
_PART_WORD_RE = re.compile(r"part\s*no", re.I)
# Some titles carry the part number in brackets without the words "Part No", e.g. "... Ton-1Fall (AM303TCPB)".
_BRACKET_PART_RE = re.compile(r"\((AMC?[\d.]+T?[A-Z]{2,}[A-Z0-9.]*)\)")

# Label patterns (compared after removing all whitespace, lower-cased).
_MSP = "minimumsellingprice"
_EXTRA_PATTERNS = (
    "extra/mtrcost-minimumsellingprice(msp)",
    "oh+p&margin(msp)",
    "oh+p&margin(msp)",
)
_ADDON = "addons(fabrication-assembly"


def _norm(text: object) -> str:
    return re.sub(r"\s+", "", str(text).lower()) if isinstance(text, str) else ""


def _num(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


@dataclass
class Block:
    part_no: str
    title: str
    row: int  # 1-based sheet row of the title
    col: int  # 0-based column of the title (0, 8 or 15)
    key: str = ""  # unique id: part_no, or part_no#<col> when the sheet repeats a part number
    msp: float | None = None
    extra_msp: float | None = None  # MSP of one extra metre of lift
    addon_msps: list[float] = field(default_factory=list)

    @property
    def where(self) -> str:
        return f"R{self.row}C{self.col}"


@dataclass
class ParseResult:
    blocks: list[Block]
    notes: list[str]  # human-readable reasons, no amounts


def _cell(rows: list[list], r: int, c: int) -> object:
    if r < 0 or r >= len(rows):
        return None
    row = rows[r]
    return row[c] if 0 <= c < len(row) else None


def find_titles(rows: list[list]) -> tuple[list[tuple[int, int, str, str]], list[str]]:
    """Return ([(row, col, title, part_no)], [notes reasons])."""
    titles: list[tuple[int, int, str, str]] = []
    notes: list[str] = []
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            if not isinstance(value, str) or len(value) < 12:
                continue
            if _PART_WORD_RE.search(value):
                match = _TITLE_RE.search(value)
                if not match:
                    notes.append(f"R{r + 1}C{c}: title has no complete part number: {value.strip()[:60]}")
                    continue
            else:
                match = _BRACKET_PART_RE.search(value)
                if not match:
                    continue
            titles.append((r, c, value.strip(), match.group(1).strip(".")))
    return titles, notes


def parse_fg(rows: list[list]) -> ParseResult:
    titles, notes = find_titles(rows)
    by_col: dict[int, list[int]] = {}
    for r, c, _, _ in titles:
        by_col.setdefault(c, []).append(r)

    blocks: list[Block] = []
    seen: dict[str, Block] = {}
    for r, c, title, part_no in titles:
        later = [x for x in by_col[c] if x > r]
        end = min(later[0] if later else len(rows), r + MAX_BLOCK_ROWS)
        block = Block(part_no=part_no, title=title, row=r + 1, col=c)

        msp_row = None
        for rr in range(r + 1, end):
            label = _norm(_cell(rows, rr, c + LABEL_OFFSET))
            if _MSP in label and "extra" not in label:
                msp_row = rr
                block.msp = _num(_cell(rows, rr, c + VALUE_OFFSET))
                break
        if msp_row is None:
            if not _PART_WORD_RE.search(title):
                continue  # bracket-only title with no price row: some other costing block, not a product
            notes.append(f"{block.where} {part_no}: no 'Minimum Selling Price (MSP)' row")
            continue

        for rr in range(msp_row + 1, min(end, msp_row + 14)):
            label = _norm(_cell(rows, rr, c + LABEL_OFFSET))
            if any(label == p for p in _EXTRA_PATTERNS):
                block.extra_msp = _num(_cell(rows, rr, c + VALUE_OFFSET))
        for rr in range(msp_row + 1, end):
            label = _norm(_cell(rows, rr, c + LABEL_OFFSET))
            if label.startswith(_ADDON):
                value = _num(_cell(rows, rr, c + VALUE_OFFSET))
                if value is not None:
                    block.addon_msps.append(value)

        if part_no in seen:
            # The sheet reuses a part number for the spark-proof / ISI copy in column group 2.
            block.key = f"{part_no}#{c}"
            notes.append(f"INFO {block.where} {part_no}: part number repeated (first at {seen[part_no].where}); kept as {block.key}")
        else:
            block.key = part_no
            seen[part_no] = block
        blocks.append(block)
    return ParseResult(blocks=blocks, notes=notes)
