#!/usr/bin/env python

import argparse
import random
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from common import BaseDB, get_single_int, seconds_to_str_time


def offset_for_year(year: int) -> int:
    if not 0 < year < 10000:
        raise ValueError("Please provide a positive year under 10000")

    example_date = date(year, 4, 1)
    return (example_date.weekday() + 2) % 7


@dataclass
class TableEntry:
    year: int
    correct: bool
    given_answer: int
    time_taken: int
    date: datetime


@dataclass
class PerfectRunTimes:
    n: int
    time_taken: float
    date: datetime


@dataclass
class StatsForPeriod:
    start_day: date
    correct: int = 0
    attempts: int = 0
    total_time: float = 0.0

    @property
    def percentage(self) -> float:
        if self.attempts == 0:
            return float("NaN")
        else:
            return 100 * self.correct / self.attempts

    @property
    def avg_time(self) -> float:
        if self.attempts == 0:
            return float("NaN")
        else:
            return self.total_time / self.attempts


class Database(BaseDB):
    table_name = "year_modifier_times"
    best_scores_table = "year_modifier_best_scores"

    def __init__(self) -> None:
        super().__init__()
        self.create_table_if_not_exists()
        self.create_scores_if_not_exists()

    def create_table_if_not_exists(self) -> None:
        # Create a table if not exists with:
        #     year: int
        #     correct: bool
        #     given_answer: int
        #     time_taken: float
        #     date: datetime
        with self.conn:
            self.conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.table_name} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    year INTEGER,
                    correct BOOLEAN,
                    given_answer INTEGER,
                    time_taken REAL,
                    date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self.conn.execute(
                f"CREATE INDEX IF NOT EXISTS "
                f"idx_{self.table_name}_date "
                f"ON {self.table_name} (date)"
            )

    def create_scores_if_not_exists(self) -> None:
        # Create a table if not exists with:
        #     n: integer (indexed)
        #     time: real (indexed so we can order by it)
        #     date: datetime (indexed so we can order by it)
        with self.conn:
            self.conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.best_scores_table} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    n INTEGER,
                    time REAL,
                    date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            self.conn.execute(
                f"CREATE INDEX IF NOT EXISTS "
                f"idx_{self.best_scores_table}_n_time "
                f"ON {self.best_scores_table} (n, time ASC)"
            )
            self.conn.execute(
                f"CREATE INDEX IF NOT EXISTS "
                f"idx_{self.best_scores_table}_date "
                f"ON {self.best_scores_table} (date)"
            )

    def record_result(
        self, year: int, correct: bool, given_answer: int, elapsed: float
    ):
        with self.conn:
            self.conn.execute(
                f"""
                INSERT INTO {self.table_name} (
                    year, correct, given_answer, time_taken
                ) VALUES (?, ?, ?, ?)
                """,
                (year, correct, given_answer, elapsed),
            )

    def record_perfect_run(self, n: int, time_taken: float) -> None:
        with self.conn:
            self.conn.execute(
                f"""
                INSERT INTO {self.best_scores_table} (n, time)
                VALUES (?, ?)
                """,
                (n, time_taken),
            )

    def get_best_runs(self, n: int, limit: int) -> list[PerfectRunTimes]:
        cursor = self.conn.execute(
            f"""
            SELECT n, time, date
            FROM {self.best_scores_table}
            WHERE n = ?
            ORDER BY time ASC, date ASC
            LIMIT ?
            """,
            (n, limit),
        )

        return [
            PerfectRunTimes(
                n=row[0],
                time_taken=row[1],
                date=datetime.fromisoformat(row[2]),
            ) for row in cursor.fetchall()
        ]

    def get_stats_for_period(
        self, period_days: int = 1, limit: int = 30
    ) -> list[StatsForPeriod]:
        if period_days < 1:
            raise ValueError("The time period must be a positive integer")
        if limit < 1:
            raise ValueError("The limit must be a positive integer")
        today = date.today()
        start_date = today - timedelta(days=(period_days * limit) - 1)
        cursor = self.conn.execute(
            f"""
            SELECT DATE(date, 'localtime'), correct, time_taken
            FROM {self.table_name}
            WHERE DATE(date, 'localtime') >= ?
            ORDER BY date ASC
            """,
            (start_date.isoformat(),),
        )
        period_stats: list[StatsForPeriod] = []
        for i in range(limit):
            period_stats.append(
                StatsForPeriod(
                    start_day=start_date + timedelta(days=i * period_days)
                )
            )
        for day_str, correct, time_taken in cursor.fetchall():
            row_date = datetime.fromisoformat(day_str).date()
            bucket = (row_date - start_date).days // period_days
            if not 0 <= bucket < limit:
                continue
            stats = period_stats[bucket]
            stats.correct += int(correct)
            stats.attempts += 1
            stats.total_time += time_taken

        return period_stats


def run_game(attempts: int) -> None:
    database = Database()
    start_time = time.time()
    score = 0

    mistakes: list[tuple[int, int]] = []

    for i in range(attempts):
        year = random.randint(1, 9999)

        ask_time = time.time()
        answer = get_single_int(f"{i + 1}: {year:04d} => ")
        elapsed = time.time() - ask_time
        correct_answer = offset_for_year(year)

        if answer == correct_answer:
            print("Correct")
            score += 1
        else:
            print(f"Incorrect: {correct_answer}")
            mistakes.append((year, answer))

        database.record_result(
            year, (answer == correct_answer), answer, elapsed
        )

    total_time = time.time() - start_time

    print(f"{score} / {attempts} in {total_time:.2f}s")
    if mistakes:
        print("These were the mistakes made:")
        for year, given_answer in mistakes:
            print(f"{year:04d} -/> {given_answer}")

    if attempts == score and attempts > 0:
        database.record_perfect_run(attempts, total_time)


def show_daily_stats():
    database = Database()
    stats = database.get_stats_for_period(period_days=1, limit=30)
    for entry in stats:
        if entry.attempts == 0:
            print(f"{entry.start_day}: -")
        else:
            percentage = f"{entry.percentage:.2f}%"
            ratio = f"({entry.correct}/{entry.attempts})"

            print(
                f"{entry.start_day}: {percentage:<7} "
                f"{ratio:<10} "
                f"Average time: {entry.avg_time:6.2f}s "
                f"Total time: {seconds_to_str_time(entry.total_time)}"
            )


def main():
    parser = argparse.ArgumentParser()

    default_runs = 100

    parser.add_argument(
        "-n",
        "--attempts",
        type=int,
        default=default_runs,
        help=f"Number of attempts to run (default: {default_runs})",
    )

    parser.add_argument(
        "-b",
        "--best",
        type=int,
        metavar="N",
        help="Show the top runs for N attempts",
    )

    parser.add_argument(
        "-s",
        "--stats",
        type=str.lower,
        choices=["daily"],
        help="Show stats",
    )

    args = parser.parse_args()
    if args.stats == "daily":
        show_daily_stats()
    else:
        run_game(args.attempts)


if __name__ == "__main__":
    main()
