#!/usr/bin/env python

import argparse
import itertools
import random
import time

from dataclasses import dataclass
from datetime import datetime


from common import BaseDB, get_single_int, seconds_to_str_time


@dataclass
class TableEntry:
    augend: int
    addend: int
    correct_count: int = 0
    total_count: int = 0
    correct_time_taken: float = 0.0
    total_time_taken: float = 0.0

    @property
    def avg_correct_time(self) -> float:
        if self.correct_count == 0:
            return float("NaN")
        else:
            return self.correct_time_taken / self.correct_count

    @property
    def accuracy(self) -> float:
        if self.total_count == 0:
            return float("NaN")
        else:
            return self.correct_count / self.total_count


@dataclass
class PerfectRunTimes:
    n: int
    time_taken: float
    date: datetime


class Database(BaseDB):
    table_name = "single_digit_pairs_addition"
    best_scores_table = "best_scores"

    def __init__(self) -> None:
        super().__init__()

        # Does our table exist? If not, create it.
        self.create_table_if_not_exists()
        self.create_scores_if_not_exists()

    def create_table_if_not_exists(self) -> None:
        # Create a table if not exists with:
        #     augend: int
        #     addend: int
        #     (augend & addend unique together)
        #     correct count: int
        #     total count: int
        #     correct_time_taken: float
        #     total_time_taken: float

        with self.conn:
            self.conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.table_name} (
                    augend INTEGER,
                    addend INTEGER,
                    correct_count INTEGER DEFAULT 0,
                    total_count INTEGER DEFAULT 0,
                    correct_time_taken REAL DEFAULT 0.0,
                    total_time_taken REAL DEFAULT 0.0,
                    PRIMARY KEY (augend, addend)
                )
                """
            )
            # Initialise it upon creation with:
            # all 100 augend, addend pairs 0-9 and all other values set to 0.

            pairs = list(itertools.product(range(10), repeat=2))
            self.conn.executemany(
                f"""
                INSERT OR IGNORE INTO {self.table_name} (augend, addend)
                VALUES (?, ?)
                """,
                pairs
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

    def store_correct_answer(
        self, value: int, addend: int, elapsed: float
    ) -> None:
        self._record_result(value, addend, elapsed, True)

    def store_incorrect_answer(
        self, value: int, addend: int, elapsed: float
    ) -> None:
        self._record_result(value, addend, elapsed, False)

    def _record_result(
        self,
        value: int,
        addend: int,
        elapsed: float,
        is_correct: bool,
    ) -> None:
        with self.conn:
            self.conn.execute(
                f"""
                UPDATE {self.table_name}
                SET correct_count = correct_count + ?,
                    total_count = total_count + 1,
                    correct_time_taken = correct_time_taken + ?,
                    total_time_taken = total_time_taken + ?
                WHERE augend = ? AND addend = ?
                """,
                (
                    1 if is_correct else 0,
                    elapsed if is_correct else 0.0,
                    elapsed,
                    value,
                    addend,
                ),
            )

    def get_all_entries(self) -> list[TableEntry]:
        cursor = self.conn.execute(
            f"""
            SELECT
                augend,
                addend,
                correct_count,
                total_count,
                correct_time_taken,
                total_time_taken
            FROM {self.table_name}
            """
        )
        return [TableEntry(*row) for row in cursor.fetchall()]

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


def run_game(
    attempts: int,
    restrict_to: list[tuple[int, int]] | None = None,
    end_on_mistake: bool = False,
) -> None:
    database = Database()
    start_time = time.time()
    score = 0

    save_stats = restrict_to is None

    mistakes: list[tuple[int, int, int]] = []

    for i in range(attempts):
        if restrict_to:
            value, addend = random.choice(restrict_to)
        else:
            value = random.randint(0, 9)
            addend = random.randint(0, 9)

        ask_time = time.time()
        answer = get_single_int(f"{i + 1}: {value} + {addend} => ")
        elapsed = time.time() - ask_time

        if answer == (value + addend) % 7:
            print("Correct")
            if save_stats:
                database.store_correct_answer(value, addend, elapsed)
            score += 1
        else:
            print(f"Incorrect: {(value + addend) % 7}")
            mistakes.append((value, addend, answer))
            if save_stats:
                database.store_incorrect_answer(value, addend, elapsed)
            if end_on_mistake:
                return

    total_time = time.time() - start_time
    print(f"{score} / {attempts} in {total_time:.2f}s")

    if mistakes:
        print("These were the mistakes made:")
        for value, addend, given_answer in mistakes:
            print(f"{value} + {addend} -/> {given_answer}")

    if save_stats and attempts == score and attempts > 0:
        database.record_perfect_run(attempts, total_time)


def practice_slowest(attempts: int, slowest_n: int = 20) -> None:
    database = Database()

    stats = [
        entry for entry in database.get_all_entries() if entry.total_count > 0
    ]
    if len(stats) < slowest_n:
        raise ValueError(
            f"Do not have enough stats to practice the slowest {slowest_n}"
        )

    stats.sort(key=lambda entry: entry.avg_correct_time, reverse=True)

    run_game(
        attempts=attempts,
        restrict_to=[
            (entry.augend, entry.addend) for entry in stats[:slowest_n]
        ],
        end_on_mistake=False,
    )


def show_stats(by_accuracy: bool = False) -> None:
    database = Database()

    stats = [
        entry for entry in database.get_all_entries() if entry.total_count > 0
    ]

    if by_accuracy:
        stats.sort(key=lambda entry: entry.accuracy, reverse=True)
    else:
        stats.sort(key=lambda entry: entry.avg_correct_time)

    total_time = int(sum(entry.total_time_taken for entry in stats))

    for index, entry in enumerate(stats):
        avg_correct_time = entry.avg_correct_time
        accuracy = entry.accuracy
        augend = entry.augend
        addend = entry.addend
        print(
            f"{index + 1}: {augend} + {addend} -- "
            f"{avg_correct_time:.2f}s ({accuracy*100:.2f}%)"
        )

    print()
    time_spent = seconds_to_str_time(total_time)
    print(f"Total time spent: {time_spent}")
    correct_count = sum(entry.correct_count for entry in stats)
    correct_time_taken = sum(entry.correct_time_taken for entry in stats)

    if correct_count > 0:
        avg_response = correct_time_taken / correct_count
        print(f"Average correct response: {avg_response:.2f}s")


def show_top(n: int, limit: int) -> None:
    if limit <= 0:
        raise ValueError("Must provide a positive limit")

    database = Database()

    runs = database.get_best_runs(n, limit)

    plural = "s" if n != 1 else ""
    if not runs:
        print(f"No times for {n} attempt{plural}")
    else:
        print(f"Best times for perfect runs with {n} attempt{plural}")

    for index, run in enumerate(runs):
        line = f"{index + 1}. {run.time_taken:.3f}s ({run.date})"
        print(line)


def main() -> None:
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
        "-s",
        "--stats",
        action="store_true",
        help="Display statistics and exit",
    )

    parser.add_argument(
        "-a",
        "--accuracy",
        action="store_true",
        help="Display statistics in order of accuracy and exit",
    )

    parser.add_argument(
        "--slowest",
        action="store_true",
        help="Practice on the 20 slowest items",
    )

    parser.add_argument(
        "-t",
        "--top",
        type=int,
        default=None,
        help="Display top N fastest perfect runs for the given -n"
    )

    args = parser.parse_args()

    if args.stats:
        show_stats(by_accuracy=args.accuracy)
    elif args.top is not None:
        show_top(args.top, args.attempts)
    else:
        if args.slowest:
            practice_slowest(args.attempts)
        else:
            run_game(args.attempts, end_on_mistake=True)


if __name__ == "__main__":
    main()
