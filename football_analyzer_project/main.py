"""Точка входа: консольное меню Football Analyzer.

Запуск в PyCharm: правой кнопкой по main.py -> Run 'main'.
При первом запуске программа предложит скачать Matches.csv, если его нет.
"""

import os
import sys
import urllib.request

from analysis import DATASET_URL, FootballData

DATA_PATH = "Matches.csv"


def ensure_dataset():
    """Скачивает датасет, если файла Matches.csv нет рядом со скриптом."""
    if os.path.exists(DATA_PATH):
        return DATA_PATH
    answer = input(
        f"Файл {DATA_PATH} не найден. Скачать датасет (~50 МБ) сейчас? [y/N] "
    ).strip().lower()
    if answer not in ("y", "yes", "д", "да"):
        print("Укажите путь к Matches.csv: ", end="")
        path = input().strip().strip('"')
        if not os.path.exists(path):
            sys.exit("Файл не найден. Перезапустите программу с корректным путём.")
        return path
    print("Скачиваю", DATASET_URL)
    urllib.request.urlretrieve(DATASET_URL, DATA_PATH)
    print("Готово.")
    return DATA_PATH


def print_team(data, team):
    stats = data.team_stats(team)
    if stats is None:
        print(f"Команда '{team}' не найдена. Проверьте написание (латиницей).")
        return
    print()
    print(f"=== {stats['team']} ===")
    print(f"Матчей: {stats['played']}")
    print(f"Побед: {stats['wins']}  Ничьих: {stats['draws']}  "
          f"Поражений: {stats['losses']}")
    print(f"Очки (3 за победу): {stats['points']}")
    print(f"Голы: {stats['goals_for']} забито / {stats['goals_against']} пропущено")
    print(f"Доля побед: {stats['win_share']:.1%}")


def main():
    path = ensure_dataset()
    print("Загружаю данные... (при первом запуске может занять до минуты)")
    data = FootballData(path)
    print(f"Загружено {len(data.matches)} матчей.\n")

    while True:
        print("=" * 60)
        print("1. Сводка по датасету")
        print("2. Статистика команды            (HashTable)")
        print("3. Статистика за период дат      (SegmentTree)")
        print("4. Минимальная разница Elo       (binary_search_on_answer)")
        print("5. Bootstrap: доверительный интервал")
        print("6. Топ лиг по результативности")
        print("7. Поиск матча по дате и командам")
        print("8. Запустить веб-интерфейс (server.py)")
        print("0. Выход")
        choice = input("Выберите пункт: ").strip()

        if choice == "1":
            s = data.summary()
            print(f"\nПериод: {s['first_date']} — {s['last_date']}")
            print(f"Матчей: {s['matches']}, команд: {s['teams']}, лиг: {s['leagues']}")
            print(f"Голов всего: {s['total_goals']}, в среднем {s['avg_goals']} за матч")
            print(f"Победы дома: {s['home_wins']}, ничьи: {s['draws']}, "
                  f"в гостях: {s['away_wins']}")

        elif choice == "2":
            team = input("Название команды (например Arsenal): ").strip()
            print_team(data, team)

        elif choice == "3":
            d1 = input("Дата от (YYYY-MM-DD): ").strip()
            d2 = input("Дата до (YYYY-MM-DD): ").strip()
            ps = data.period_stats(d1, d2)
            print(f"\nМатчей: {ps['matches']}")
            print(f"Голов: {ps['goals']} (в среднем {ps['avg_goals']})")
            print(f"Побед хозяев: {ps['home_wins']} ({ps['home_win_share']:.1%})")
            print("Проверка наивным подсчётом:", "совпала" if ps["check_ok"] else "РАСХОЖДЕНИЕ")

        elif choice == "4":
            target = input("Целевая доля побед хозяев, % (например 55): ").strip()
            try:
                target = int(target) / 100
            except ValueError:
                print("Введите число, например 55")
                continue
            step = input("Шаг поиска в пунктах Elo [0.5]: ").strip()
            step = float(step) if step else 0.5
            res = data.elo_search(target, step)
            if res is None:
                print("Такая доля недостижима: даже при максимальной разнице Elo "
                      "хозяева побеждают реже.")
            else:
                print(f"\nМинимальная разница Elo: {res['diff']:+.2f}")
                print(f"Доля побед хозяев при ней: {res['share']:.1%}")

        elif choice == "5":
            league = input("Лига (код Division, например E0; пусто — весь датасет): ").strip()
            n_boot = input("Число пересэмплирований [1000]: ").strip()
            n_boot = int(n_boot) if n_boot else 1000
            res = data.bootstrap(league or None, n_boot=n_boot)
            if res is None:
                print("Лига не найдена. Коды смотрите в пункте 6.")
                continue
            g, h = res["goals"], res["home_win_share"]
            print(f"\nСреднее число голов в матче: {g['mean']:.2f}")
            print(f"95% ДИ: [{g['low']:.2f}, {g['high']:.2f}] "
                  f"({g['n_boot']} пересэмплирований)")
            print(f"Доля побед хозяев: {h['mean']:.1%}, "
                  f"95% ДИ: [{h['low']:.1%}, {h['high']:.1%}]")

        elif choice == "6":
            limit = input("Сколько лиг показать [10]: ").strip()
            limit = int(limit) if limit else 10
            print(f"\n{'Лига':6} {'Матчей':>8} {'Голов':>8} {'Ср.голов':>9}")
            for row in data.leagues_top(limit):
                print(f"{row['league']:6} {row['matches']:>8} "
                      f"{row['goals']:>8} {row['avg']:>9.2f}")

        elif choice == "7":
            date = input("Дата (YYYY-MM-DD, можно пусто): ").strip()
            home = input("Хозяева (можно часть имени): ").strip()
            away = input("Гости (можно часть имени): ").strip()
            found = data.find_match(date, home, away)
            if not found:
                print("Ничего не найдено.")
            for m in found:
                print(f"{m['date']}  {m['league']:4} {m['home']} — "
                      f"{m['away']}  {m['score']}")

        elif choice == "8":
            print("Запускаю сервер: python server.py (Ctrl+C для остановки)")
            os.system(f"{sys.executable} server.py")

        elif choice == "0":
            print("До встречи!")
            break
        else:
            print("Нет такого пункта.")


if __name__ == "__main__":
    main()
