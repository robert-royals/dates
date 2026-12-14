import sqlite3


def get_single_int(display_text: str) -> int:
    while True:
        try:
            value = input(display_text)
            if len(value) != 1:
                print("Please enter a single digit.")
                continue
            return int(value)
        except ValueError:
            print("Please enter an integer value.")


class BaseDB:
    db_name = "scores.db"
    conn: sqlite3.Connection

    def __init__(self) -> None:
        """
        Load an sqlite3 database containing our times
        """
        self.conn = sqlite3.connect(self.db_name)


def seconds_to_str_time(total_seconds: float) -> None:
    total_seconds = int(total_seconds)
    sign = "-" if total_seconds < 0 else ""

    seconds = total_seconds % 60
    minutes = (total_seconds // 60) % 60
    hours = total_seconds // 3600

    time_str = f"{seconds}s"
    if minutes > 0 or hours > 0:
        time_str = f"{minutes}m {time_str}"
    if hours > 0:
        time_str = f"{hours}h {time_str}"

    return time_str


