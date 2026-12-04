import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from etl.transform_page_insights import transform_page_insights
from etl.transform_page_metadata import transform_page_metadata
from etl.transform_post_metadata import transform_post_metadata
from etl.transform_post_insights import transform_post_insights

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> pd.DataFrame:
    return pd.DataFrame(json.loads((FIXTURES / name).read_text(encoding="utf-8")))


def test_transform_page_insights_normalizes_values():
    df = pd.DataFrame([
        {"page_id": "111", "metric": "m_int", "end_time": "2026-12-02T08:00:00+0000", "value": 10},
        {"page_id": "111", "metric": "m_none", "end_time": "2026-12-02T08:00:00+0000", "value": None},
        {"page_id": "111", "metric": "m_str", "end_time": "2026-12-02T08:00:00+0000", "value": "3.5"},
        {"page_id": "111", "metric": "m_dict", "end_time": "2026-12-02T08:00:00+0000", "value": {"like": 3, "love": 2}},
    ])

    out = transform_page_insights(df).set_index("metric")

    assert out.loc["m_int", "value"] == 10.0
    assert out.loc["m_none", "value"] == 0.0
    assert out.loc["m_str", "value"] == 3.5
    assert out.loc["m_dict", "value"] == 5.0
    assert json.loads(out.loc["m_dict", "value_breakdown"]) == {"like": 3, "love": 2}
    assert pd.isna(out.loc["m_int", "value_breakdown"])


def test_transform_page_insights_resolves_date_from_end_time():
    df = load_fixture("page_insights.json")
    df.insert(0, "page_id", "111")

    out = transform_page_insights(df)

    assert list(out.columns) == ["page_id", "date", "metric", "value", "value_breakdown", "year", "month"]
    reach = out[out["metric"] == "page_impressions_unique"].sort_values("date")
    assert reach["date"].tolist() == [date(2026, 12, 1), date(2026, 12, 2)]
    assert reach["value"].tolist() == [1200.0, 980.0]

    follows = out[out["metric"] == "page_daily_follows_unique"].iloc[0]
    assert follows["value"] == 7.0
    assert json.loads(follows["value_breakdown"]) == {"organic": 5, "paid": 2}
    assert out["month"].iloc[0] == "2026-12"


def test_transform_page_insights_rejects_empty():
    with pytest.raises(ValueError):
        transform_page_insights(pd.DataFrame())


def test_transform_page_metadata():
    df = pd.DataFrame([{"id": "111", "name": "Brand A", "fan_count": "1000", "followers_count": 1500}])

    out = transform_page_metadata(df, date(2026, 12, 4))

    row = out.iloc[0]
    assert row["page_id"] == "111"
    assert row["page_name"] == "Brand A"
    assert row["fan_count"] == 1000
    assert row["followers_count"] == 1500
    assert row["snapshot_date"] == date(2026, 12, 4)
    assert row["page_username"] is None


def test_transform_post_metadata_extracts_hashtags():
    out = transform_post_metadata(load_fixture("post_metadata.json"))

    first = out[out["post_id"] == "111_1"].iloc[0]
    assert first["hashtags"] == "khuyenmai,tetsale"
    assert str(first["created_time"].tz) == "UTC"
    assert pd.isna(out[out["post_id"] == "111_2"].iloc[0]["hashtags"])
    assert "reactions_total" not in out.columns


def test_transform_post_insights_merges_counts_and_insights():
    metadata = load_fixture("post_metadata.json")
    insights = pd.DataFrame([
        {"page_id": "111", "post_id": "111_1", "metric": "post_impressions_unique", "value": 3000},
        {"page_id": "111", "post_id": "111_1", "metric": "post_reactions_by_type_total", "value": {"like": 100, "love": 20}},
    ])

    out = transform_post_insights(
        df_insights=insights,
        df_post_metadata=metadata,
        snapshot_date=date(2026, 12, 4),
    )

    p1 = out[out["post_id"] == "111_1"].set_index("metric")["value"]
    assert p1["post_impressions_unique"] == 3000.0
    assert p1["post_reactions_by_type_total"] == 120.0
    assert p1["reactions_total"] == 120.0
    assert p1["comments_total"] == 9.0
    assert p1["shares_total"] == 4.0
    assert set(out[out["post_id"] == "111_2"]["metric"]) == {"reactions_total", "comments_total", "shares_total"}
    assert (out["snapshot_date"] == date(2026, 12, 4)).all()
    assert not out.duplicated(["post_id", "metric"]).any()


def test_transform_post_insights_without_insights_keeps_counts():
    out = transform_post_insights(
        df_insights=pd.DataFrame(columns=["page_id", "post_id", "metric", "value"]),
        df_post_metadata=load_fixture("post_metadata.json"),
        snapshot_date=date(2026, 12, 4),
    )
    assert len(out) == 6
