"""tools/verify_report.py: the summary of a `sync --verify` log."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

LOG = """\
INFO Premier League 2023-24: verified against wikipedia: VERIFIED=379 MISMATCH=1 UNCONFIRMED=0 SOURCE_BEHIND=0
WARNING Premier League 2023-24: MISMATCH Arsenal v Chelsea: stored 5–0, wikipedia 4–0
INFO Premier League 2023-24: standings checked against wikipedia: VERIFIED=19 MISMATCH=1 UNCONFIRMED=0
WARNING Premier League 2023-24: MISMATCH table Arsenal: stored pos 2, P38 W28 D5 L5 91-29 89 pts, wikipedia pos 2, P38 W28 D5 L5 90-29 89 pts
INFO FIFA World Cup 2022: verified against wikipedia: VERIFIED=64 MISMATCH=0 UNCONFIRMED=0 SOURCE_BEHIND=0 unpaired=2
WARNING La Liga 2026-27: SOURCE_BEHIND Girona v Getafe: stored -, wikipedia 1–0
"""


def _load() -> ModuleType:
    path = Path(__file__).parent.parent / "tools" / "verify_report.py"
    spec = importlib.util.spec_from_file_location("verify_report", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


vr = _load()


def test_log_totals_and_disagreements() -> None:
    report = vr.parse_log(LOG.splitlines())
    assert report.seasons == 2
    assert report.matches["Premier League"]["VERIFIED"] == 379
    assert report.matches["FIFA World Cup"]["unpaired"] == 2
    assert report.tables["Premier League"]["MISMATCH"] == 1
    assert set(report.disagreements) == {
        "Premier League 2023-24: MISMATCH Arsenal v Chelsea",
        "Premier League 2023-24: MISMATCH table Arsenal",
        "La Liga 2026-27: SOURCE_BEHIND Girona v Getafe",
    }
    assert not report.failed


def test_new_and_gone_since_the_baseline(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    log = tmp_path / "sync.log"
    log.write_text(LOG, encoding="utf-8")
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        json.dumps({"disagreements": {"Premier League 2023-24: MISMATCH table Arsenal": "", "Serie A 2017-18: MISMATCH table SS Lazio": ""}}),
        encoding="utf-8",
    )
    summary = tmp_path / "summary.md"
    assert vr.main([str(log), "--baseline", str(baseline), "--markdown", str(summary)]) == 0
    text = summary.read_text(encoding="utf-8")
    assert "Since the baseline: 1 new, 1 gone" in text
    assert "⚠️ new: `Premier League 2023-24: MISMATCH Arsenal v Chelsea`" in text
    assert "✅ gone: `Serie A 2017-18: MISMATCH table SS Lazio`" in text
    assert "::warning title=New mismatch::Premier League 2023-24: MISMATCH Arsenal v Chelsea" in capsys.readouterr().out


def test_failed_season_fails_the_report(tmp_path: Path) -> None:
    log = tmp_path / "sync.log"
    log.write_text(LOG + "ERROR FIFA World Cup 2026: FAILED: unknown team 'Türkiye'\n", encoding="utf-8")
    out = tmp_path / "report.json"
    assert vr.main([str(log), "--json", str(out), "--markdown", str(tmp_path / "s.md")]) == 1
    assert json.loads(out.read_text(encoding="utf-8"))["failed"] == {"FIFA World Cup 2026": "unknown team 'Türkiye'"}


def test_missing_baseline_is_ignored(tmp_path: Path) -> None:
    log = tmp_path / "sync.log"
    log.write_text(LOG, encoding="utf-8")
    md = tmp_path / "s.md"
    assert vr.main([str(log), "--baseline", str(tmp_path / "none.json"), "--markdown", str(md)]) == 0
    assert "Since the baseline" not in md.read_text(encoding="utf-8")


def test_unchanged_season_lines_count_like_verified_ones() -> None:
    """Seasons skipped as unchanged log their stored statuses in the same lines (skip-unchanged-seasons D6)."""
    log = """\
INFO CONMEBOL Copa Libertadores 2015: verified against wikipedia: VERIFIED=124 MISMATCH=1 UNCONFIRMED=0 SOURCE_BEHIND=0 unchanged
WARNING CONMEBOL Copa Libertadores 2015: MISMATCH Boca Juniors v CA River Plate: stored 0–3, wikipedia unchanged since 2026-10-21
INFO CONMEBOL Copa Libertadores 2015: standings checked against wikipedia: VERIFIED=32 MISMATCH=0 UNCONFIRMED=0 unchanged
INFO Copa del Rey 2024-25: verified against wikipedia: VERIFIED=120 MISMATCH=0 UNCONFIRMED=0 SOURCE_BEHIND=0 unpaired=7 unchanged
"""
    report = vr.parse_log(log.splitlines())
    assert report.seasons == 2
    assert report.matches["CONMEBOL Copa Libertadores"]["MISMATCH"] == 1
    assert report.matches["Copa del Rey"]["unpaired"] == 7
    assert report.tables["CONMEBOL Copa Libertadores"]["VERIFIED"] == 32
    assert set(report.disagreements) == {"CONMEBOL Copa Libertadores 2015: MISMATCH Boca Juniors v CA River Plate"}



EVENTS_LOG = """\
INFO FIFA World Cup 2010: verified against wikipedia: VERIFIED=64 MISMATCH=0 UNCONFIRMED=0 SOURCE_BEHIND=0 unpaired=0
INFO FIFA World Cup 2010: events verified against wikipedia: VERIFIED=63 MISMATCH=1 UNCONFIRMED=0 SOURCE_BEHIND=0
WARNING FIFA World Cup 2010: MISMATCH events Serbia v Ghana: stored vs wikipedia: Serbia: Aleksandar Lukovic: cards Y 73' vs Y 54', 2Y 74'
INFO FIFA World Cup 2014: events verified against wikipedia: VERIFIED=64 MISMATCH=0 UNCONFIRMED=0 SOURCE_BEHIND=0 unchanged
"""


def test_events_totals_and_disagreements() -> None:
    """verify-match-events D5: an events summary line per season and one line per disagreement."""
    report = vr.parse_log(EVENTS_LOG.splitlines())
    assert report.seasons == 1  # counted from the results line only
    assert report.events["FIFA World Cup"]["VERIFIED"] == 127
    assert report.disagreements == {
        "FIFA World Cup 2010: MISMATCH events Serbia v Ghana": "vs wikipedia: Serbia: Aleksandar Lukovic: cards Y 73' vs Y 54', 2Y 74'"
    }
    assert "| FIFA World Cup | 127 | 1 | 0 | 0 |" in vr.markdown(report, None)


GOALS_LOG = """\
INFO FIFA Club World Cup 2000: verified against wikipedia: VERIFIED=15 MISMATCH=0 UNCONFIRMED=0 SOURCE_BEHIND=0 unpaired=0
INFO FIFA Club World Cup 2000: goals verified against wikipedia: VERIFIED=14 MISMATCH=1 UNCONFIRMED=0 SOURCE_BEHIND=0
WARNING FIFA Club World Cup 2000: MISMATCH goals Raja Club Athletic v Al-Nassr: stored vs wikipedia: Al-Nassr: Mahdi Al-Dosari 24' vs Al-Bishi 24'
INFO FIFA Club World Cup 2001: goals verified against wikipedia: VERIFIED=3 MISMATCH=0 UNCONFIRMED=0 SOURCE_BEHIND=2 unchanged
"""


def test_goals_totals_and_disagreements() -> None:
    """verify-match-goals D5: a goals summary line per season and one line per mismatch."""
    report = vr.parse_log(GOALS_LOG.splitlines())
    assert report.goals["FIFA Club World Cup"]["VERIFIED"] == 17
    assert report.goals["FIFA Club World Cup"]["SOURCE_BEHIND"] == 2
    assert list(report.disagreements) == ["FIFA Club World Cup 2000: MISMATCH goals Raja Club Athletic v Al-Nassr"]
    assert "| FIFA Club World Cup | 17 | 1 | 0 | 2 |" in vr.markdown(report, None)
