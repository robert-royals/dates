#!/usr/bin/env python

import argparse
import random
import time
from dataclasses import dataclass

from common import BaseDB, get_single_int


@dataclass
class TableEntry:
    value: int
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


class Database(BaseDB):
    table_name = "single_digit_copy"

    def __init__(self) -> None:
        super().__init__()
        self.create_table_if_not_exists()

    def create_table_if_not_exists(self) -> None:
        # Create a table if not exists with:
        #     value: int (unique)
        #     correct count: int
        #     total count: int
        #     correct_time_taken: float
        #     total_time_taken: float

        with self.conn:
            self.conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.table_name} (
                    value INTEGER,
                    correct_count INTEGER DEFAULT 0,
                    total_count INTEGER DEFAULT 0,
                    correct_time_taken REAL DEFAULT 0.0,
                    total_time_taken REAL DEFAULT 0.0,
                    PRIMARY KEY (value)
                )
                """
            )

            # Initialise it upon creation
            # all 7 values

            self.conn.executemany(
                f"""
                INSERT OR IGNORE INTO {self.table_name} (value) VALUES (?)
                """,
                list((i,) for i in range(7))
            )

    def store_correct_answer(self, value: int, elapsed: float) -> None:
        self._record_result(value, elapsed, True)

    def store_incorrect_answer(self, value: int, elapsed: float) -> None:
        self._record_result(value, elapsed, False)

    def _record_result(
        self,
        value: int,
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
                WHERE value = ?
                """,
                (
                    1 if is_correct else 0,
                    elapsed if is_correct else 0.0,
                    elapsed,
                    value,
                ),
            )

    def get_all_entries(self) -> list[TableEntry]:
        cursor = self.conn.execute(
            f"""
            SELECT
                value,
                correct_count,
                total_count,
                correct_time_taken,
                total_time_taken
            FROM {self.table_name}
            """
        )
        return [TableEntry(*row) for row in cursor.fetchall()]


def run_game(attempts: int) -> None:
    database = Database()
    start_time = time.time()
    score = 0

    mistakes: list[tuple[int, int]] = []

    for i in range(attempts):
        value = random.randint(0, 6)

        ask_time = time.time()
        answer = get_single_int(f"{i + 1}: {value} => ")
        elapsed = time.time() - ask_time

        if answer == value:
            print("Correct")
            database.store_correct_answer(value, elapsed)
            score += 1
        else:
            print(f"Incorrect: {value}")
            mistakes.append((value, answer))
            database.store_incorrect_answer(value, elapsed)

    total_time = time.time() - start_time

    print(f"{score} / {attempts} in {total_time:.2f}s")
    if mistakes:
        print("These were the mistakes made:")
        for value, given_answer in mistakes:
            print(f"{value} -/> {given_answer}")


def show_stats() -> None:
    database = Database()

    stats = [
        entry for entry in database.get_all_entries() if entry.total_count > 0
    ]

    total_time = int(sum(entry.total_time_taken for entry in stats))

    for index, entry in enumerate(stats):
        avg_correct_time = entry.avg_correct_time
        accuracy = entry.accuracy
        value = entry.value
        print(f"{value} -- {avg_correct_time:.2f}s ({accuracy*100:.2f}%)")

    print()
    seconds = total_time % 60
    minutes = (total_time // 60) % 60
    hours = total_time // 3600

    time_spent = f"{seconds}s"
    if minutes > 0 or hours > 0:
        time_spent = f"{minutes}m {time_spent}"
    if hours > 0:
        time_spent = f"{hours}h {time_spent}"
    print(f"Total time spent: {time_spent}")
    correct_count = sum(entry.correct_count for entry in stats)
    correct_time_taken = sum(entry.correct_time_taken for entry in stats)

    if correct_count > 0:
        avg_response = correct_time_taken / correct_count
        print(f"Average correct response: {avg_response:.2f}s")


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

    args = parser.parse_args()

    if args.stats:
        show_stats()
    else:
        run_game(args.attempts)


if __name__ == "__main__":
    main()
