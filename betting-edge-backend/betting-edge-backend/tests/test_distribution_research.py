from app.distribution_research import (
    distribution, usage_fields, usage_summary, event_opponent,
    game_hits, pair_dependence, construct_profiles, nba_matchup,
)
from app.nflverse_stats import analyze_weekly
from app.nba_stats import player_research
from app.providers.odds_api import OddsApiProvider
import asyncio


def test_threshold_distribution_and_pushes():
    data = distribution([{"value": v} for v in [0, 1, 2, 3, 4, 100]], 2)
    assert data["median"] == 2
    assert data["percentiles"]["p10"] == 0
    assert data["threshold"]["last_5"] == {
        "sample_size": 5, "over": .4, "under": .4, "push": .2}
    assert data["threshold"]["season"]["over"] == .5
    assert data["threshold"]["weighted"]["push"] > 0
    assert data["validated_probability"] is False
    assert distribution([])["status"] == "unavailable"


def test_usage_does_not_impute_missing_fields():
    assert usage_fields({"targets": "4", "carries": "NaN"}, ("targets", "carries")) == {"targets": 4}
    assert usage_summary([{"usage": {"targets": 4}}, {"usage": {}}])["targets"] == {
        "average": 4, "last_5_average": 4, "sample_size": 1}


def test_shared_game_dependence_and_exclusion():
    a = {i: i % 2 for i in range(10)}
    b = {i: 1 - i % 2 for i in range(10)}
    assert pair_dependence(a, b)["shrunk_phi"] == -.5
    assert pair_dependence(a, {99: 1})["status"] == "insufficient_shared_games"
    assert pair_dependence(a, {i: 1 for i in range(10)})["status"] == "constant_outcome"
    results = [{"id": k, "status": "researched", "score": score}
               for k, score in (("a", 25), ("b", 22), ("duplicate", 21), ("c", 20))]
    profiles = construct_profiles(results, {"a": ("1", a), "b": ("2", b),
                                           "duplicate": ("1", a), "c": ("3", a)})
    assert profiles[0]["ids"] == ["a", "c"]
    assert profiles[0]["negative_conflicts_excluded"] == 1
    assert profiles[0]["estimated_pairs"] == 1
    assert profiles[0]["validated_probability"] is False


def test_nfl_shared_week_is_not_shared_game():
    a = game_hits([{"week": 1, "team": "MIN", "opponent": "GB", "value": 4}], 2, "Over", "nfl")
    b = game_hits([{"week": 1, "team": "KC", "opponent": "DEN", "value": 4}], 2, "Over", "nfl")
    c = game_hits([{"week": 1, "team": "GB", "opponent": "MIN", "value": 4}], 2, "Over", "nfl")
    assert not (a.keys() & b.keys())
    assert a.keys() == c.keys()
    assert event_opponent("MIN", "Minnesota Vikings", "Green Bay Packers", "nfl") == "GB"
    assert event_opponent("KC", "Minnesota Vikings", "Green Bay Packers", "nfl") is None


def test_nfl_rushing_attempts_and_usage():
    row = {"season": "2026", "season_type": "REG", "week": "1", "player_id": "p",
           "player_display_name": "Test Player", "team": "MIN", "opponent_team": "GB",
           "carries": "7", "targets": "3"}
    data = analyze_weekly([row], "Test Player", "rushing_attempts", 6.5, 2026)
    assert data["distribution"]["median"] == 7
    assert data["usage"]["targets"]["average"] == 3


def test_nba_full_history_usage_and_matchup():
    rows = []
    for i in range(20):
        for pid, team, pts in [(1, "BOS", 10), (2, "NYK", 20)]:
            rows.append({"player_id": pid, "player_name": f"Player {pid}", "game_id": str(i),
                         "game_date": f"2026-11-{i+1:02}", "season_type": "regular-season",
                         "team_abbreviation": team, "pts": pts, "reb": 2, "ast": 3,
                         "fg3m": 1, "min": 30, "fga": 5})
    data = player_research(rows, "Player 1", 2027, "points", 9.5, include_full_history=True)
    assert len(data["games"]) == 15 and len(data["full_history"]) == 20
    assert data["distribution"]["sample_size"] == 20
    assert data["usage"]["fga"]["average"] == 5
    assert nba_matchup(rows, "points", "BOS")["opponent_allowed_per_game"] == 20
    assert event_opponent("BOS", "Boston Celtics", "New York Knicks", "nba") == "NYK"


def test_odds_alternate_market_cache_is_order_insensitive():
    async def run():
        provider = OddsApiProvider("fake", "https://example.invalid")
        calls = []
        async def fake_get(path, params):
            calls.append((path, params))
            return {"id": "game", "bookmakers": []}, {"x-requests-last": "2"}
        provider._get = fake_get
        await provider.event_props("basketball_nba", "game", markets="player_points_alternate,player_assists_alternate")
        _, quota = await provider.event_props("basketball_nba", "game", markets="player_assists_alternate,player_points_alternate")
        assert len(calls) == 1
        assert quota["cached"] and quota["last"] == "0"
        await provider.event_props("basketball_nba", "game", markets="player_points")
        assert len(calls) == 2
    asyncio.run(run())
