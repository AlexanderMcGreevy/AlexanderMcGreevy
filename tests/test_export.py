import json
from datetime import date

from scoreboard import export
from scoreboard.sample import sample_board_data
from scoreboard.stats import compute_stats


def _export():
    data = sample_board_data()
    return data, export.build_export(data, compute_stats(data))


def test_export_has_the_numbers_the_phone_reads():
    data, out = _export()
    assert out["v"] == export.SCHEMA_VERSION
    assert out["as_of"] == data.today.isoformat()
    assert out["year"]["total"] == out["year"]["personal"] + out["year"]["work"]
    assert len(out["weekly"]) == 53
    assert out["active_days"]["count"] <= 365 + 7
    assert out["busiest_day"]["count"] >= out["avg_per_active_day"]
    assert 0 <= out["active_days"]["pct"] <= 100
    assert out["languages"] and {"name", "pct"} <= set(out["languages"][0])


def test_weekly_sums_match_year_window_total():
    _, out = _export()
    # the 53-week window is a little longer than 12 months, so it can only be >=
    assert sum(out["weekly"]) >= out["year"]["total"]


def test_busiest_week_is_the_max_of_weekly():
    _, out = _export()
    assert out["busiest_week"]["count"] == max(out["weekly"])


def test_personal_only_export_has_null_work():
    data = sample_board_data()
    from dataclasses import replace
    data = replace(data, work=None, languages_scope="personal")
    out = export.build_export(data, compute_stats(data))
    assert out["work_available"] is False
    assert out["year"]["work"] is None
    assert out["all_time"]["commits"]["work"] is None


def test_export_names_nothing_private():
    _, out = _export()
    text = export.dump(out).lower()
    for word in ("sample-work", "repo", "org", "token"):
        assert word not in text


def test_volatile_keys_do_not_count_as_a_change():
    _, out = _export()
    a = export.dump(out)
    b = dict(out, visitors=999, visitors_as_of="2030-01-01", as_of="2030-01-01")
    assert export.strip_volatile_json(a) == export.strip_volatile_json(export.dump(b))
    c = dict(out, stars=(out["stars"] or 0) + 1)
    assert export.strip_volatile_json(a) != export.strip_volatile_json(export.dump(c))


def test_dump_is_valid_json_with_trailing_newline():
    _, out = _export()
    text = export.dump(out)
    assert text.endswith("\n") and json.loads(text) == out


def test_export_lists_every_language_not_just_the_top_few():
    data, out = _export()
    names = [l["name"] for l in out["languages_all"]]
    assert set(data.personal.languages) <= set(names)
    assert len(names) >= len(out["languages"])
    assert names[: len(out["languages"])] == [l["name"] for l in out["languages"]]
    pcts = [l["pct"] for l in out["languages_all"]]
    assert pcts == sorted(pcts, reverse=True)
    assert abs(sum(pcts) - 100) < 0.5


def test_personal_scope_languages_all_ignores_work_bytes():
    from dataclasses import replace
    data = sample_board_data()
    data = replace(data, languages_scope="personal")
    out = export.build_export(data, compute_stats(data))
    assert {l["name"] for l in out["languages_all"]} == set(data.personal.languages)
