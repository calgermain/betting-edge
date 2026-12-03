"""Exploratory distributions, usage summaries and shared-game dependence.

No sportsbook requests; empirical frequencies are not calibrated probabilities.
"""
from collections import defaultdict
from itertools import combinations
from math import isfinite, sqrt
from statistics import mean


def number(value):
    try:
        n = float(value)
        return n if isfinite(n) else None
    except (ValueError, TypeError):
        return None


def usage_summary(games):
    result = {}
    keys = sorted({k for g in games for k in g.get("usage", {})})
    for key in keys:
        all_values = [g["usage"][key] for g in games if key in g.get("usage", {})]
        recent = [g["usage"][key] for g in games[:5] if key in g.get("usage", {})]
        if all_values:
            result[key] = {"average": round(mean(all_values), 3),
                           "last_5_average": round(mean(recent), 3) if recent else None,
                           "sample_size": len(all_values)}
    return result


def usage_fields(row, fields):
    return {key: v for key in fields if (v := number(row.get(key))) is not None and v >= 0}


def distribution(games, line=None):
    """Recency-weighted empirical distribution: 40% season + 60% last five.

    Quantiles use the inverse discrete CDF, preserving integer stat thresholds.
    No synthetic normal tails or implied odds; pushes are reported separately.
    """
    values = [v for g in games if (v := number(g.get("value"))) is not None]
    if not values:
        return {"status": "unavailable"}
    n = len(values)
    recent = min(5, n)
    weighted = sorted((v, .4/n + (.6/recent if i < recent else 0))
                      for i, v in enumerate(values))

    def quantile(q):
        cumulative = 0.0
        for v, w in weighted:
            cumulative += w
            if cumulative + 1e-12 >= q:
                return round(v, 3)
        return round(weighted[-1][0], 3)

    result = {"status": "exploratory", "sample_size": n,
              "median": quantile(.5),
              "percentiles": {f"p{p}": quantile(p/100) for p in (10, 25, 50, 75, 90)},
              "method": "60% last-five + 40% season empirical distribution; not calibrated",
              "validated_probability": False}
    if line is not None:
        def rates(sample):
            over = sum(v > line for v in sample)
            under = sum(v < line for v in sample)
            return {"sample_size": len(sample), "over": round(over/len(sample), 4),
                    "under": round(under/len(sample), 4),
                    "push": round((len(sample)-over-under)/len(sample), 4)}

        result["threshold"] = {"line": line, "season": rates(values),
                               "last_5": rates(values[:5]), "last_10": rates(values[:10]),
                               "weighted": {k: round(sum(w for v, w in weighted if predicate(v)), 4)
                                            for k, predicate in (
                                                ("over", lambda v: v > line),
                                                ("under", lambda v: v < line),
                                                ("push", lambda v: v == line))}}
    return result


NFL_TEAMS = dict(zip(
    ["Arizona Cardinals", "Atlanta Falcons", "Baltimore Ravens", "Buffalo Bills",
     "Carolina Panthers", "Chicago Bears", "Cincinnati Bengals", "Cleveland Browns",
     "Dallas Cowboys", "Denver Broncos", "Detroit Lions", "Green Bay Packers",
     "Houston Texans", "Indianapolis Colts", "Jacksonville Jaguars", "Kansas City Chiefs",
     "Las Vegas Raiders", "Los Angeles Chargers", "Los Angeles Rams", "Miami Dolphins",
     "Minnesota Vikings", "New England Patriots", "New Orleans Saints", "New York Giants",
     "New York Jets", "Philadelphia Eagles", "Pittsburgh Steelers", "San Francisco 49ers",
     "Seattle Seahawks", "Tampa Bay Buccaneers", "Tennessee Titans", "Washington Commanders"],
    "ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LV LAC LA MIA MIN NE NO NYG NYJ PHI PIT SF SEA TB TEN WAS".split()))
NBA_TEAMS = dict(zip(
    ["Atlanta Hawks", "Boston Celtics", "Brooklyn Nets", "Charlotte Hornets",
     "Chicago Bulls", "Cleveland Cavaliers", "Dallas Mavericks", "Denver Nuggets",
     "Detroit Pistons", "Golden State Warriors", "Houston Rockets", "Indiana Pacers",
     "Los Angeles Clippers", "Los Angeles Lakers", "Memphis Grizzlies", "Miami Heat",
     "Milwaukee Bucks", "Minnesota Timberwolves", "New Orleans Pelicans", "New York Knicks",
     "Oklahoma City Thunder", "Orlando Magic", "Philadelphia 76ers", "Phoenix Suns",
     "Portland Trail Blazers", "Sacramento Kings", "San Antonio Spurs", "Toronto Raptors",
     "Utah Jazz", "Washington Wizards"],
    "ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS".split()))
NBA_TEAMS["LA Clippers"] = "LAC"


def team_code(team, sport):
    mapping = NFL_TEAMS if sport == "nfl" else NBA_TEAMS
    code = mapping.get(team, str(team or "").upper())
    if sport == "nfl" and code == "LAR":
        return "LA"
    return code


def event_opponent(team, home, away, sport):
    team, home, away = (team_code(t, sport) for t in (team, home, away))
    if not all((team, home, away)) or home == away:
        return None
    return away if team == home else home if team == away else None


def nba_matchup(rows, market, opponent):
    """Opponent allowances per observed game, only when both teams are identifiable."""
    from .nba_stats import MARKETS
    if not opponent or market not in MARKETS:
        return {"status": "missing_context"}
    games = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if str(row.get("season_type", "")).lower() != "regular-season":
            continue
        team, game = row.get("team_abbreviation"), row.get("game_id")
        if not team or game is None:
            continue
        if market == "pra":
            parts = [number(row.get(k)) for k in ("pts", "reb", "ast")]
            value = sum(parts) if all(p is not None for p in parts) else None
        else:
            value = number(row.get(MARKETS[market]))
        games[str(game)][team_code(team, "nba")].append(value)
    allowed = defaultdict(list)
    for teams in games.values():
        if len(teams) != 2:
            continue
        a, b = teams
        if not teams[a] or not teams[b] or any(v is None for v in teams[a]+teams[b]):
            continue
        allowed[a].append(sum(teams[b]))
        allowed[b].append(sum(teams[a]))
    target = allowed.get(team_code(opponent, "nba"), [])
    league = [v for vals in allowed.values() for v in vals]
    if len(target) < 4 or not league or mean(league) <= 0:
        return {"status": "insufficient_sample", "sample_games": len(target)}
    return {"status": "descriptive", "opponent": opponent, "sample_games": len(target),
            "opponent_allowed_per_game": round(mean(target), 2),
            "league_allowed_per_game": round(mean(league), 2),
            "allowed_ratio": round(mean(target)/mean(league), 3),
            "warning": "Unadjusted observed team-game totals, not a forecast adjustment."}


def game_hits(games, line, side, sport):
    """Align only actual shared games, never unrelated same-date observations."""
    result = {}
    for g in games:
        v = number(g.get("value"))
        if v is None or v == line:
            continue  # push settlement is not modeled
        if sport == "nfl":
            team, opponent = g.get("team"), g.get("opponent")
            if not team or not opponent or g.get("week") is None:
                continue
            key = (g["week"], *sorted((team_code(team, sport), team_code(opponent, sport))))
        else:
            if g.get("game_id") is None:
                continue
            key = str(g["game_id"])
        result[key] = int(v > line if side == "Over" else v < line)
    return result


def pair_dependence(a, b, min_games=6):
    keys = a.keys() & b.keys()
    n = len(keys)
    if n < min_games:
        return {"status": "insufficient_shared_games", "shared_games": n}
    x, y = [a[k] for k in keys], [b[k] for k in keys]
    p, q = mean(x), mean(y)
    scale = sqrt(p*(1-p)*q*(1-q))
    if not scale:
        return {"status": "constant_outcome", "shared_games": n}
    joint = mean(i*j for i, j in zip(x, y))
    phi = (joint-p*q)/scale
    return {"status": "estimated", "shared_games": n,
            "phi": round(phi, 3), "shrunk_phi": round(phi*n/(n+10), 3),
            "historical_joint_hit_rate": round(joint, 3),
            "historical_independence_rate": round(p*q, 3)}


def construct_profiles(results, histories):
    """Screen same-player and materially negative shared-game pairs.

    Unknown dependence is explicitly reported; no independence assumption,
    combined probability, payout, or sportsbook availability is claimed.
    """
    ranked = sorted((r for r in results if r.get("status") == "researched"
                     and r.get("score", 0) > 0 and r["id"] in histories),
                    key=lambda r: (-r["score"], r["id"]))
    profiles = []
    for label, threshold in (("Strongest evidence", 15), ("Moderate evidence", 8),
                             ("Exploratory evidence", 0)):
        chosen, identities, pairs = [], set(), []
        excluded = 0
        for r in ranked:
            if r["score"] < threshold:
                continue
            player, hits = histories[r["id"]]
            if player in identities:
                continue
            checks = []
            for prior in chosen:
                dep = pair_dependence(hits, histories[prior["id"]][1])
                checks.append({"a": prior["id"], "b": r["id"], **dep})
            if any(p.get("shrunk_phi", 0) <= -.2 for p in checks):
                excluded += 1
                continue
            chosen.append(r)
            identities.add(player)
            pairs.extend(checks)
        if len(chosen) < 2:
            continue
        profiles.append({"name": label, "ids": [r["id"] for r in chosen],
                         "pairs": pairs, "negative_conflicts_excluded": excluded,
                         "estimated_pairs": sum(p["status"] == "estimated" for p in pairs),
                         "unknown_pairs": sum(p["status"] != "estimated" for p in pairs),
                         "validated_probability": False})
    return profiles
