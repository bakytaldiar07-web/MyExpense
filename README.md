# MyExpense

MyExpense is a small Windows desktop app for tracking personal expenses in Kazakhstani tenge. It is an educational project by **Bakyt Aldiyar**.

The application code is contained in a single file, `MyExpense.py`.

Repository: https://github.com/bakytaldiar07-web/MyExpense

## Stack

- Python 3.10 or newer with Tk support
- CustomTkinter for the desktop interface
- SQLite through Python's built-in `sqlite3` module

## Features

- Add, edit, and delete expenses with an amount, category, date, and optional note.
- Browse monthly expense history from newest to oldest. Deleting an expense requires confirmation.
- Set a budget for each month and see spending, the remaining budget, and the amount over budget.
- View spending totals and their shares by category.
- Switch between light and dark themes and turn animations on or off. Both preferences are saved.

## Install and run

Open PowerShell in the project folder and run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe MyExpense.py
```

If your Python installation uses `python` instead of the `py` launcher, use `python -m venv .venv` for the first step. After dependencies are installed, the app runs offline.

Choose a month from the menu. To change the year, type four digits and press Enter. The expense and budget forms slide in from the right. Press Escape or choose Cancel to close a form. Enter dates as `YYYY-MM-DD`. Amounts accept a period or comma as the decimal separator, for example `1500.50` or `1500,50`.

## Data and tests

Expenses, monthly budgets, and preferences are stored in `%LOCALAPPDATA%\MyExpense\myexpense.sqlite3`. SQLite creates the file on the first launch. The initial database is empty. Amounts are stored as integers in hundredths of a tenge.

Run the automated checks with:

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

The tests use temporary databases and cover exact money parsing, monthly history, budget updates, and persistence.

## Possible improvements

- Add custom expense categories.
- Compare spending across several months.
- Add a calendar picker for expense dates.

## Week 13 presentation

The project presentation covers the application purpose, implemented features, planned improvements, stored data and repository link.

A PowerPoint copy is included in the project submission package.
