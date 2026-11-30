"""Скачать архив партий 3+2 для годового разбора (Python 3 и curl)."""

import argparse
import json
import re
import subprocess
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
USER_AGENT = "chess-archive/1.0 (https://github.com/egoregor92-beep/chess)"


def download(url):
    return subprocess.check_output(
        ["curl", "--fail", "--silent", "--show-error", "--location",
         "--retry", "3", "--max-time", "90", "--user-agent", USER_AGENT, url],
        encoding="utf-8",
    )


def collect_games(player, start, end):
    base = "https://api.chess.com/pub/player/" + quote(player.lower(), safe="") + "/games"
    archives = json.loads(download(base + "/archives"))["archives"]
    first_month = start.strftime("%Y/%m")
    last_month = end.strftime("%Y/%m")
    games = {}
    for url in sorted(archives):
        month = "/".join(url.rsplit("/", 2)[-2:])
        if not first_month <= month <= last_month:
            continue
        print(f"Загрузка {month}", flush=True)
        archive = download(url + "/pgn").strip()
        if not archive.startswith('[Event "'):
            raise ValueError(f"В ответе {url}/pgn отсутствует PGN")
        for pgn in re.split(r'\n+(?=\[Event ")', archive):
            headers, moves = pgn.split("\n\n", 1)
            tags = dict(re.findall(r'^\[(\w+) "(.*)"\]$', headers, re.MULTILINE))
            if tags["TimeControl"] != "180+2":
                continue
            ended = date.fromisoformat(tags["EndDate"].replace(".", "-"))
            if start <= ended <= end:
                link = tags["Link"]
                if not moves.strip().endswith(tags["Result"]):
                    raise ValueError(f"Неполная запись партии {link}")
                games[link] = (ended, tags["EndTime"], pgn.rstrip())
    return [pgn for _, _, pgn in sorted(games.values())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", default="EgorBaranouski")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2025, 11, 30),
                        help="Первая дата окончания партии по UTC (ГГГГ-ММ-ДД)")
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 11, 29),
                        help="Последняя дата включительно по UTC (ГГГГ-ММ-ДД)")
    parser.add_argument("--output", type=Path, help="По умолчанию games/<игрок>.pgn")
    args = parser.parse_args()
    if args.start > args.end:
        parser.error("Начало периода позже конца")
    if not re.fullmatch(r"[\w-]+", args.player):
        parser.error("Некорректное имя игрока")
    output = args.output or ROOT / "games" / f"{args.player}.pgn"
    games = collect_games(args.player, args.start, args.end)
    if not games:
        parser.exit(1, "За указанный период партий 3+2 не найдено.\n")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp_dir:
        temp_path = Path(temp_dir) / "archive.pgn"
        temp_path.write_text("\n\n".join(games) + "\n", encoding="utf-8")
        temp_path.replace(output)
    print(f"Сохранено партий: {len(games)}. Файл: {output}")


if __name__ == "__main__":
    main()
