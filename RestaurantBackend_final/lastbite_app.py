"""
LastBite - desktop app (Tkinter) connected to the Flask backend.

1. Start the backend:  python app.py
2. Start this app:     python lastbite_app.py

Customers: browse meals, place orders, edit/cancel their pending orders.
Admins (users.role = 'admin'): see all orders and change their status, manage products and their images.
"""
import io
import os
import re
import string
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

import requests
from PIL import Image, ImageTk   # pip install pillow (Tkinter alone can't show JPG)

BASE_URL = "http://127.0.0.1:5000"
TIMEOUT = 8


# =========================================================
# API - the only place that talks to the backend
# Returns (ok, data, message)
# =========================================================
def api(method, path, body=None, files=None, params=None):
    try:
        response = requests.request(method, BASE_URL + path, json=body, files=files,
                                    params=params, timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        return False, None, f"Can't reach the server at {BASE_URL}.\nIs the backend running (python app.py)?"
    except requests.exceptions.RequestException:
        return False, None, "The request failed. Please try again."

    try:
        data = response.json()
    except ValueError:
        data = None

    message = ""
    if isinstance(data, dict):
        # products/users routes use "error", orders routes use "success"/"message"
        message = str(data.get("error") or data.get("message") or "")

    ok = response.ok and not (isinstance(data, dict) and data.get("success") is False)
    if not ok and not message:
        message = f"Server returned {response.status_code}."
    return ok, data, message


# ---------- users ----------
def register_user(name, email, password):
    return api("POST", "/api/users/register", {"name": name, "email": email, "password": password})


def login_user(email, password):
    return api("POST", "/api/users/login", {"email": email, "password": password})


# ---------- products ----------
def get_products():
    ok, data, msg = api("GET", "/api/products")
    return (data.get("products", []) if ok and data else []), ("" if ok else msg)


def create_product(product):
    """Returns (ok, message, new product id)."""
    ok, data, msg = api("POST", "/api/products", product)
    new_id = data["product"]["id"] if ok and data else None
    return ok, msg or "Product added.", new_id


def update_product(product_id, product):
    ok, _, msg = api("PUT", f"/api/products/{product_id}", product)
    return ok, msg or "Product updated."


def delete_product(product_id):
    ok, _, msg = api("DELETE", f"/api/products/{product_id}")
    return ok, msg or "Product deleted."


def upload_product_image(product_id, file_path):
    with open(file_path, "rb") as f:
        ok, _, msg = api("POST", f"/api/products/{product_id}/image",
                         files={"image": (os.path.basename(file_path), f)})
    return ok, msg or "Image uploaded."


def remove_product_image(product_id):
    ok, _, msg = api("DELETE", f"/api/products/{product_id}/image")
    return ok, msg or "Image removed."


# ---------- orders ----------
def create_order(user_id, items):
    ok, _, msg = api("POST", "/api/orders", {"user_id": user_id, "items": items})
    return ok, ("Order placed!" if ok else msg)


def get_user_orders(user_id):
    ok, data, msg = api("GET", f"/api/orders/user/{user_id}")
    if not ok:
        return [], msg
    return [normalize_order(o) for o in data.get("data", [])], ""


def get_all_orders(status="", search=""):
    """Admin: every order with the customer's name. Returns (orders, counts per status, error)."""
    params = {"status": status, "search": search}
    ok, data, msg = api("GET", "/api/admin/orders", params={k: v for k, v in params.items() if v})
    if not ok:
        return [], {}, msg
    return [normalize_order(o) for o in data.get("data", [])], data.get("counts", {}), ""


def cancel_order(order_id, user_id):
    ok, _, msg = api("DELETE", f"/api/orders/{order_id}", {"user_id": user_id})
    return ok, msg or "Order cancelled."


def edit_order(order_id, user_id, product_id, new_quantity):
    ok, _, msg = api("PUT", f"/api/orders/items/{order_id}",
                     {"user_id": user_id, "product_id": product_id, "new_quantity": new_quantity})
    return ok, msg or "Order updated."


def update_order_status(order_id, new_status):
    ok, _, msg = api("PUT", f"/api/orders/{order_id}/status", {"status": new_status})
    return ok, msg or f"Order #{order_id} is now {new_status}."


def normalize_order(o):
    items = []
    for it in o.get("items") or []:
        pid = it.get("product_id")
        items.append({
            "product_id": pid,
            "name": it.get("product_name") or f"Product #{pid}",
            "quantity": int(it.get("quantity", 1)),
            "price": float(it.get("price", 0)),
        })
    return {"id": o.get("order_id"), "user_id": o.get("user_id"),
            "customer_name": o.get("customer_name"), "customer_email": o.get("customer_email"),
            "status": str(o.get("status", "pending")).lower(),
            "total": float(o.get("total_price", 0)), "created_at": o.get("created_at"), "items": items}


# =========================================================
# Images - downloaded from the backend once, then kept in memory
# =========================================================
_image_cache = {}


def make_photo(img, width, height):
    """Shrink a PIL image to fit width x height and return something Tkinter can show."""
    img = img.convert("RGBA")
    img.thumbnail((width, height))
    return ImageTk.PhotoImage(img)


def load_image(image_url, width, height):
    """Returns a Tkinter image for a product's image_url, or None if there is no image."""
    if not image_url:
        return None
    key = (image_url, width, height)
    if key not in _image_cache:
        try:
            response = requests.get(BASE_URL + image_url, timeout=TIMEOUT)
            response.raise_for_status()
            _image_cache[key] = make_photo(Image.open(io.BytesIO(response.content)), width, height)
        except (requests.RequestException, OSError):
            _image_cache[key] = None   # missing or broken file: show the category icon instead
    return _image_cache[key]


# =========================================================
# Validation (register form)
# =========================================================
def is_valid_email(email):
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.com", email) is not None


def check_password(password):
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if not any(c.isalpha() for c in password):
        return "Password must contain at least one letter."
    if not any(c in string.punctuation for c in password):
        return "Password must contain at least one symbol (like @ # ! $)."
    return None


def fmt_date(value):
    try:
        return datetime.fromisoformat(str(value)).strftime("%b %d, %H:%M")
    except (ValueError, TypeError):
        return str(value or "")[:16]


# =========================================================
# Look & feel
# =========================================================
GREEN, LEAF = "#1f5a3a", "#dcebc8"
CREAM, CARD, LINE = "#f3f0e4", "#fffdf5", "#e3ddc9"
ORANGE, INK, MUTE, RED = "#f08a24", "#1c2a21", "#65746a", "#c4452f"
CATS = {"Pasta": "#c9822b", "Salad": "#4f9a54", "Pizza": "#c8452f", "Grill": "#9a5b34",
        "Bakery": "#b98a3e", "Dessert": "#b25f8a", "Sandwich": "#6a8e3a"}
STATUS = {"pending": ("#dbe8ff", "#1b3f8a"), "preparing": ("#ffe8cc", "#8a4b00"),
          "delivered": ("#d3f0d9", "#17622c"), "cancelled": ("#fbd9d2", "#8a2412")}
FONT, SERIF = "Segoe UI", "Georgia"


def label(parent, text, size=11, bold=False, fg=INK, family=FONT, **kw):
    return tk.Label(parent, text=text, font=(family, size, "bold" if bold else "normal"),
                    fg=fg, bg=kw.pop("bg", parent["bg"]), **kw)


def cat_icon(parent, category, size=44):
    c = tk.Canvas(parent, width=size, height=size, bg=parent["bg"], highlightthickness=0)
    c.create_oval(2, 2, size - 2, size - 2, fill=CATS.get(category, GREEN), outline="")
    c.create_text(size / 2, size / 2, text=(category or "?")[0].upper(), fill="white",
                  font=(SERIF, int(size * 0.42), "bold"))
    return c


def logo(parent, size=17, fg="white"):
    f = tk.Frame(parent, bg=parent["bg"])
    c = tk.Canvas(f, width=26, height=26, bg=parent["bg"], highlightthickness=0)
    c.create_polygon(4, 22, 4, 12, 14, 3, 23, 4, 22, 14, 12, 23, smooth=True, fill="#8fbf6a", outline="")
    c.create_line(7, 20, 19, 7, fill=GREEN, width=2)
    c.pack(side="left")
    label(f, " LastBite", size, True, fg, family=SERIF).pack(side="left")
    return f


def button(parent, text, cmd, kind="primary", width=None):
    bg, fg = {"primary": (GREEN, "white"), "orange": (ORANGE, "#2b1700"), "red": (RED, "white"),
              "ghost": (parent["bg"], GREEN), "light": (LEAF, GREEN)}[kind]
    b = tk.Label(parent, text=text, bg=bg, fg=fg, font=(FONT, 10, "bold"), padx=16, pady=8,
                 cursor="hand2", width=width)
    if kind == "ghost":
        b.config(highlightthickness=2, highlightbackground=GREEN)
    b.bind("<Button-1>", lambda e: cmd())
    return b


def entry(parent, var=None, show=None, width=30):
    return tk.Entry(parent, textvariable=var, show=show, width=width, relief="flat", bg="white", fg=INK,
                    font=(FONT, 11), highlightthickness=1, highlightbackground=LINE,
                    highlightcolor=GREEN, insertbackground=INK)


def field(parent, title, show=None, hint=""):
    label(parent, title, 10, True, GREEN).pack(anchor="w", pady=(8, 2))
    e = entry(parent, show=show, width=36)
    e.pack(fill="x", ipady=6)
    if hint:
        label(parent, hint, 9, fg=MUTE).pack(anchor="w")
    return e


class ScrollFrame(tk.Frame):
    def __init__(self, parent, bg=CREAM):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(win, width=e.width))
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")


# =========================================================
# App
# =========================================================
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("LastBite")
        self.geometry("1120x720")
        self.minsize(960, 620)
        self.configure(bg=CREAM)
        self.user = None            # {"id", "name", "email", "role"} after login
        self.page = None
        self.body = None
        self._toast = None
        self.order_status = "all"          # Manage Orders: which status tab is selected
        self.order_search = tk.StringVar()  # Manage Orders: customer name / email / order number
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_all(ev, self.on_wheel)
        self.show_welcome()

    @property
    def is_admin(self):
        return bool(self.user) and self.user.get("role") == "admin"

    # ---------- generic helpers ----------
    def on_wheel(self, e):
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except KeyError:
            return
        while w is not None:
            if isinstance(w, ScrollFrame):
                up = e.num == 4 or getattr(e, "delta", 0) > 0
                w.canvas.yview_scroll(-1 if up else 1, "units")
                return
            w = w.master

    def reset(self):
        if self.body:
            self.body.destroy()
        self.body = tk.Frame(self, bg=CREAM)
        self.body.pack(fill="both", expand=True)

    def toast(self, msg):
        if not msg:
            return
        if self._toast:
            self._toast.destroy()
        t = self._toast = tk.Label(self, text=msg, bg=INK, fg="white", font=(FONT, 11), padx=18, pady=10)
        t.place(relx=0.5, rely=0.96, anchor="s")
        self.after(3200, lambda: t.winfo_exists() and t.destroy())

    def act(self, fn, *args, then=None):
        """Call an API function, show its message, and refresh the page if it worked."""
        ok, msg = fn(*args)
        self.toast(msg)
        if ok:
            self.go(then or self.page)
        return ok

    # ---------- welcome / login / register ----------
    def auth_screen(self):
        self.reset()
        box = tk.Frame(self.body, bg=CREAM)
        box.place(relx=0.5, rely=0.45, anchor="center")
        return box

    def show_welcome(self):
        self.user = None
        box = self.auth_screen()
        label(box, "Last", 38, True, GREEN, family=SERIF).pack()
        label(box, "Bite", 38, True, ORANGE, family=SERIF).pack()
        label(box, "Save Food. Save Money.", 13, True, GREEN).pack(pady=(4, 26))
        button(box, "Login", self.show_login, width=22).pack(pady=5)
        button(box, "Register", self.show_register, "ghost", width=22).pack(pady=5)
        button(box, "Test Connection", self.test_connection, "orange", width=22).pack(pady=5)

    def test_connection(self):
        ok, data, msg = api("GET", "/")
        if ok:
            messagebox.showinfo("Connection Test", msg or "Connected.")
        else:
            messagebox.showerror("Connection Test", msg)

    def show_login(self):
        box = self.auth_screen()
        logo(box, 24, GREEN).pack()
        label(box, "Welcome Back!", 16, True).pack(pady=(10, 0))
        label(box, "Log in to continue", 10, fg=MUTE).pack(pady=(0, 12))
        email = field(box, "Email Address")
        password = field(box, "Password", show="*")

        def submit():
            e, p = email.get().strip().lower(), password.get()
            if not e or not p:
                return messagebox.showwarning("Missing data", "Please enter your email and password.")
            ok, data, msg = login_user(e, p)
            if not ok:
                return messagebox.showerror("Login", msg or "Wrong email or password.")
            self.user = data["user"]
            self.go("manage" if self.is_admin else "meals")
            self.toast(f"Hello, {self.user['name']}!")

        password.bind("<Return>", lambda e: submit())
        button(box, "Login", submit).pack(fill="x", pady=(16, 6))
        button(box, "← Back", self.show_welcome, "ghost").pack(fill="x")

    def show_register(self):
        box = self.auth_screen()
        logo(box, 24, GREEN).pack()
        label(box, "Create Account", 16, True).pack(pady=(10, 8))
        name = field(box, "Full Name")
        email = field(box, "Email Address", hint="Must contain @ and end with .com")
        password = field(box, "Password", show="*", hint="At least 8 characters, with a letter and a symbol")

        def submit():
            n, e, p = name.get().strip(), email.get().strip().lower(), password.get()
            if not n or not e or not p:
                return messagebox.showwarning("Missing data", "Please fill in all fields.")
            if not is_valid_email(e):
                return messagebox.showwarning("Invalid email", "Email must contain @ and end with .com")
            error = check_password(p)
            if error:
                return messagebox.showwarning("Weak password", error)
            ok, _, msg = register_user(n, e, p)
            if not ok:
                return messagebox.showerror("Register", msg)
            messagebox.showinfo("Account created", msg or "Account created. You can log in now.")
            self.show_login()

        button(box, "Create Account", submit).pack(fill="x", pady=(16, 6))
        button(box, "← Back", self.show_welcome, "ghost").pack(fill="x")

    # ---------- main layout (sidebar + page) ----------
    def go(self, page):
        self.page = page
        self.reset()
        side = tk.Frame(self.body, bg=GREEN, width=215)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo(side, 17).pack(anchor="w", padx=18, pady=(22, 4))
        role = "Admin" if self.is_admin else "Customer"
        label(side, f"   {self.user['name']} · {role}", 9, fg=LEAF).pack(anchor="w", pady=(0, 14))

        if self.is_admin:
            items = [("manage", "Manage Orders"), ("products", "Manage Products"), ("meals", "Available Meals")]
        else:
            items = [("meals", "Available Meals"), ("orders", "My Orders")]
        for key, text in items:
            on = key == page
            n = label(side, "   " + text, 11, on, "#14361f" if on else "white", bg=LEAF if on else GREEN,
                      anchor="w", pady=10, cursor="hand2")
            n.pack(fill="x", padx=10, pady=2)
            n.bind("<Button-1>", lambda e, k=key: self.go(k))

        out = label(side, "   Logout", 11, fg="white", anchor="w", pady=10, cursor="hand2")
        out.pack(side="bottom", fill="x", padx=10, pady=14)
        out.bind("<Button-1>", lambda e: self.show_welcome())

        self.content = tk.Frame(self.body, bg=CREAM)
        self.content.pack(side="left", fill="both", expand=True, padx=32, pady=24)
        {"meals": self.page_meals, "orders": self.page_orders,
         "manage": self.page_manage, "products": self.page_products}[page]()

    def header(self, title, sub):
        label(self.content, title, 24, True, GREEN, family=SERIF).pack(anchor="w")
        label(self.content, sub, 11, fg=MUTE).pack(anchor="w", pady=(0, 12))

    def badge(self, parent, status):
        bg, fg = STATUS.get(status, ("#e5e3dc", "#444444"))
        return tk.Label(parent, text=status.capitalize(), bg=bg, fg=fg, font=(FONT, 9, "bold"), padx=12, pady=3)

    # ---------- Available Meals ----------
    def meal_card(self, parent, p):
        c = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        top = tk.Frame(c, bg=LEAF)
        top.pack(fill="x")
        photo = load_image(p.get("image_url"), 260, 150)
        if photo:
            tk.Label(top, image=photo, bg=LEAF).pack(pady=6)
        else:
            cat_icon(top, p.get("category") or p["name"], 56).pack(pady=14)
        b = tk.Frame(c, bg=CARD, padx=12, pady=10)
        b.pack(fill="both", expand=True)
        label(b, p["name"], 12, True, family=SERIF).pack(anchor="w")
        label(b, p.get("category") or "", 9, fg=MUTE).pack(anchor="w")
        if p.get("description"):
            label(b, p["description"], 9, fg=MUTE, wraplength=230, justify="left").pack(anchor="w")

        start, end = p["discount_start_time"][:5], p["discount_end_time"][:5]
        if p["discount_active"]:
            label(b, f"Half price now until {end}", 9, True, RED).pack(anchor="w")
        else:
            label(b, f"50% off from {start} to {end}", 9, fg=MUTE).pack(anchor="w")

        stock = int(p["available_quantity"])
        label(b, f"{stock} left" if stock else "Sold out", 9, True, RED if stock <= 3 else MUTE).pack(anchor="w")

        pr = tk.Frame(b, bg=CARD)
        pr.pack(anchor="w", pady=6)
        label(pr, f"{p['discounted_price']:g} EGP", 14, True, GREEN).pack(side="left")
        if p["discount_active"]:
            tk.Label(pr, text=f" {p['original_price']:g} ", font=(FONT, 10, "overstrike"),
                     fg=MUTE, bg=CARD).pack(side="left")
            tk.Label(pr, text=f"-{p['discount_percentage']}%", bg=ORANGE, fg="#2b1700",
                     font=(FONT, 8, "bold"), padx=6).pack(side="left", padx=4)

        if not self.is_admin and stock > 0:
            row = tk.Frame(b, bg=CARD)
            row.pack(fill="x")
            qty = tk.Spinbox(row, from_=1, to=stock, width=4, font=(FONT, 11), justify="center")
            qty.pack(side="left", padx=(0, 8), ipady=4)

            def order(pid=p["id"], q=qty):
                try:
                    n = int(q.get())
                except ValueError:
                    return self.toast("Enter a valid quantity.")
                self.act(create_order, self.user["id"], [{"product_id": pid, "quantity": n}], then="orders")

            button(row, "Order", order).pack(side="left", fill="x", expand=True)
        return c

    def page_meals(self):
        self.header("Available Meals", "Pick a meal and rescue it before it's gone.")
        bar = tk.Frame(self.content, bg=CREAM)
        bar.pack(fill="x", pady=(0, 6))
        button(bar, "Refresh", lambda: self.go("meals"), "light").pack(side="left")

        products, err = get_products()
        sf = ScrollFrame(self.content)
        sf.pack(fill="both", expand=True)
        if err:
            return label(sf.inner, err, 11, fg=RED, wraplength=650, justify="left").pack(anchor="w", pady=8)
        if not products:
            return label(sf.inner, "No meals available right now.", 11, fg=MUTE).pack(anchor="w", pady=8)
        sf.inner.columnconfigure((0, 1, 2), weight=1, uniform="c")
        for i, p in enumerate(products):
            self.meal_card(sf.inner, p).grid(row=i // 3, column=i % 3, padx=7, pady=7, sticky="nsew")

    # ---------- Orders ----------
    def order_card(self, parent, o, user_id, admin=False):
        pend = o["status"] == "pending"
        card = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE, padx=14, pady=10)
        card.pack(fill="x", pady=6, padx=2)
        top = tk.Frame(card, bg=CARD)
        top.pack(fill="x")
        label(top, f"Order #{o['id']}", 12, True).pack(side="left")
        label(top, "   " + fmt_date(o["created_at"]), 9, fg=MUTE).pack(side="left")
        self.badge(top, o["status"]).pack(side="right")
        label(top, f"{o['total']:g} EGP   ", 11, True, GREEN).pack(side="right")
        if admin and o.get("customer_name"):
            label(card, f"Customer: {o['customer_name']}  ·  {o['customer_email']}", 10, fg=MUTE).pack(anchor="w")
        for it in o["items"]:
            r = tk.Frame(card, bg=CARD)
            r.pack(fill="x", pady=3)
            cat_icon(r, it["name"], 30).pack(side="left", padx=(0, 10))
            label(r, it["name"], 10, True).pack(side="left")
            label(r, f"   {it['price']:g} EGP", 9, fg=MUTE).pack(side="left")
            if pend and not admin:
                button(r, "+", lambda o=o, it=it: self.change_qty(o, it, 1), "ghost").pack(side="right")
                label(r, f" {it['quantity']} ", 11, True).pack(side="right")
                button(r, "−", lambda o=o, it=it: self.change_qty(o, it, -1), "ghost").pack(side="right")
            else:
                label(r, f"× {it['quantity']}", 10, fg=MUTE).pack(side="right")
        bar = tk.Frame(card, bg=CARD)
        bar.pack(fill="x", pady=(6, 0))
        if admin:
            label(bar, "Change status:", 9, fg=MUTE).pack(side="left")
            var = tk.StringVar(value=o["status"])
            cb = ttk.Combobox(bar, textvariable=var, values=list(STATUS), state="readonly", width=12)
            cb.pack(side="left", padx=8)
            cb.bind("<<ComboboxSelected>>",
                    lambda e, i=o["id"], v=var: self.act(update_order_status, i, v.get(), then="manage"))
        elif pend:
            button(bar, "Cancel order",
                   lambda i=o["id"]: messagebox.askyesno("Cancel order", f"Cancel order #{i}?")
                   and self.act(cancel_order, i, user_id), "red").pack(side="right")

    def change_qty(self, o, it, d):
        new = it["quantity"] + d
        if new < 1:
            return self.toast("Minimum is 1. Cancel the order instead.")
        self.act(edit_order, o["id"], self.user["id"], it["product_id"], new)

    def show_orders(self, user_id, admin):
        orders, err = get_user_orders(user_id)
        sf = ScrollFrame(self.content)
        sf.pack(fill="both", expand=True)
        if err:
            label(sf.inner, err, 11, fg=RED, wraplength=650, justify="left").pack(anchor="w", pady=8)
        elif not orders:
            label(sf.inner, "No orders found.", 11, fg=MUTE).pack(anchor="w", pady=8)
        for o in orders:
            self.order_card(sf.inner, o, user_id, admin)

    def page_orders(self):
        self.header("My Orders", "Change quantities or cancel while the order is still pending.")
        bar = tk.Frame(self.content, bg=CREAM)
        bar.pack(fill="x", pady=(0, 6))
        button(bar, "Refresh", lambda: self.go("orders"), "light").pack(side="left")
        self.show_orders(self.user["id"], admin=False)

    def page_manage(self):
        self.header("Manage Orders", "Every customer's orders, newest first. Change the status from each card.")

        search = self.order_search.get().strip()
        status = "" if self.order_status == "all" else self.order_status
        orders, counts, err = get_all_orders(status, search)

        # Status tabs with how many orders each has: All (12)  Pending (3)  Preparing (2) ...
        tabs = tk.Frame(self.content, bg=CREAM)
        tabs.pack(fill="x", pady=(0, 8))
        for key in ["all"] + list(STATUS):
            count = sum(counts.values()) if key == "all" else counts.get(key, 0)
            on = key == self.order_status
            t = button(tabs, f"{key.capitalize()} ({count})",
                       lambda k=key: self.set_order_status_tab(k), "primary" if on else "light")
            t.pack(side="left", padx=(0, 6))

        # Search by customer name, email or order number
        bar = tk.Frame(self.content, bg=CREAM)
        bar.pack(fill="x", pady=(0, 6))
        label(bar, "Search:", 10, True).pack(side="left", padx=(0, 8))
        e = entry(bar, self.order_search, width=28)
        e.pack(side="left", ipady=5)
        e.bind("<Return>", lambda ev: self.go("manage"))
        button(bar, "Search", lambda: self.go("manage")).pack(side="left", padx=8)
        button(bar, "Clear", self.clear_order_search, "ghost").pack(side="left")
        button(bar, "Refresh", lambda: self.go("manage"), "light").pack(side="left", padx=8)
        label(bar, "customer name, email or order #", 9, fg=MUTE).pack(side="left", padx=4)

        sf = ScrollFrame(self.content)
        sf.pack(fill="both", expand=True)
        if err:
            label(sf.inner, err, 11, fg=RED, wraplength=650, justify="left").pack(anchor="w", pady=8)
        elif not orders:
            label(sf.inner, "No orders match.", 11, fg=MUTE).pack(anchor="w", pady=8)
        for o in orders:
            self.order_card(sf.inner, o, o["user_id"], admin=True)

    def set_order_status_tab(self, key):
        self.order_status = key
        self.go("manage")

    def clear_order_search(self):
        self.order_search.set("")
        self.order_status = "all"
        self.go("manage")

    # ---------- Manage Products (admin) ----------
    def page_products(self):
        self.header("Manage Products", "Add, edit or delete products. Click a row to load it into the form.")

        form = tk.Frame(self.content, bg=CREAM)
        form.pack(fill="x")
        fields = {}
        layout = [("id", "Product ID", 0, 0), ("name", "Name", 0, 2), ("category", "Category", 0, 4),
                  ("price", "Price", 1, 0), ("available_quantity", "Quantity", 1, 2),
                  ("description", "Description", 1, 4)]
        for key, title, row, col in layout:
            label(form, title, 10, True, GREEN).grid(row=row, column=col, sticky="w", padx=(0, 6), pady=4)
            e = entry(form, width=8 if key == "id" else 20)
            e.grid(row=row, column=col + 1, sticky="w", padx=(0, 18), pady=4, ipady=4)
            fields[key] = e
        fields["id"].config(state="readonly")

        # Image: preview + choose / remove buttons
        label(form, "Image", 10, True, GREEN).grid(row=2, column=0, sticky="nw", padx=(0, 6), pady=4)
        img_box = tk.Frame(form, bg=CREAM)
        img_box.grid(row=2, column=1, columnspan=5, sticky="w", pady=4)
        preview = tk.Label(img_box, text="No image", width=14, height=6, bg="white", fg=MUTE,
                           highlightthickness=1, highlightbackground=LINE)
        preview.pack(side="left")
        img_side = tk.Frame(img_box, bg=CREAM)
        img_side.pack(side="left", padx=12)
        img_note = label(img_side, "PNG, JPG, GIF or WEBP, up to 5 MB", 9, fg=MUTE)

        chosen = {"path": None, "product": None}   # new file picked / product loaded in the form

        def show_preview(photo, note):
            if photo:
                preview.config(image=photo, text="", width=110, height=110)
                preview.image = photo          # keep a reference, or Tkinter drops the picture
            else:
                preview.config(image="", text="No image", width=14, height=6)
                preview.image = None
            img_note.config(text=note)

        def choose_image():
            path = filedialog.askopenfilename(
                title="Choose product image",
                filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.webp"), ("All files", "*.*")])
            if not path:
                return
            try:
                photo = make_photo(Image.open(path), 110, 110)
            except OSError:
                return messagebox.showerror("Image", "That file is not an image we can open.")
            if os.path.getsize(path) > 5 * 1024 * 1024:
                return messagebox.showerror("Image", "The image must be 5 MB or smaller.")
            chosen["path"] = path
            show_preview(photo, f"New: {os.path.basename(path)}\n(saved when you click Add New or Update)")

        def remove_image():
            if chosen["path"]:                   # picked but not uploaded yet: just forget it
                chosen["path"] = None
                p = chosen["product"]
                show_preview(load_image(p and p.get("image_url"), 110, 110), "")
                return
            p = chosen["product"]
            if not p or not p.get("image"):
                return self.toast("This product has no image.")
            if messagebox.askyesno("Remove image", f"Remove the image of {p['name']}?"):
                self.act(remove_product_image, p["id"])

        button(img_side, "Choose Image...", choose_image, "light").pack(anchor="w", pady=(0, 6))
        button(img_side, "Remove Image", remove_image, "ghost").pack(anchor="w", pady=(0, 6))
        img_note.pack(anchor="w")

        def set_form(p=None):
            fields["id"].config(state="normal")
            for key, e in fields.items():
                e.delete(0, tk.END)
                if p is not None and p.get(key) is not None:
                    e.insert(0, f"{float(p[key]):g}" if key == "price" else p[key])
            fields["id"].config(state="readonly")
            chosen["path"], chosen["product"] = None, p
            photo = load_image(p and p.get("image_url"), 110, 110)
            show_preview(photo, "" if photo or not (p and p.get("image")) else "Image file is missing on the server")

        def save_image(product_id, message):
            """Upload the chosen image (if any) after the product itself was saved."""
            if chosen["path"]:
                ok, img_msg = upload_product_image(product_id, chosen["path"])
                message = f"{message} {img_msg}" if ok else f"{message} But the image failed: {img_msg}"
            self.toast(message)
            self.go("products")

        def read_form():
            name = fields["name"].get().strip()
            try:
                price = float(fields["price"].get())
                quantity = int(fields["available_quantity"].get())
            except ValueError:
                messagebox.showerror("Error", "Price and quantity must be numbers.")
                return None
            if not name or price < 0 or quantity < 0:
                messagebox.showerror("Error", "Name is required, and price/quantity can't be negative.")
                return None
            return {"name": name, "price": price, "available_quantity": quantity,
                    "category": fields["category"].get().strip(),
                    "description": fields["description"].get().strip()}

        def selected_id():
            pid = fields["id"].get().strip()
            if not pid:
                messagebox.showwarning("Select a product", "Click a product in the table first.")
                return None
            return int(pid)

        def on_create():
            product = read_form()
            if not product:
                return
            ok, msg, new_id = create_product(product)
            if not ok:
                return self.toast(msg)
            save_image(new_id, msg)

        def on_update():
            pid = selected_id()
            product = pid and read_form()
            if not product:
                return
            ok, msg = update_product(pid, product)
            if not ok:
                return self.toast(msg)
            save_image(pid, msg)

        def on_delete():
            pid = selected_id()
            if pid and messagebox.askyesno("Delete product", f"Delete product #{pid}?"):
                self.act(delete_product, pid)

        bar = tk.Frame(self.content, bg=CREAM)
        bar.pack(fill="x", pady=10)
        button(bar, "Add New", on_create).pack(side="left", padx=(0, 6))
        button(bar, "Update", on_update, "orange").pack(side="left", padx=6)
        button(bar, "Delete", on_delete, "red").pack(side="left", padx=6)
        button(bar, "Clear", set_form, "ghost").pack(side="left", padx=6)
        button(bar, "Refresh", lambda: self.go("products"), "light").pack(side="left", padx=6)

        columns = ("ID", "Name", "Category", "Price", "Discount", "Final Price", "Quantity", "Discount Hours", "Image")
        table = ttk.Treeview(self.content, columns=columns, show="headings", height=10)
        for col in columns:
            table.heading(col, text=col)
            table.column(col, width=150 if col == "Name" else 85, anchor="center")
        table.pack(fill="both", expand=True)

        products, err = get_products()
        if err:
            self.toast(err)
        by_id = {}
        for p in products:
            by_id[str(p["id"])] = p
            table.insert("", "end", iid=str(p["id"]), values=(
                p["id"], p["name"], p.get("category") or "", f"{float(p['price']):g}",
                f"{p['discount_percentage']}%", f"{p['discounted_price']:g}", p["available_quantity"],
                f"{p['discount_start_time'][:5]} - {p['discount_end_time'][:5]}",
                "Yes" if p.get("image") else "—"))
        table.bind("<<TreeviewSelect>>",
                   lambda e: table.selection() and set_form(by_id[table.selection()[0]]))


if __name__ == "__main__":
    App().mainloop()
