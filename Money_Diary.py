#!/usr/bin/env python3

import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.simpledialog import askstring
import sqlite3, os, hashlib, binascii
from datetime import datetime, date
import matplotlib # type: ignore
# Use TkAgg backend to embed in Tkinter
matplotlib.use('TkAgg')
from matplotlib.figure import Figure # type: ignore
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg # type: ignore
import webbrowser

DB_PATH = os.path.join(os.path.expanduser("~"), ".money_diary.db")

# ------------------ DB helpers ------------------
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        monthly_budget REAL DEFAULT 0,
        subscription_expiry TEXT,
        remember_me INTEGER DEFAULT 0
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        category TEXT NOT NULL,
        amount REAL NOT NULL,
        note TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )""")
    conn.commit()
    conn.close()

# ------------------ Password utils ------------------
def hash_password(password, salt=None):
    if salt is None:
        salt = hashlib.sha256(os.urandom(60)).hexdigest().encode('ascii')
    else:
        salt = salt.encode('ascii')
    pwdhash = hashlib.pbkdf2_hmac('sha512', password.encode('utf-8'), salt, 100000)
    pwdhash = binascii.hexlify(pwdhash)
    return salt.decode('ascii'), pwdhash.decode('ascii')

def verify_password(stored_salt, stored_hash, password_attempt):
    _, attempt_hash = hash_password(password_attempt, stored_salt)
    return attempt_hash == stored_hash

# ------------------ App ------------------
class MoneyDiaryApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Money Diary")
        self.geometry("1100x700")
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        init_db()
        self.current_user = None
        self._build_login_screen()
        self.check_auto_login()

    # ----- login/signup UI -----
    def _build_login_screen(self):
        for w in self.winfo_children():
            w.destroy()
        frame = ttk.Frame(self, padding=20)
        frame.pack(expand=True)

        ttk.Label(frame, text="Money Diary", font=("TkDefaultFont", 20, "underline")).grid(row=0, column=0, columnspan=3, pady=(0,12))
        ttk.Label(frame, text="Username:").grid(row=1, column=0, sticky="e", padx=6, pady=6)
        self.username_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.username_var, width=30).grid(row=1, column=1, columnspan=2, sticky="w")

        ttk.Label(frame, text="Password:").grid(row=2, column=0, sticky="e", padx=6, pady=6)
        self.password_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.password_var, show="*", width=30).grid(row=2, column=1, columnspan=2, sticky="w")

        self.remember_var = tk.IntVar(value=0)
        ttk.Checkbutton(frame, text="Remember me / Auto-login (if subscription valid)", variable=self.remember_var).grid(row=3, column=0, columnspan=3, pady=(6,6))

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=4, column=0, columnspan=3, pady=(12,0))
        ttk.Button(btn_frame, text="Login", command=self.login).grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="Sign up", command=self.signup).grid(row=0, column=1, padx=6)
        ttk.Button(btn_frame, text="Forgot password", command=self.forgot_password).grid(row=0, column=2, padx=6)

        link = ttk.Label(frame, text="What is 'Remember me'?", foreground="blue", cursor="hand2")
        link.grid(row=5, column=0, columnspan=3, pady=(12,0))
        link.bind("<Button-1>", lambda e: webbrowser.open_new("https://en.wikipedia.org/wiki/Password_manager"))

    def check_auto_login(self):
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE remember_me=1 LIMIT 1")
        row = cur.fetchone()
        conn.close()
        if row:
            expiry = row["subscription_expiry"]
            if expiry:
                try:
                    exp_date = datetime.strptime(expiry, "%Y-%m-%d").date()
                    if exp_date >= date.today():
                        self.current_user = dict(row)
                        self.open_main_screen()
                        return
                except Exception:
                    pass

    def signup(self):
        top = tk.Toplevel(self)
        top.title("Sign up")
        top.grab_set()
        ttk.Label(top, text="Username:").grid(row=0, column=0, padx=6, pady=6)
        uvar = tk.StringVar()
        ttk.Entry(top, textvariable=uvar).grid(row=0, column=1, padx=6, pady=6)
        ttk.Label(top, text="Password:").grid(row=1, column=0, padx=6, pady=6)
        pvar = tk.StringVar()
        ttk.Entry(top, textvariable=pvar, show="*").grid(row=1, column=1, padx=6, pady=6)
        ttk.Label(top, text="Monthly budget (optional):").grid(row=2, column=0, padx=6, pady=6)
        bvar = tk.DoubleVar(value=0.0)
        ttk.Entry(top, textvariable=bvar).grid(row=2, column=1, padx=6, pady=6)
        ttk.Label(top, text="Subscription expiry (YYYY-MM-DD, optional):").grid(row=3, column=0, padx=6, pady=6)
        svar = tk.StringVar()
        ttk.Entry(top, textvariable=svar).grid(row=3, column=1, padx=6, pady=6)

        def do_signup():
            u = uvar.get().strip()
            p = pvar.get()
            if not u or not p:
                messagebox.showerror("Error", "Username and password required.")
                return
            salt, phash = hash_password(p)
            conn = get_db_connection()
            cur = conn.cursor()
            try:
                cur.execute("INSERT INTO users (username,password_hash,salt,monthly_budget,subscription_expiry,remember_me) VALUES (?,?,?,?,?,?)",
                            (u, phash, salt, bvar.get(), svar.get().strip() or None, 0))
                conn.commit()
                messagebox.showinfo("Success", "Account created. You may login now.")
                top.destroy()
            except sqlite3.IntegrityError:
                messagebox.showerror("Error", "Username already exists.")
            finally:
                conn.close()

        ttk.Button(top, text="Create account", command=do_signup).grid(row=4, column=0, columnspan=2, pady=10)

    def forgot_password(self):
        username = askstring("Forgot password", "Enter your username (demo: reset to 'password123')")
        if not username:
            return
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT id FROM users WHERE username=?", (username,))
        row = cur.fetchone()
        if not row:
            messagebox.showerror("Error", "No such user.")
        else:
            salt, phash = hash_password("password123")
            cur.execute("UPDATE users SET password_hash=?, salt=? WHERE username=?", (phash, salt, username))
            conn.commit()
            messagebox.showinfo("Password reset", "Password reset to 'password123'. Please change after login.")
        conn.close()

    def login(self):
        u = self.username_var.get().strip()
        p = self.password_var.get()
        if not u or not p:
            messagebox.showerror("Error", "Please enter username and password.")
            return
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE username=?", (u,))
        row = cur.fetchone()
        if not row:
            conn.close()
            messagebox.showerror("Error", "User not found.")
            return
        if verify_password(row["salt"], row["password_hash"], p):
            cur.execute("UPDATE users SET remember_me=? WHERE id=?", (1 if self.remember_var.get() else 0, row["id"]))
            conn.commit()
            conn.close()
            self.current_user = dict(row)
            self._refresh_current_user_from_db()
            self.open_main_screen()
        else:
            conn.close()
            messagebox.showerror("Error", "Incorrect password.")

    def _refresh_current_user_from_db(self):
        if not self.current_user:
            return
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE id=?", (self.current_user["id"],))
        row = cur.fetchone()
        conn.close()
        if row:
            self.current_user = dict(row)

    # ----- main app UI -----
    def open_main_screen(self):
        for w in self.winfo_children():
            w.destroy()
        self.geometry("1100x700")

        # Top bar
        topf = ttk.Frame(self, padding=8)
        topf.pack(side="top", fill="x")
        ttk.Label(topf, text=f"User: {self.current_user['username']}", font=("TkDefaultFont", 12)).pack(side="left", padx=(0,10))
        self.budget_var = tk.DoubleVar(value=self.current_user.get("monthly_budget") or 0.0)
        ttk.Label(topf, text="Monthly budget:").pack(side="left")
        ttk.Entry(topf, textvariable=self.budget_var, width=12).pack(side="left", padx=(4,8))
        ttk.Button(topf, text="Save budget", command=self.save_budget).pack(side="left", padx=(0,8))
        ttk.Button(topf, text="Logout", command=self.logout).pack(side="right", padx=6)
        ttk.Button(topf, text="Reset month data", command=self.reset_month_data).pack(side="right", padx=6)

        mid = ttk.Frame(self, padding=10)
        mid.pack(fill="both", expand=True)

        # Left: expense input and list
        left = ttk.Frame(mid)
        left.pack(side="left", fill="both", expand=True)

        form = ttk.LabelFrame(left, text="Add Expense", padding=8)
        form.pack(fill="x", pady=(0,8))
        ttk.Label(form, text="Date (YYYY-MM-DD):").grid(row=0, column=0, sticky="e")
        self.date_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(form, textvariable=self.date_var, width=20).grid(row=0, column=1, sticky="w")

        ttk.Label(form, text="Category:").grid(row=1, column=0, sticky="e")
        self.category_var = tk.StringVar(value="General")
        ttk.Entry(form, textvariable=self.category_var, width=20).grid(row=1, column=1, sticky="w")

        ttk.Label(form, text="Amount:").grid(row=2, column=0, sticky="e")
        self.amount_var = tk.DoubleVar(value=0.0)
        ttk.Entry(form, textvariable=self.amount_var, width=20).grid(row=2, column=1, sticky="w")

        ttk.Label(form, text="Note:").grid(row=3, column=0, sticky="ne")
        self.note_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.note_var, width=40).grid(row=3, column=1, sticky="w")

        ttk.Button(form, text="Add Expense", command=self.add_expense).grid(row=4, column=0, columnspan=2, pady=8)

        list_frame = ttk.LabelFrame(left, text="Expenses (This month)", padding=6)
        list_frame.pack(fill="both", expand=True)
        cols = ("id","date","category","amount","note")
        self.tree = ttk.Treeview(list_frame, columns=cols, show="headings", selectmode="browse")
        for c in cols:
            self.tree.heading(c, text=c.title())
            self.tree.column(c, anchor="center")
        self.tree.pack(fill="both", expand=True)
        ttk.Button(list_frame, text="Delete selected", command=self.delete_selected).pack(pady=6)

        # Right: chart and suggestions
        right = ttk.Frame(mid)
        right.pack(side="left", fill="both", expand=True, padx=(10,0))

        chart_frame = ttk.LabelFrame(right, text="Spending Breakdown (Pie Chart)", padding=6)
        chart_frame.pack(fill="both", expand=True)
        self.figure = Figure(figsize=(4,4), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.figure, master=chart_frame)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        sug_frame = ttk.LabelFrame(right, text="Notifications & Suggestions", padding=6)
        sug_frame.pack(fill="both", expand=True, pady=(8,0))
        self.suggestion_text = tk.Text(sug_frame, height=10, wrap="word")
        self.suggestion_text.pack(fill="both", expand=True)

        # initial data load
        self.load_month_data()

    # ----- data operations -----
    def save_budget(self):
        try:
            b = float(self.budget_var.get())
        except Exception:
            messagebox.showerror("Error", "Invalid budget value.")
            return
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("UPDATE users SET monthly_budget=? WHERE id=?", (b, self.current_user["id"]))
        conn.commit()
        conn.close()
        messagebox.showinfo("Saved", "Monthly budget updated.")

    def add_expense(self):
        dt = self.date_var.get().strip()
        cat = self.category_var.get().strip() or "General"
        note = self.note_var.get().strip()
        try:
            amt = float(self.amount_var.get())
        except Exception:
            messagebox.showerror("Error", "Invalid amount.")
            return
        try:
            _ = datetime.strptime(dt, "%Y-%m-%d").date()
        except Exception:
            messagebox.showerror("Error", "Invalid date format. Use YYYY-MM-DD")
            return
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO expenses (user_id, date, category, amount, note) VALUES (?,?,?,?,?)",
                    (self.current_user["id"], dt, cat, amt, note))
        conn.commit()
        conn.close()
        # reset form fields
        self.date_var.set(date.today().isoformat())
        self.category_var.set("General")
        self.amount_var.set(0.0)
        self.note_var.set("")
        self.load_month_data()
        self.check_spending_and_notify()

    def load_month_data(self):
        conn = get_db_connection()
        cur = conn.cursor()
        today = date.today()
        start = today.replace(day=1).isoformat()
        end = today.isoformat()
        cur.execute("SELECT * FROM expenses WHERE user_id=? AND date BETWEEN ? AND ? ORDER BY date DESC",
                    (self.current_user["id"], start, end))
        rows = cur.fetchall()
        conn.close()
        # populate treeview
        for i in self.tree.get_children():
            self.tree.delete(i)
        total = 0.0
        category_sums = {}
        for r in rows:
            self.tree.insert("", "end", values=(r["id"], r["date"], r["category"], f"{r['amount']:.2f}", r["note"] or ""))
            total += r["amount"]
            category_sums[r["category"]] = category_sums.get(r["category"], 0.0) + r["amount"]
        self.current_month_total = total
        self.update_suggestions(total)
        self.draw_pie_chart(category_sums)

    def draw_pie_chart(self, category_sums):
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        labels = list(category_sums.keys())
        sizes = list(category_sums.values())
        if not sizes:
            ax.text(0.5, 0.5, "No data for this month", horizontalalignment='center', verticalalignment='center', fontsize=12)
        else:
            ax.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90)
            ax.axis('equal')
        self.canvas.draw_idle()

    def update_suggestions(self, total):
        self.suggestion_text.delete("1.0", "end")
        b = float(self.budget_var.get() or 0.0)
        lines = []
        lines.append(f"Total spent this month: ₹{total:.2f}")
        lines.append(f"Monthly budget: ₹{b:.2f}" if b>0 else "Monthly budget: Not set")
        if b>0:
            pct = (total / b) * 100 if b else 0
            lines.append(f"Used {pct:.1f}% of your monthly budget.")
            if pct >= 100:
                lines.append("⚠️ You have exceeded your monthly budget! Consider reviewing non-essential expenses.")
            elif pct >= 80:
                lines.append("🔔 You're close to your budget (>=80%). Try postponing unimportant purchases.")
            else:
                lines.append("✅ You're within budget. Keep tracking to save more.")
        # general saving tips
        if total > 0:
            lines.append("")
            lines.append("Suggestions:")
            lines.append("- Review recurring categories and cut what you can.")
            lines.append("- Try the 24-hour rule before non-essential purchases.")
            lines.append("- Automate small transfers to savings (round-up technique).")
        self.suggestion_text.insert("1.0", "\n".join(lines))

    def check_spending_and_notify(self):
        b = float(self.budget_var.get() or 0.0)
        total = getattr(self, "current_month_total", 0.0)
        if b > 0:
            pct = (total / b) * 100 if b else 0
            if pct >= 100:
                messagebox.showwarning("Budget exceeded", "You have exceeded your monthly budget! A suggestion has been added to the Suggestions panel.")
            elif pct >= 90:
                messagebox.showinfo("High spending", "You've used 90% of your budget. Consider the suggestions provided.")
        # Big single expense detection (last added)
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT amount FROM expenses WHERE user_id=? ORDER BY id DESC LIMIT 1", (self.current_user["id"],))
        row = cur.fetchone()
        conn.close()
        if row:
            last_amount = row["amount"]
            if total > 0 and last_amount / total >= 0.5:
                messagebox.showinfo("Big expense", "The last expense is large compared to month total. Consider reviewing this purchase.")

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showerror("Error", "No selection.")
            return
        item = self.tree.item(sel[0])
        expense_id = item["values"][0]
        if not messagebox.askyesno("Delete", "Delete selected expense?"):
            return
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM expenses WHERE id=?", (expense_id,))
        conn.commit()
        conn.close()
        self.load_month_data()

    def logout(self):
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("UPDATE users SET remember_me=0 WHERE id=?", (self.current_user["id"],))
        conn.commit()
        conn.close()
        self.current_user = None
        self.geometry("900x600")
        self._build_login_screen()

    def reset_month_data(self):
        if not messagebox.askyesno("Reset", "This will delete all expenses for the current month. Continue?"):
            return
        conn = get_db_connection()
        cur = conn.cursor()
        today = date.today()
        start = today.replace(day=1).isoformat()
        end = today.isoformat()
        cur.execute("DELETE FROM expenses WHERE user_id=? AND date BETWEEN ? AND ?", (self.current_user["id"], start, end))
        conn.commit()
        conn.close()
        messagebox.showinfo("Reset", "Current month data cleared.")
        self.load_month_data()

    def on_close(self):
        # clear any in-memory sensitive info then quit
        self.destroy()

if __name__ == "__main__":
    app = MoneyDiaryApp()
    app.mainloop()
