#!/usr/bin/env python

from datetime import date, timedelta
import random


def main() -> None:
    current_day = date.today()
    days_to_test = []
    months_to_test = [-1, 0, 1]

    turns = 20

    current_year = current_day.year
    current_month = current_day.month

    for month_offset in months_to_test:
        new_month = current_month + month_offset
        new_year = current_year
        while new_month < 1:
            new_month += 12
            new_year -= 1
        while new_month > 12:
            new_month -= 12
            new_year += 1
        date_to_add = date(new_year, new_month, 1)
        while date_to_add.month == new_month:
            days_to_test.append(date_to_add)
            date_to_add += timedelta(days=1)

    last_date: date | None = None

    for i in range(turns):
        while (next_date := random.choice(days_to_test)) == last_date:
            pass
        answer = int(input(f"{i+1}. {next_date}: "))
        last_date = next_date
        weekday = next_date.strftime("%A")
        weekday_num = (next_date.weekday() + 2) % 7

        if answer % 7 == weekday_num:
            print(f"Correct: {weekday}")
        else:
            print(f"Incorrect: {weekday}")


if __name__ == "__main__":
    main()
