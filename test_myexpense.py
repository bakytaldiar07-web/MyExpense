"""Run with python -m unittest -v. Uses databases in temporary directories."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from MyExpense import Database
from MyExpense import MAX_MINOR, format_amount, parse_amount, percentage


class MoneyTests(unittest.TestCase):
    def test_exact_amounts_and_display(self):
        self.assertEqual(parse_amount(" 1500,50 "), 150050)
        self.assertEqual(parse_amount("0.01") + parse_amount("0,02"), 3)
        self.assertEqual(parse_amount("7"), 700)
        self.assertEqual(parse_amount(",50"), 50)
        self.assertEqual(parse_amount("92233720368547758.07"), MAX_MINOR)
        self.assertEqual(format_amount(-150050), "−1,500.50 ₸")

    def test_invalid_amounts(self):
        for value in ("", "0", "0,00", "-1", "1.234", "1,2.3", "2e3", "NaN",
                      "1 000", "92233720368547758.08"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_amount(value)

    def test_budget_and_share_percentages(self):
        self.assertEqual(percentage(0, 0), 0)
        self.assertEqual(percentage(1, 3), 33)
        self.assertEqual(percentage(2, 3), 67)
        self.assertEqual(percentage(150050, 100000), 150)
        self.assertEqual(format_amount(100000 - 150050), "−500.50 ₸")


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "data" / "test.sqlite3"
        self.db = self.open_database()

    def open_database(self):
        db = Database(self.path)
        self.addCleanup(db.close)
        return db

    def test_empty_month_and_defaults(self):
        self.assertEqual(self.db.expenses_for_month("2026-12"), [])
        self.assertIsNone(self.db.budget_for_month("2026-12"))
        self.assertEqual(self.db.get_setting("theme", "Dark"), "Dark")
        self.assertEqual(self.db.get_setting("animations", "on"), "on")

    def test_history_order_and_month_changes(self):
        older = self.db.add_expense(150050, "Food", "2026-12-01", "O'Brien's lunch")
        first = self.db.add_expense(500, "Transport", "2026-12-31", "")
        latest = self.db.add_expense(200, "Other", "2026-12-31", "")
        self.db.add_expense(5000, "Food", "2027-01-01", "")
        december = self.db.expenses_for_month("2026-12")
        self.assertEqual([row["id"] for row in december], [latest, first, older])
        self.assertEqual(sum(row["amount_minor"] for row in december), 150750)
        self.assertEqual(december[-1]["note"], "O'Brien's lunch")

        self.db.update_expense(older, 199, "Education", "2027-01-02", "Book")
        january = self.db.expenses_for_month("2027-01")
        self.assertEqual(tuple(january[0]), (older, 199, "Education", "2027-01-02", "Book"))
        self.assertEqual(len(self.db.expenses_for_month("2026-12")), 2)
        self.db.delete_expense(older)
        self.assertEqual(len(self.db.expenses_for_month("2027-01")), 1)

    def test_reopen_preserves_expenses_budgets_and_preferences(self):
        self.db.add_expense(150050, "Food", "2026-12-01", "")
        self.db.set_budget("2026-12", 200000)
        self.db.set_budget("2026-12", 100000)
        self.db.set_budget("2027-01", 250000)
        self.db.set_setting("theme", "Light")
        self.db.set_setting("animations", "off")
        self.db.close()

        reopened = self.open_database()
        expenses = reopened.expenses_for_month("2026-12")
        self.assertEqual(len(expenses), 1)
        remaining = reopened.budget_for_month("2026-12") - expenses[0]["amount_minor"]
        self.assertEqual(remaining, -50050)
        self.assertEqual(reopened.budget_for_month("2027-01"), 250000)
        self.assertEqual(reopened.get_setting("theme", "Dark"), "Light")
        self.assertEqual(reopened.get_setting("animations", "on"), "off")

    def test_database_rejects_nonpositive_amounts(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.add_expense(0, "Food", "2026-12-01", "")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.set_budget("2026-12", -100)
        self.assertEqual(self.db.expenses_for_month("2026-12"), [])
        self.assertIsNone(self.db.budget_for_month("2026-12"))


if __name__ == "__main__":
    unittest.main()
