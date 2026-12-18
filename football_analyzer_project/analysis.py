"""Загрузка датасета Matches.csv и аналитика проекта Football Analyzer.

Методы, входящие в задание:
- HashTable   -> структуры.py (индексы команд и лиг);
- SegmentTree -> запросы сумм голов и побед хозяев за период;
- binary_search_on_answer -> поиск минимальной разницы Elo, при которой
  доля побед хозяев достигает заданной цели;
- bootstrap   -> перцентильный доверительный интервал средней результативности
  и доли побед хозяев.
"""

import csv
import random
from bisect import bisect_left, bisect_right

from structures import HashTable, SegmentTree

DATASET_URL = ("https://raw.githubusercontent.com/xgabora/"
               "Club-Football-Match-Data-2000-2025/main/data/Matches.csv")


def _to_int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_matches(path):
    """Читает Matches.csv и возвращает список матчей без пропусков.

    Строки без счёта (FTHome/FTAway пустые) пропускаются: в датасете
    есть лиги, для которых статистика ведётся не полностью.
    """
    matches = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            date = (row.get("MatchDate") or "").strip()
            home = (row.get("HomeTeam") or "").strip()
            away = (row.get("AwayTeam") or "").strip()
            hg = _to_int(row.get("FTHome"))
            ag = _to_int(row.get("FTAway"))
            if not date or not home or not away or hg is None or ag is None:
                continue
            result = (row.get("FTResult") or "").strip()
            if result not in ("H", "D", "A"):
                result = "H" if hg > ag else ("D" if hg == ag else "A")
            matches.append({
                "date": date,
                "home": home,
                "away": away,
                "league": (row.get("Division") or "").strip(),
                "hg": hg,
                "ag": ag,
                "result": result,
                "home_elo": _to_float(row.get("HomeElo")),
                "away_elo": _to_float(row.get("AwayElo")),
            })
    return matches


def binary_search_on_answer(predicate, lo, hi, step=1.0):
    """Ищет МИНИМАЛЬНЫЙ x на [lo, hi], при котором predicate(x) истинно.

    Требование: предикат монотонно переходит из False в True по росту x.
    Каждая итерация сужает отрезок вдвое, поэтому число вызовов предиката
    O(log((hi - lo) / step)). Возвращает найденный x или None.
    """
    if not predicate(hi):
        return None
    if predicate(lo):
        return lo
    while hi - lo > step + 1e-9:
        mid = (lo + hi) / 2
        if predicate(mid):
            hi = mid
        else:
            lo = mid
    return hi


def bootstrap_ci(values, n_boot=1000, ci=0.95, seed=42):
    """Перцентильный бутстрап доверительного интервала среднего.

    values - числовая выборка; делается n_boot пересэмплирований с
    возвращением, статистика - выборочное среднее. Для скорости работа
    идёт максимум по MAX_BOOTSTRAP_POOL элементам выборки (случайное
    подмножество), сам принцип бутстрапа не меняется.
    """
    n = len(values)
    if n == 0:
        return None
    rng = random.Random(seed)
    pool = values
    if n > MAX_BOOTSTRAP_POOL:
        pool = rng.sample(values, MAX_BOOTSTRAP_POOL)
    m = len(pool)
    stats = []
    for _ in range(n_boot):
        total = sum(rng.choices(pool, k=m))
        stats.append(total / m)
    stats.sort()
    alpha = (1.0 - ci) / 2.0
    lo_i = min(n_boot - 1, int(alpha * n_boot))
    hi_i = min(n_boot - 1, int((1.0 - alpha) * n_boot))
    return {
        "mean": sum(values) / n,
        "low": stats[lo_i],
        "high": stats[hi_i],
        "n": n,
        "n_boot": n_boot,
        "ci": ci,
    }


MAX_BOOTSTRAP_POOL = 10000


class FootballData:
    """Датасет + все аналитические методы проекта."""

    def __init__(self, path):
        self.path = path
        self.matches = load_matches(path)
        # сортируем по дате: периоды и поиск работают по индексам
        self.matches.sort(key=lambda m: m["date"])
        self.dates = [m["date"] for m in self.matches]

        self._goals_tree = SegmentTree([m["hg"] + m["ag"] for m in self.matches])
        self._home_wins_tree = SegmentTree(
            [1 if m["result"] == "H" else 0 for m in self.matches])

        self._team_index = HashTable()    # команда -> индексы её матчей
        self._league_index = HashTable()  # лига -> индексы матчей
        for i, m in enumerate(self.matches):
            self._team_index.setdefault(m["home"], []).append(i)
            self._team_index.setdefault(m["away"], []).append(i)
            self._league_index.setdefault(m["league"], []).append(i)

        # для binary_search_on_answer: пары (разница Elo, победа хозяев),
        # отсортированные по разнице; суффиксные суммы дают предикат O(log n)
        pairs = [(m["home_elo"] - m["away_elo"], m["result"] == "H")
                 for m in self.matches if m["home_elo"] is not None
                 and m["away_elo"] is not None]
        pairs.sort(key=lambda p: p[0])
        self._elo_diffs = [p[0] for p in pairs]
        self._elo_wins = [p[1] for p in pairs]
        n = len(pairs)
        self._elo_suffix_wins = [0] * (n + 1)
        for i in range(n - 1, -1, -1):
            self._elo_suffix_wins[i] = self._elo_suffix_wins[i + 1] + \
                (1 if self._elo_wins[i] else 0)

    # ---------- 1. сводка ----------
    def summary(self):
        teams = set()
        total_goals = 0
        home_wins = draws = away_wins = 0
        for m in self.matches:
            teams.add(m["home"])
            teams.add(m["away"])
            total_goals += m["hg"] + m["ag"]
            if m["result"] == "H":
                home_wins += 1
            elif m["result"] == "D":
                draws += 1
            else:
                away_wins += 1
        return {
            "first_date": self.dates[0],
            "last_date": self.dates[-1],
            "matches": len(self.matches),
            "teams": len(teams),
            "leagues": len(self._league_index),
            "total_goals": total_goals,
            "avg_goals": round(total_goals / len(self.matches), 2),
            "home_wins": home_wins,
            "draws": draws,
            "away_wins": away_wins,
        }

    # ---------- 2. статистика команды (HashTable) ----------
    def team_stats(self, team):
        idxs = self._team_index.get(team)
        if not idxs:
            return None
        wins = draws = losses = goals_for = goals_against = 0
        for i in idxs:
            m = self.matches[i]
            if m["home"] == team:
                goals_for += m["hg"]
                goals_against += m["ag"]
                if m["result"] == "H":
                    wins += 1
                elif m["result"] == "D":
                    draws += 1
                else:
                    losses += 1
            else:
                goals_for += m["ag"]
                goals_against += m["hg"]
                if m["result"] == "A":
                    wins += 1
                elif m["result"] == "D":
                    draws += 1
                else:
                    losses += 1
        played = len(idxs)
        points = wins * 3 + draws
        return {
            "team": team,
            "played": played,
            "wins": wins,
            "draws": draws,
            "losses": losses,
            "points": points,
            "goals_for": goals_for,
            "goals_against": goals_against,
            "win_share": round(wins / played, 3) if played else 0,
        }

    # ---------- 3. период дат (SegmentTree) ----------
    def period_stats(self, date_from, date_to):
        lo = bisect_left(self.dates, date_from)
        hi = bisect_right(self.dates, date_to)
        goals = self._goals_tree.query(lo, hi)
        home_wins = self._home_wins_tree.query(lo, hi)
        # наивная проверка правильности дерева отрезков
        naive_goals = sum(self.matches[i]["hg"] + self.matches[i]["ag"]
                          for i in range(lo, hi))
        naive_wins = sum(1 for i in range(lo, hi)
                         if self.matches[i]["result"] == "H")
        count = hi - lo
        return {
            "from": date_from,
            "to": date_to,
            "matches": count,
            "goals": goals,
            "avg_goals": round(goals / count, 2) if count else 0,
            "home_wins": home_wins,
            "home_win_share": round(home_wins / count, 3) if count else 0,
            "check_ok": goals == naive_goals and home_wins == naive_wins,
        }

    # ---------- 4. binary_search_on_answer ----------
    def _home_win_share_from_diff(self, d):
        """Доля побед хозяев среди матчей с разницей Elo >= d."""
        i = bisect_left(self._elo_diffs, d)
        count = len(self._elo_diffs) - i
        if count == 0:
            return None
        return self._elo_suffix_wins[i] / count

    def elo_search(self, target_share, step=0.5):
        """Минимальная разница Elo (дома минус в гостях), при которой доля
        побед хозяев впервые достигает target_share (доля от 0 до 1)."""
        def predicate(d):
            share = self._home_win_share_from_diff(d)
            return share is not None and share >= target_share

        max_diff = self._elo_diffs[-1] if self._elo_diffs else 0
        found = binary_search_on_answer(predicate, 0.0, max_diff, step)
        if found is None:
            return None
        return {
            "diff": round(found, 2),
            "share": round(self._home_win_share_from_diff(found), 4),
            "step": step,
            "target": target_share,
        }

    def elo_curve(self, max_diff=800, step=50):
        """Кривая 'доля побед хозяев в зависимости от разницы Elo' для графика."""
        labels, shares = [], []
        d = 0
        while d <= max_diff:
            share = self._home_win_share_from_diff(d)
            if share is None:
                break
            labels.append(f"+{d}")
            shares.append(round(share * 100, 1))
            d += step
        return {"labels": labels, "shares": shares}

    # ---------- 5. bootstrap ----------
    def bootstrap(self, league=None, n_boot=1000):
        """Доверительные интервалы: среднее число голов и доля побед хозяев."""
        if league:
            idxs = self._league_index.get(league)
            if not idxs:
                return None
            matches = [self.matches[i] for i in idxs]
        else:
            matches = self.matches
        goals = [m["hg"] + m["ag"] for m in matches]
        wins = [1 if m["result"] == "H" else 0 for m in matches]
        goals_ci = bootstrap_ci(goals, n_boot=n_boot)
        wins_ci = bootstrap_ci(wins, n_boot=n_boot, seed=7)
        return {
            "league": league,
            "goals": goals_ci,
            "home_win_share": {
                "mean": round(wins_ci["mean"], 4),
                "low": round(wins_ci["low"], 4),
                "high": round(wins_ci["high"], 4),
            },
        }

    # ---------- 6. топ лиг ----------
    def leagues_top(self, limit=10):
        rows = []
        for league, idxs in self._league_index.items():
            goals = sum(self.matches[i]["hg"] + self.matches[i]["ag"]
                        for i in idxs)
            rows.append({
                "league": league,
                "matches": len(idxs),
                "goals": goals,
                "avg": round(goals / len(idxs), 2),
            })
        rows.sort(key=lambda r: r["avg"], reverse=True)
        return rows[:limit]

    def leagues_all(self):
        rows = []
        for league, idxs in self._league_index.items():
            rows.append({"league": league, "matches": len(idxs)})
        rows.sort(key=lambda r: r["matches"], reverse=True)
        return rows

    # ---------- 7. поиск матча ----------
    def find_match(self, date, home, away, limit=30):
        if date:
            lo = bisect_left(self.dates, date)
            hi = bisect_right(self.dates, date)
        else:
            lo, hi = 0, len(self.dates)
        found = []
        home_q = (home or "").lower()
        away_q = (away or "").lower()
        for i in range(lo, hi):
            m = self.matches[i]
            if home_q and home_q not in m["home"].lower():
                continue
            if away_q and away_q not in m["away"].lower():
                continue
            found.append({
                "date": m["date"],
                "league": m["league"],
                "home": m["home"],
                "away": m["away"],
                "score": f"{m['hg']}:{m['ag']}",
                "result": m["result"],
            })
            if len(found) >= limit:
                break
        return found

    def teams_autocomplete(self, query="", limit=10):
        query = query.lower()
        result = []
        for team in self._team_index.keys():
            if query.lower() in team.lower():
                result.append(team)
                if len(result) >= limit:
                    break
        return sorted(result)
