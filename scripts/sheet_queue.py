"""Google Sheets job queue (unchanged semantics from the previous engine).

Columns A-M are exactly the legacy layout so existing rows keep working; N-P are appended:

 A Status  B Raw_News_Input  C Badge  D Headline  E Hook_Pill  F Bullets  G YT_Title  H YT_Desc
 I YT_Tags  J IG_Caption  K Image_Path  L Created_At  M Error_Log  | N Source_URL  O Visual_Theme
 P Summary_5W1H

Status flow: PENDING -> PROCESSING -> DONE | ERROR | REJECTED. A run that finds no AI provider puts
the row back to PENDING so it is retried (ERROR rows are never retried).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from config import ROOT

IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT_SHEET_ID = "1Hoq6Qshq7RZNh3cV7AmmUqVbF1ULnwXqf1uaU4_FlC4"
CREDS_FILE = str(ROOT / "credentials.json")

COL_STATUS, COL_RAW, COL_ERROR_LOG = 1, 2, 13
COL_SOURCE_URL, COL_THEME, COL_SUMMARY = 14, 15, 16
TOTAL_COLUMNS = 16
EXTRA_HEADERS = {COL_SOURCE_URL: "Source_URL", COL_THEME: "Visual_Theme", COL_SUMMARY: "Summary_5W1H"}

BULLETIN_SHEET = "Bulletins"
LONGFORM_SHEET = "LongForm"
LONGFORM_HEADERS = ["Published_At", "Kind", "Title", "Source_URL", "YouTube_URL"]
BULLETIN_HEADERS = ["Bulletin_ID", "Slot", "Published_At", "Position", "Headline", "Source_URL", "YouTube_URL"]

PENDING, PROCESSING, DONE, ERROR, REJECTED = "PENDING", "PROCESSING", "DONE", "ERROR", "REJECTED"


@dataclass
class PendingRow:
    index: int  # 1-based sheet row
    raw_input: str
    source_url: str
    created_at: str = ""  # Created_At text (column L, IST); empty on very old rows


def age_hours_of(created_at: str, now: datetime | None = None) -> float | None:
    """Hours since a Created_At text (``%d-%m-%Y %I:%M:%S %p``, IST); None when it cannot be read."""
    try:
        made = datetime.strptime(created_at.strip(), "%d-%m-%Y %I:%M:%S %p").replace(tzinfo=IST)
    except (ValueError, AttributeError):
        return None
    return max(0.0, ((now or datetime.now(IST)) - made).total_seconds() / 3600)


def now_ist() -> str:
    return datetime.now(IST).strftime("%d-%m-%Y %I:%M:%S %p")


def summary_5w1h_text(five: dict) -> str:
    labels = [("what", "काय"), ("when", "केव्हा"), ("who", "कोण"), ("where", "कुठे"), ("why", "का"), ("how", "कसे")]
    return "\n".join(f"{marathi}: {five.get(key) or '—'}" for key, marathi in labels)


class SheetQueue:
    def __init__(self, sheet):
        self.sheet = sheet

    @classmethod
    def connect(cls) -> "SheetQueue":
        import gspread  # lazy: only the real pipeline needs it

        client = gspread.service_account(filename=CREDS_FILE)
        sheet = client.open_by_key(os.getenv("GOOGLE_SHEET_ID") or DEFAULT_SHEET_ID).sheet1
        queue = cls(sheet)
        queue.ensure_columns()
        return queue

    # ----- setup ------------------------------------------------------------------------------

    def ensure_columns(self) -> None:
        """Add the N-P columns and their headers when they are not there yet."""
        if getattr(self.sheet, "col_count", TOTAL_COLUMNS) < TOTAL_COLUMNS:
            self.sheet.add_cols(TOTAL_COLUMNS - self.sheet.col_count)
        header = self.sheet.row_values(1)
        for col, name in EXTRA_HEADERS.items():
            if len(header) < col or not str(header[col - 1]).strip():
                self.sheet.update_cell(1, col, name)

    # ----- bulletin log (separate worksheet, the reel queue is never touched) ------------------

    def _bulletin_sheet(self):
        book = self.sheet.spreadsheet
        try:
            return book.worksheet(BULLETIN_SHEET)
        except Exception:  # noqa: BLE001 - gspread.WorksheetNotFound; create it on first use
            ws = book.add_worksheet(title=BULLETIN_SHEET, rows=500, cols=len(BULLETIN_HEADERS))
            ws.append_row(BULLETIN_HEADERS)
            return ws

    def bulletin_known_keys(self) -> set[str]:
        """Source URLs and headlines already used in an earlier bulletin (lower-cased)."""
        keys: set[str] = set()
        for row in self._bulletin_sheet().get_all_values()[1:]:
            for idx in (4, 5):  # Headline, Source_URL
                if len(row) > idx and row[idx].strip():
                    keys.add(row[idx].strip().lower())
        return keys

    def record_bulletin(self, slot: str, items: list[dict], video_url: str) -> None:
        ws = self._bulletin_sheet()
        stamp = now_ist()
        bulletin_id = stamp.replace(" ", "_").replace(":", "")
        ws.append_rows(
            [
                [bulletin_id, slot, stamp, str(i + 1), it["headline"], (it.get("source") or {}).get("url", ""), video_url]
                for i, it in enumerate(items)
            ]
        )

    # ----- explainer / quiz log (separate worksheet) -------------------------------------------

    def _longform_sheet(self):
        book = self.sheet.spreadsheet
        try:
            return book.worksheet(LONGFORM_SHEET)
        except Exception:  # noqa: BLE001 - gspread.WorksheetNotFound; create it on first use
            ws = book.add_worksheet(title=LONGFORM_SHEET, rows=500, cols=len(LONGFORM_HEADERS))
            ws.append_row(LONGFORM_HEADERS)
            return ws

    def longform_known_keys(self) -> set[str]:
        """Titles and source URLs already used by an explainer or quiz (lower-cased)."""
        keys: set[str] = set()
        for row in self._longform_sheet().get_all_values()[1:]:
            for idx in (2, 3):
                if len(row) > idx and row[idx].strip():
                    keys.update(part.strip().lower() for part in row[idx].split("\n") if part.strip())
        return keys

    def record_longform(self, kind: str, title: str, source_urls: str, video_url: str) -> None:
        self._longform_sheet().append_row([now_ist(), kind, title, source_urls, video_url])

    # ----- reading ----------------------------------------------------------------------------

    def _rows(self) -> list[list[str]]:
        return self.sheet.get_all_values()

    def slot_taken(self, key: str) -> bool:
        """True when a reel already carries ``Slot: <key>`` in its status note (see ``schedule.py``)."""
        marker = f"Slot: {key}"
        return any(len(row) >= COL_ERROR_LOG and marker in row[COL_ERROR_LOG - 1] for row in self._rows()[1:])

    def purge_old_rows(self, days: float = 7, now: datetime | None = None) -> int:
        """Delete rows whose Created_At (column L) is older than ``days``; the header and rows with no readable date stay.

        Returns the number of rows deleted. Deletes the bottom-most block first so row numbers stay valid."""
        limit = days * 24
        old = []
        for i, row in enumerate(self._rows()[1:], start=2):
            created = row[12 - 1] if len(row) >= 12 else ""
            age = age_hours_of(created, now)
            if age is not None and age > limit:
                old.append(i)
        blocks: list[list[int]] = []
        for i in old:
            if blocks and blocks[-1][-1] == i - 1:
                blocks[-1].append(i)
            else:
                blocks.append([i])
        for block in reversed(blocks):
            self.sheet.delete_rows(block[0], block[-1])
        return len(old)

    def known_keys(self) -> set[str]:
        """Lower-cased raw inputs and source URLs already queued (for de-duplication)."""
        keys: set[str] = set()
        for row in self._rows()[1:]:
            if len(row) >= COL_RAW and row[COL_RAW - 1].strip():
                keys.add(row[COL_RAW - 1].strip().lower())
            if len(row) >= COL_SOURCE_URL and row[COL_SOURCE_URL - 1].strip():
                keys.add(row[COL_SOURCE_URL - 1].strip().lower())
        return keys

    def youtube_reel_uploads_today(self, date: str) -> int:
        """Videos already uploaded to YouTube on ``date`` (YYYY-MM-DD, IST), counted from the status notes."""
        long_done, short_done = self.youtube_uploads_today(date)
        return long_done + short_done

    def youtube_uploads_today(self, date: str) -> tuple[int, int]:
        """(16:9 videos, Shorts) uploaded to YouTube on ``date``: a Short's note carries the `[Short]` marker."""
        marker = f"YouTube: OK {date}"
        notes = [row[COL_ERROR_LOG - 1] for row in self._rows()[1:] if len(row) >= COL_ERROR_LOG and marker in row[COL_ERROR_LOG - 1]]
        shorts = sum(1 for n in notes if "[Short]" in n)
        return len(notes) - shorts, shorts

    def long_videos_today(self, date: str) -> int:
        """16:9 videos made for a posting slot on ``date`` (their note starts with `[16:9` and carries `Slot: <date>`)."""
        marker = f"Slot: {date}"
        return sum(1 for row in self._rows()[1:] if len(row) >= COL_ERROR_LOG and "[16:9" in row[COL_ERROR_LOG - 1] and marker in row[COL_ERROR_LOG - 1])

    def last_theme(self) -> str | None:
        """Visual_Theme of the most recently finished reel (None when there is none)."""
        for row in reversed(self._rows()[1:]):
            if len(row) >= COL_THEME and row[COL_THEME - 1].strip():
                return row[COL_THEME - 1].strip()
        return None

    def pending_rows(self) -> list[PendingRow]:
        rows = self._rows()
        if len(rows) < 2:
            return []
        out = []
        for i, row in enumerate(rows[1:], start=2):
            status = row[COL_STATUS - 1].strip().upper() if len(row) >= COL_STATUS else ""
            raw = row[COL_RAW - 1].strip() if len(row) >= COL_RAW else ""
            url = row[COL_SOURCE_URL - 1].strip() if len(row) >= COL_SOURCE_URL else ""
            created = row[12 - 1].strip() if len(row) >= 12 else ""
            if status == PENDING and raw:
                out.append(PendingRow(i, raw, url, created))
        return out

    # ----- writing ----------------------------------------------------------------------------

    def append_pending(self, raw_input: str, source_url: str) -> None:
        row = [""] * TOTAL_COLUMNS
        row[COL_STATUS - 1] = PENDING
        row[COL_RAW - 1] = raw_input
        row[12 - 1] = now_ist()  # Created_At (column L); internal only, never shown on screen
        row[COL_SOURCE_URL - 1] = source_url
        self.sheet.append_row(row)

    def set_status(self, row: int, status: str, note: str | None = None) -> None:
        self.sheet.update_cell(row, COL_STATUS, status)
        if note is not None:
            self.sheet.update_cell(row, COL_ERROR_LOG, note)

    def write_story(self, row: int, story: dict) -> None:
        """Store the generated copy in columns C-K and N-P for later reference."""
        scenes = story.get("scenes", [])
        caption = f"{story.get('social_caption', '')}\n\n{story.get('hashtags', '')}".strip()
        content = [
            story.get("category", ""),
            scenes[0]["headline"] if scenes else "",
            scenes[0]["tts_text"] if scenes else "",
            json.dumps([{"headline": s["headline"], "description": s["description"]} for s in scenes], ensure_ascii=False),
            story.get("social_title", ""),
            story.get("social_caption", ""),
            story.get("hashtags", ""),
            caption,
            "remotion",
        ]
        self.sheet.update(range_name=f"C{row}:K{row}", values=[content])
        self.sheet.update(
            range_name=f"N{row}:P{row}",
            values=[
                [
                    story.get("source", {}).get("url", ""),
                    story.get("visual_theme", ""),
                    summary_5w1h_text(story.get("five_w_one_h", {})),
                ]
            ],
        )
