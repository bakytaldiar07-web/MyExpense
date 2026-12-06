"""MyExpense: a single-file personal expense tracker for Windows.

Run: python MyExpense.py
Requires: customtkinter==5.2.2 and Python 3.10+ with Tk.
"""


# THEME
import customtkinter as ctk
BACKGROUND = ('#F1F6F2', '#141917')
SIDEBAR = ('#E7EFE9', '#181E1B')
CARD = ('#FFFFFF', '#1D2420')
SURFACE = ('#E9F1EB', '#27312B')
BORDER = ('#CAD8CE', '#37443B')
ACCENT = ('#B4E4C6', '#B4E4C6')
ACCENT_HOVER = ('#9BD8B2', '#99D5AF')
ON_ACCENT = ('#203C2C', '#203C2C')
TEXT = ('#203329', '#EDF4EF')
MUTED = ('#4C6255', '#A4B4AA')
HOVER = ('#D8E7DC', '#34443A')
ERROR = ('#A42E2E', '#FFAAA0')
METER = ('#357950', '#B4E4C6')

def font(size=14, weight='normal'):
    return ctk.CTkFont(family='Segoe UI', size=size, weight=weight)


# MONEY
import re
from decimal import Decimal
MAX_MINOR = 2 ** 63 - 1

def parse_amount(value):
    value = value.strip().replace(',', '.')
    if not re.fullmatch('(?:[0-9]+(?:\\.[0-9]{0,2})?|\\.[0-9]{1,2})', value):
        raise ValueError('Use digits and up to two decimal places.')
    amount = Decimal(value)
    if amount <= 0:
        raise ValueError('Enter an amount greater than zero.')
    if amount > Decimal(MAX_MINOR) / 100:
        raise ValueError('This amount is too large.')
    return int(amount * 100)

def format_amount(amount_minor):
    whole, fraction = divmod(abs(amount_minor), 100)
    sign = '−' if amount_minor < 0 else ''
    return f'{sign}{whole:,}.{fraction:02d} ₸'

def percentage(part, total):
    return (part * 100 + total // 2) // total if total else 0


# DATABASE
import os
import sqlite3
from pathlib import Path

def user_database_path():
    local_data = os.environ.get('LOCALAPPDATA')
    base = Path(local_data) if local_data else Path.home() / 'AppData' / 'Local'
    return base / 'MyExpense' / 'myexpense.sqlite3'

class Database:

    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        try:
            self.connection.executescript("\n                CREATE TABLE IF NOT EXISTS expenses (\n                    id INTEGER PRIMARY KEY,\n                    amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),\n                    category TEXT NOT NULL,\n                    expense_date TEXT NOT NULL,\n                    note TEXT NOT NULL DEFAULT ''\n                );\n                CREATE INDEX IF NOT EXISTS expenses_by_date ON expenses(expense_date);\n                CREATE TABLE IF NOT EXISTS monthly_budgets (\n                    month TEXT PRIMARY KEY NOT NULL,\n                    amount_minor INTEGER NOT NULL CHECK (amount_minor > 0)\n                );\n                CREATE TABLE IF NOT EXISTS settings (\n                    name TEXT PRIMARY KEY NOT NULL,\n                    value TEXT NOT NULL\n                );\n            ")
        except sqlite3.Error:
            self.close()
            raise

    def expenses_for_month(self, month):
        return self.connection.execute('\n            SELECT id, amount_minor, category, expense_date, note\n            FROM expenses\n            WHERE expense_date BETWEEN ? AND ?\n            ORDER BY expense_date DESC, id DESC\n        ', (f'{month}-01', f'{month}-31')).fetchall()

    def add_expense(self, amount_minor, category, expense_date, note):
        with self.connection:
            cursor = self.connection.execute('\n                INSERT INTO expenses (amount_minor, category, expense_date, note)\n                VALUES (?, ?, ?, ?)\n            ', (amount_minor, category, expense_date, note))
        return cursor.lastrowid

    def update_expense(self, expense_id, amount_minor, category, expense_date, note):
        with self.connection:
            self.connection.execute('\n                UPDATE expenses SET amount_minor = ?, category = ?, expense_date = ?, note = ?\n                WHERE id = ?\n            ', (amount_minor, category, expense_date, note, expense_id))

    def delete_expense(self, expense_id):
        with self.connection:
            self.connection.execute('DELETE FROM expenses WHERE id = ?', (expense_id,))

    def budget_for_month(self, month):
        row = self.connection.execute('SELECT amount_minor FROM monthly_budgets WHERE month = ?', (month,)).fetchone()
        return row['amount_minor'] if row else None

    def set_budget(self, month, amount_minor):
        with self.connection:
            self.connection.execute('\n                INSERT INTO monthly_budgets (month, amount_minor) VALUES (?, ?)\n                ON CONFLICT (month) DO UPDATE SET amount_minor = excluded.amount_minor\n            ', (month, amount_minor))

    def get_setting(self, name, default):
        row = self.connection.execute('SELECT value FROM settings WHERE name = ?', (name,)).fetchone()
        return row['value'] if row else default

    def set_setting(self, name, value):
        with self.connection:
            self.connection.execute('\n                INSERT INTO settings (name, value) VALUES (?, ?)\n                ON CONFLICT (name) DO UPDATE SET value = excluded.value\n            ', (name, value))

    def close(self):
        self.connection.close()


# ANIMATIONS
from time import perf_counter
from tkinter import Misc
import customtkinter as ctk

class Tween:

    def __init__(self, widget, enabled):
        self.widget = widget
        self.enabled = enabled
        self.pending = None
        self.finish = None
        Misc.bind(widget, '<Destroy>', self._on_destroy, add='+')

    def _on_destroy(self, event):
        if event.widget is self.widget:
            self.cancel()

    def cancel(self):
        if self.pending is not None:
            self.widget.after_cancel(self.pending)
            self.pending = None
        self.finish = None

    def snap(self):
        finish = self.finish
        self.cancel()
        if finish:
            finish()

    def start(self, duration_ms, draw, done=None):
        self.cancel()

        def finish():
            draw(1)
            if done:
                done()
        if not self.enabled():
            finish()
            return
        start_time = perf_counter()
        self.finish = finish

        def tick():
            self.pending = None
            elapsed_ms = (perf_counter() - start_time) * 1000
            progress = min(1, elapsed_ms / duration_ms)
            if progress == 1:
                self.snap()
                return
            draw(progress * progress * (3 - 2 * progress))
            self.pending = self.widget.after(15, tick)
        tick()

def blend(start, end, progress):
    return '#' + ''.join((f'{round(int(start[i:i + 2], 16) * (1 - progress) + int(end[i:i + 2], 16) * progress):02x}' for i in (1, 3, 5)))

class SmoothButton(ctk.CTkButton):

    def __init__(self, parent, enabled, *, palette, **kwargs):
        self.normal, self.highlight = palette
        self.hover_amount = 0
        super().__init__(parent, fg_color=self.normal, hover=False, **kwargs)
        self.tween = Tween(self, enabled)
        self.bind('<Enter>', lambda event: self._animate_hover(1), add='+')
        self.bind('<Leave>', lambda event: self._animate_hover(0), add='+')

    def _animate_hover(self, target):
        start = self.hover_amount

        def draw(progress):
            self.hover_amount = start + (target - start) * progress
            self._draw_hover()
        self.tween.start(140, draw)

    def _draw_hover(self):
        self.configure(fg_color=tuple((blend(normal, highlight, self.hover_amount) for normal, highlight in zip(self.normal, self.highlight))))

    def set_normal_color(self, color):
        if color != self.normal:
            self.normal = color
            self._draw_hover()

    def _clicked(self, event=None):
        self.invoke()


# FORMS
import re
from datetime import date
import customtkinter as ctk
from customtkinter.windows.widgets.scaling.scaling_base_class import CTkScalingBaseClass
CATEGORIES = ['Food', 'Transport', 'Entertainment', 'Education', 'Subscriptions', 'Other']

def parse_date(value):
    value = value.strip()
    if not re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        raise ValueError('Use the format YYYY-MM-DD.')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValueError('Enter a valid calendar date.') from None

def amount_input(amount_minor):
    whole, fraction = divmod(amount_minor, 100)
    return f'{whole}.{fraction:02d}'

class OptionMenu(ctk.CTkOptionMenu):

    def destroy(self):
        CTkScalingBaseClass.destroy(self._dropdown_menu)
        super().destroy()

def option_menu(parent, values, **kwargs):
    return OptionMenu(parent, values=values, font=font(), dropdown_font=font(), fg_color=SURFACE, button_color=SURFACE, button_hover_color=HOVER, text_color=TEXT, dropdown_fg_color=CARD, dropdown_text_color=TEXT, dropdown_hover_color=HOVER, corner_radius=12, height=36, **kwargs)

def text_input(parent, **kwargs):
    return ctk.CTkEntry(parent, fg_color=SURFACE, border_color=BORDER, text_color=TEXT, placeholder_text_color=MUTED, font=font(), corner_radius=12, height=36, **kwargs)

class Form(ctk.CTkFrame):

    def __init__(self, parent, title, button, on_cancel, on_save, save_label):
        super().__init__(parent, fg_color=CARD, corner_radius=16, border_width=1, border_color=BORDER)
        for column in range(2):
            self.grid_columnconfigure(column, weight=1, uniform='fields')
        ctk.CTkLabel(self, text=title, font=font(19, 'bold'), text_color=TEXT).grid(row=0, column=0, columnspan=2, sticky='w', padx=16, pady=(12, 5))
        actions = ctk.CTkFrame(self, fg_color='transparent')
        actions.grid(row=3, column=0, columnspan=2, sticky='e', padx=16, pady=(6, 12))
        button(actions, 'Cancel', on_cancel, width=82).grid(row=0, column=0, padx=(0, 8))
        button(actions, save_label, on_save, primary=True, width=120).grid(row=0, column=1)

    def field(self, row, column, label, hint='', choices=None):
        frame = ctk.CTkFrame(self, fg_color='transparent')
        frame.grid(row=row, column=column, sticky='new', padx=16)
        frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frame, text=label, font=font(13), text_color=TEXT, anchor='w', height=22).grid(row=0, column=0, sticky='ew')
        widget = option_menu(frame, choices) if choices else text_input(frame, placeholder_text=hint)
        widget.grid(row=1, column=0, sticky='ew')
        error = ctk.CTkLabel(frame, text='', font=font(12), text_color=ERROR, height=20, anchor='w')
        error.grid(row=2, column=0, sticky='ew')
        return (widget, error)

def read_field(entry, error, parser):
    try:
        value = parser(entry.get())
    except ValueError as exc:
        error.configure(text=str(exc))
        return None
    error.configure(text='')
    return value

class ExpenseForm(Form):

    def __init__(self, parent, button, on_cancel, callback, default_date, expense=None):
        title = 'Edit expense' if expense else 'Add expense'
        super().__init__(parent, title, button, on_cancel, self.save, 'Save expense')
        self.callback = callback
        self.expense_id = expense['id'] if expense else None
        self.amount, self.amount_error = self.field(1, 0, 'Amount (₸)', '0.00')
        self.category, _ = self.field(1, 1, 'Category', choices=CATEGORIES)
        self.date, self.date_error = self.field(2, 0, 'Date (YYYY-MM-DD)')
        self.note, _ = self.field(2, 1, 'Note (optional)')
        self.date.insert(0, expense['expense_date'] if expense else default_date)
        if expense:
            self.amount.insert(0, amount_input(expense['amount_minor']))
            self.category.set(expense['category'])
            self.note.insert(0, expense['note'])
        for entry in (self.amount, self.date, self.note):
            entry.bind('<Return>', lambda event: self.save())

    def save(self):
        amount = read_field(self.amount, self.amount_error, parse_amount)
        expense_date = read_field(self.date, self.date_error, parse_date)
        if amount is None or expense_date is None:
            (self.amount if amount is None else self.date).focus_set()
            return
        self.callback(self.expense_id, amount, self.category.get(), expense_date, self.note.get().strip())

class BudgetForm(Form):

    def __init__(self, parent, button, on_cancel, callback, month_label, budget):
        super().__init__(parent, f'Monthly budget · {month_label}', button, on_cancel, self.save, 'Save budget')
        self.callback = callback
        self.amount, self.amount_error = self.field(1, 0, 'Budget (₸)', '0.00')
        if budget is not None:
            self.amount.insert(0, amount_input(budget))
        self.amount.bind('<Return>', lambda event: self.save())

    def save(self):
        amount = read_field(self.amount, self.amount_error, parse_amount)
        if amount is None:
            self.amount.focus_set()
            return
        self.callback(amount)


# APP
from datetime import date
from sqlite3 import Error as DatabaseError
from tkinter import Misc, StringVar, messagebox
from weakref import WeakSet
import customtkinter as ctk
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')
SECTIONS = ('Overview', 'Expenses', 'Statistics')
EDITOR_WIDTH = 500
EDITOR_MARGIN = 12

class App(ctk.CTk):
    _deactivate_windows_window_header_manipulation = True

    def __init__(self, database):
        self.database = database
        appearance = database.get_setting('theme', 'Dark')
        ctk.set_appearance_mode(appearance)
        super().__init__(fg_color=BACKGROUND)
        self.title('MyExpense')
        self.geometry('1100x720')
        self.minsize(760, 530)
        today = date.today()
        self.month = today.isoformat()[:7]
        self.section = 'Overview'
        self.animations_enabled = database.get_setting('animations', 'on') == 'on'
        self.button_tweens = WeakSet()
        self.budget_tween = None
        self.budget_fill = 0
        self.form = None
        self.form_state = None
        self.form_reveal = 0
        self.page = None
        self.history_rows = {}
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.build_sidebar(appearance)
        self.main = ctk.CTkFrame(self, fg_color='transparent')
        self.main.grid(row=0, column=1, sticky='nsew', padx=(20, 18), pady=(18, 12))
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(1, weight=1)
        self.build_header(today)
        self.content = ctk.CTkFrame(self.main, fg_color='transparent')
        self.content.grid(row=1, column=0, sticky='nsew')
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)
        Misc.bind(self.content, '<Configure>', lambda event: self.position_form(), add='+')
        self.form_tween = Tween(self.content, self.motion_on)
        self.bind('<Escape>', lambda event: self.close_form(), add='+')
        self.scroll_area = ctk.CTkScrollableFrame(self.content, fg_color=BACKGROUND, corner_radius=0, scrollbar_button_color=BORDER, scrollbar_button_hover_color=HOVER)
        self.scroll_area.grid(row=0, column=0, sticky='nsew')
        self.scroll_area.grid_columnconfigure(0, weight=1)
        self.render_page()

    def motion_on(self):
        return self.animations_enabled

    def label(self, parent, text, size=14, *, muted=False, bold=False, color=None, **kwargs):
        return ctk.CTkLabel(parent, text=text, font=font(size, 'bold' if bold else 'normal'), text_color=color or (MUTED if muted else TEXT), **kwargs)

    def button(self, parent, text, command, *, primary=False, width=92, colors=None, height=35, **kwargs):
        palette = colors or ((ACCENT, ACCENT_HOVER) if primary else (SURFACE, HOVER))
        button = SmoothButton(parent, self.motion_on, palette=palette, text=text, command=command, text_color=ON_ACCENT if primary else TEXT, width=width, height=height, corner_radius=12, font=font(13, 'bold'), **kwargs)
        self.button_tweens.add(button.tween)
        return button

    def build_sidebar(self, appearance):
        sidebar = ctk.CTkFrame(self, fg_color=SIDEBAR, corner_radius=0, width=158)
        sidebar.grid(row=0, column=0, sticky='nsew')
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(4, weight=1)
        self.label(sidebar, 'MyExpense', 21, bold=True).grid(row=0, column=0, sticky='w', padx=16, pady=(24, 24))
        self.nav_buttons = {}
        for index, name in enumerate(SECTIONS, start=1):
            button = self.button(sidebar, f'  {name}', lambda section=name: self.navigate(section), anchor='w', width=100, height=39, colors=(SIDEBAR, HOVER))
            button.grid(row=index, column=0, sticky='ew', padx=12, pady=3)
            self.nav_buttons[name] = button
        self.label(sidebar, 'Appearance', 12, muted=True, bold=True).grid(row=5, column=0, sticky='w', padx=16, pady=(0, 6))
        self.theme_menu = option_menu(sidebar, ['Dark', 'Light'], width=100, command=self.change_theme)
        self.theme_menu.set(appearance)
        self.theme_menu.grid(row=6, column=0, sticky='ew', padx=12, pady=(0, 12))
        self.motion_switch = ctk.CTkSwitch(sidebar, text='Animations', font=font(13), text_color=TEXT, fg_color=BORDER, progress_color=METER, button_color=CARD, button_hover_color=ACCENT, command=self.change_motion)
        if self.motion_on():
            self.motion_switch.select()
        self.motion_switch.grid(row=7, column=0, sticky='w', padx=16, pady=(0, 22))

    def build_header(self, today):
        header = ctk.CTkFrame(self.main, fg_color='transparent')
        header.grid(row=0, column=0, sticky='ew', pady=(0, 4))
        header.grid_columnconfigure(0, weight=1)
        self.heading = self.label(header, self.section, 28, bold=True)
        self.heading.grid(row=0, column=0, sticky='w')
        self.month_menu = option_menu(header, list(MONTHS), width=126, command=self.change_month)
        self.month_menu.set(MONTHS[today.month - 1])
        self.month_menu.grid(row=0, column=1, padx=(8, 8))
        self.year = StringVar(self, f'{today.year:04d}')
        self.year_entry = text_input(header, textvariable=self.year, width=64, justify='center')
        self.year_entry.grid(row=0, column=2)
        self.year_entry.bind('<Return>', lambda event: self.change_month())
        self.year_error = self.label(header, '', 12, color=ERROR, height=16)
        self.year_error.grid(row=1, column=1, columnspan=2, sticky='e')
        self.button(header, 'Add expense', self.open_expense, primary=True, width=116, height=36).grid(row=0, column=3, padx=(10, 0))

    def change_theme(self, appearance):
        self.database.set_setting('theme', appearance)
        ctk.set_appearance_mode(appearance)

    def change_motion(self):
        self.animations_enabled = bool(self.motion_switch.get())
        self.database.set_setting('animations', 'on' if self.motion_on() else 'off')
        if not self.motion_on():
            self.form_tween.snap()
            if self.budget_tween:
                self.budget_tween.snap()
            for tween in list(self.button_tweens):
                tween.snap()

    def change_month(self, _selection=None):
        year = self.year.get().strip()
        if len(year) != 4 or not year.isascii() or (not year.isdecimal()) or (year == '0000'):
            self.year_error.configure(text='Enter a four-digit year.')
            self.month_menu.set(MONTHS[int(self.month[5:]) - 1])
            return
        month_index = MONTHS.index(self.month_menu.get()) + 1
        self.select_month(f'{year}-{month_index:02d}')

    def select_month(self, month):
        self.year.set(month[:4])
        self.month_menu.set(MONTHS[int(month[5:]) - 1])
        self.year_error.configure(text='')
        if self.month != month:
            if self.form_state == 'budget':
                self.close_form()
            self.month = month
            self.render_page(reset_scroll=True)

    def navigate(self, section):
        if section != self.section:
            self.section = section
            self.close_form()
            self.render_page(reset_scroll=True)

    def open_expense(self, expense=None):
        key = ('expense', expense['id'] if expense else None)
        if self.form_state == key:
            self.focus_form()
            return
        today = date.today().isoformat()
        default_date = today if today.startswith(self.month) else f'{self.month}-01'
        self.replace_form(ExpenseForm, key, self.save_expense, default_date, expense)

    def open_budget(self):
        if self.form_state == 'budget':
            self.focus_form()
            return
        month = self.month
        label = f'{MONTHS[int(month[5:]) - 1]} {month[:4]}'
        self.replace_form(BudgetForm, 'budget', lambda amount: self.save_budget(month, amount), label, self.database.budget_for_month(month))

    def replace_form(self, form_type, state, callback, *args):
        if self.form:
            self.form.destroy()
        self.form_state = state
        self.form = form_type(self.content, self.button, self.close_form, callback, *args)
        self.form.lift()
        self.animate_form(1, self.focus_form)

    def position_form(self):
        if self.form is None:
            return
        available = self.form._reverse_widget_scaling(self.content.winfo_width())
        width = min(EDITOR_WIDTH, max(1, available - 2 * EDITOR_MARGIN))
        offset = (width + EDITOR_MARGIN) * (1 - self.form_reveal) - EDITOR_MARGIN
        self.form.place(relx=1, x=offset, y=0, anchor='ne', relwidth=min(1, width / available))

    def focus_form(self):
        if self.form_reveal == 1:
            self.form.amount.focus_set()

    def animate_form(self, target, done):
        start = self.form_reveal
        if start == target:
            self.form_tween.cancel()
            self.position_form()
            done()
            return

        def draw(progress):
            self.form_reveal = start + (target - start) * progress
            self.position_form()
        self.form_tween.start(200, draw, done)

    def close_form(self):
        if self.form_state is None:
            return
        self.form_state = None

        def hide():
            self.form.destroy()
            self.form = None
        self.heading.focus_set()
        self.animate_form(0, hide)

    def save_expense(self, expense_id, amount, category, expense_date, note):
        if not isinstance(self.form_state, tuple) or self.form_state != ('expense', expense_id):
            return
        try:
            if expense_id is None:
                self.database.add_expense(amount, category, expense_date, note)
            else:
                self.database.update_expense(expense_id, amount, category, expense_date, note)
        except DatabaseError as exc:
            self.storage_error(exc)
            return
        self.close_form()
        if self.month == expense_date[:7]:
            self.render_page()
        else:
            self.select_month(expense_date[:7])

    def save_budget(self, month, amount):
        if self.form_state != 'budget' or month != self.month:
            return
        try:
            self.database.set_budget(month, amount)
        except DatabaseError as exc:
            self.storage_error(exc)
            return
        self.close_form()
        self.render_page()

    def delete_expense(self, expense):
        details = f"{expense['category']} · {format_amount(expense['amount_minor'])}"
        if not messagebox.askyesno('Delete expense?', f'Delete this expense?\n\n{details}', icon='warning', default='no', parent=self):
            return
        try:
            self.database.delete_expense(expense['id'])
        except DatabaseError as exc:
            self.storage_error(exc)
            return
        if self.form_state == ('expense', expense['id']):
            self.close_form()
        self.render_page()

    def storage_error(self, error):
        messagebox.showerror('MyExpense', f'Could not save the change.\n\n{error}', parent=self)

    def render_page(self, *, reset_scroll=False):
        expenses = self.database.expenses_for_month(self.month)
        if self.section == 'Expenses' and (not reset_scroll) and expenses and self.history_rows:
            self.render_expenses(expenses)
            return
        self.heading.configure(text=self.section)
        for name, button in self.nav_buttons.items():
            button.set_normal_color(SURFACE if name == self.section else SIDEBAR)
        if self.page:
            self.page.destroy()
        self.history_rows.clear()
        self.budget_tween = None
        if self.section != 'Overview':
            self.budget_fill = 0
        self.page = ctk.CTkFrame(self.scroll_area, fg_color='transparent')
        self.page.grid(row=0, column=0, sticky='ew')
        self.page.grid_columnconfigure(0, weight=1)
        if reset_scroll:
            self.scroll_area._parent_canvas.yview_moveto(0)
        if self.section == 'Overview':
            self.render_overview(expenses)
        elif self.section == 'Expenses':
            self.render_expenses(expenses)
        else:
            self.render_statistics(expenses)

    def card(self, parent, row, *, pady=(0, 10)):
        card = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=16)
        card.grid(row=row, column=0, sticky='ew', pady=pady)
        card.grid_columnconfigure(0, weight=1)
        return card

    def render_overview(self, expenses):
        parent = self.page
        total = sum((expense['amount_minor'] for expense in expenses))
        budget = self.database.budget_for_month(self.month)
        remaining = budget - total if budget is not None else None
        cards = ctk.CTkFrame(parent, fg_color='transparent')
        cards.grid(row=0, column=0, sticky='ew')
        values = (('Spent this month', format_amount(total), False), ('Monthly budget', 'Budget not set' if budget is None else format_amount(budget), False), ('Remaining budget', 'Budget not set' if remaining is None else format_amount(remaining), remaining is not None and remaining < 0))
        for column, (title, value, over_budget) in enumerate(values):
            cards.grid_columnconfigure(column, weight=1, uniform='totals')
            frame = ctk.CTkFrame(cards, fg_color=CARD, corner_radius=16)
            frame.grid(row=0, column=column, sticky='nsew', padx=(0, 10 if column < 2 else 0))
            frame.grid_columnconfigure(0, weight=1)
            self.label(frame, title, 13, muted=True).grid(row=0, column=0, sticky='w', padx=14, pady=(12, 1))
            size = 24 if len(value) < 16 else 16
            amount = self.label(frame, value, size, bold=True, anchor='w', justify='left', color=ERROR if over_budget else None, width=1)
            amount.grid(row=1, column=0, sticky='ew', padx=14, pady=(0, 13))
            self.wrap_to_width(amount)
        panel = self.card(parent, 1, pady=(10, 12))
        self.label(panel, 'Budget usage', 17, bold=True).grid(row=0, column=0, sticky='w', padx=16, pady=(12, 0))
        self.button(panel, 'Set budget' if budget is None else 'Edit budget', self.open_budget, width=100).grid(row=0, column=1, sticky='e', padx=16, pady=(10, 0))
        bar = self.progress_bar(panel)
        bar.grid(row=1, column=0, columnspan=2, sticky='ew', padx=16, pady=(8, 5))
        start = self.budget_fill
        target = min(total, budget) / budget if budget else 0

        def fill(progress):
            self.budget_fill = start + (target - start) * progress
            bar.set(self.budget_fill)
        if start == target:
            bar.set(target)
        else:
            self.budget_tween = Tween(bar, self.motion_on)
            self.budget_tween.start(380, fill)
        if budget is None:
            status = 'Budget not set'
        elif remaining < 0:
            status = f'{percentage(total, budget)}% used · {format_amount(-remaining)} over budget'
        else:
            status = f'{percentage(total, budget)}% used · {format_amount(remaining)} remaining'
        self.label(panel, status, 13, muted=True).grid(row=2, column=0, columnspan=2, sticky='w', padx=16, pady=(0, 9))
        self.label(parent, 'Recent expenses', 19, bold=True).grid(row=2, column=0, sticky='w', pady=(0, 7))
        if expenses:
            for row, expense in enumerate(expenses[:3], start=3):
                self.expense_row(expense, row)
        else:
            self.empty_state(3, 'No expenses this month', 'Add your first expense')

    def render_expenses(self, expenses):
        if not expenses:
            self.empty_state(0, 'No expenses this month', 'Add your first expense')
            return
        rows = {}
        for row, expense in enumerate(expenses):
            previous = self.history_rows.pop(expense['id'], None)
            if previous and previous[0] == expense:
                frame = previous[1]
                if frame.grid_info()['row'] != row:
                    frame.grid(row=row, column=0, sticky='ew', pady=(0, 7))
            else:
                if previous:
                    previous[1].destroy()
                frame = self.expense_row(expense, row, actions=True)
            rows[expense['id']] = (expense, frame)
        for _, frame in self.history_rows.values():
            frame.destroy()
        self.history_rows = rows

    def expense_row(self, expense, row, *, actions=False):
        frame = self.card(self.page, row, pady=(0, 7))
        caption = f"{expense['category']}  ·  {expense['expense_date']}"
        self.label(frame, caption, bold=True, anchor='w').grid(row=0, column=0, sticky='w', padx=14, pady=(8, 8 if not expense['note'] else 0))
        if expense['note']:
            note = self.label(frame, expense['note'], 13, muted=True, width=1, anchor='w', justify='left')
            note.grid(row=1, column=0, sticky='ew', padx=14, pady=(0, 8))
            self.wrap_to_width(note)
        self.label(frame, format_amount(expense['amount_minor']), 15, bold=True).grid(row=0, column=1, rowspan=2, sticky='e', padx=12)
        if actions:
            self.button(frame, 'Edit', lambda: self.open_expense(expense), width=50, height=30).grid(row=0, column=2, rowspan=2, padx=(0, 5), pady=8)
            self.button(frame, 'Delete', lambda: self.delete_expense(expense), width=60, height=30).grid(row=0, column=3, rowspan=2, padx=(0, 12), pady=8)
        return frame

    def render_statistics(self, expenses):
        if not expenses:
            self.empty_state(0, 'No expenses to summarize', 'Add your first expense')
            return
        totals = {}
        for expense in expenses:
            category = expense['category']
            totals[category] = totals.get(category, 0) + expense['amount_minor']
        total = sum(totals.values())
        for row, (category, amount) in enumerate(sorted(totals.items(), key=lambda item: -item[1])):
            frame = self.card(self.page, row)
            self.label(frame, category, 16, bold=True).grid(row=0, column=0, sticky='w', padx=16, pady=(10, 3))
            self.label(frame, f'{format_amount(amount)}  ·  {percentage(amount, total)}%', muted=True).grid(row=0, column=1, sticky='e', padx=16, pady=(10, 3))
            bar = self.progress_bar(frame)
            bar.set(amount / total)
            bar.grid(row=1, column=0, columnspan=2, sticky='ew', padx=16, pady=(2, 13))

    def progress_bar(self, parent):
        return ctk.CTkProgressBar(parent, height=10, corner_radius=8, fg_color=SURFACE, progress_color=METER)

    def empty_state(self, row, title, action):
        frame = self.card(self.page, row)
        self.label(frame, title, 18, bold=True).grid(row=0, column=0, pady=(22, 8))
        self.button(frame, action, self.open_expense, primary=True, width=165).grid(row=1, column=0, pady=(0, 22))

    def wrap_to_width(self, label):

        def resize(event):
            width = label._reverse_widget_scaling(event.width)
            if width != label.cget('wraplength'):
                label.configure(wraplength=width)
        Misc.bind(label, '<Configure>', resize, add='+')


# MAIN
def main():
    database = Database(user_database_path())
    try:
        app = App(database)
        app.mainloop()
    finally:
        database.close()
if __name__ == '__main__':
    main()
