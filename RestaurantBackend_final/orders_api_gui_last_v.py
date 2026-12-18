import json
import time
import tkinter as tk
import urllib.error
import urllib.request
from datetime import datetime
from tkinter import ttk
 
BASE_URL = "http://127.0.0.1:5000"   
USER_ID = 1                          
TIMEOUT = 6                          

def api(method, path, body=None):

    req = urllib.request.Request(
        BASE_URL + path, method=method,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw, code = r.read().decode("utf-8") or "{}", r.status
    except urllib.error.HTTPError as e:         
        raw, code = e.read().decode("utf-8", "replace"), e.code
    except (urllib.error.URLError, OSError):    
        return False, None, f"Cannot reach the server at {BASE_URL}. Is the Flask app running?"
    try:
        data = json.loads(raw)
    except ValueError:
        data = None
    msg = ""
    if isinstance(data, dict):
        msg = str(data.get("message") or data.get("error") or data.get("msg") or "")
    ok = 200 <= code < 300 and not (isinstance(data, dict) and data.get("success") is False)
    return ok, data, msg or ("" if ok else f"Server returned {code}.")


def orders_home():
    ok, _, msg = api("GET", "/api/orders")
    return ok, msg or ("Orders module is ready." if ok else "Orders module is not ready.")


def create_order(user_id, items):

    ok, _, msg = api("POST", "/api/orders", {"user_id": user_id, "items": items})
    return ok, msg or ("Order placed." if ok else "Could not create the order.")


def get_user_data(user_id):
    ok, data, msg = api("GET", f"/api/orders/user/{user_id}")
    if not ok:
        return [], msg
    if isinstance(data, dict):                   
        data = data.get("orders", data.get("data", []))
    return [normalize_order(o) for o in (data or []) if isinstance(o, dict)], ""


def cancel_order(order_id, user_id):
    ok, _, msg = api("DELETE", f"/api/orders/{order_id}", {"user_id": user_id})
    return ok, msg or ("Order cancelled." if ok else "Could not cancel the order.")


def edit_order(order_id, user_id, product_id, new_quantity):
    ok, _, msg = api("PUT", f"/api/orders/items/{order_id}",
                     {"user_id": user_id, "product_id": product_id, "new_quantity": new_quantity})
    return ok, msg or ("Order updated." if ok else "Could not update the order.")


def update_order_status(order_id, new_status):
   
    ok, _, msg = api("PUT", f"/api/orders/{order_id}/status", {"status": new_status})
    return ok, msg or (f"Order #{order_id} is now {new_status}." if ok else "Could not change the status.")


def normalize_order(o):
    
    items = o.get("items") or []
    if isinstance(items, str):                   
        try:
            items = json.loads(items)
        except ValueError:
            items = []
    norm = []
    for it in items:
        pid = it.get("product_id", it.get("id"))
        price = it.get("unit_price", it.get("price", it.get("final_price", 0))) or 0
        norm.append({"product_id": pid, "category": it.get("category", ""),
                     "name": it.get("name") or it.get("product_name") or f"Product #{pid}",
                     "quantity": int(it.get("quantity", it.get("qty", 1)) or 1), "price": float(price)})
    total = o.get("total_price", o.get("total", o.get("total_amount")))
    if total is None:
        total = sum(i["price"] * i["quantity"] for i in norm)
    return {"id": o.get("id", o.get("order_id")), "status": str(o.get("status", "pending")).lower(),
            "total": float(total), "created_at": o.get("created_at"), "items": norm}


def fmt_date(v):
    try:
        d = datetime.fromtimestamp(v) if isinstance(v, (int, float)) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return d.strftime("%b %d, %H:%M")
    except (ValueError, TypeError, OSError):
        return str(v or "")[:16]


_now = int(time.time())
SAMPLE_PRODUCTS = [
    {"id": i, "name": n, "category": c, "price": p, "discount": d, "quantity": q, "expiry": _now + h * 3600,
     "description": ds, "owner": "Nile Kitchen"}
    for i, (n, c, p, d, q, h, ds) in enumerate([
        ("Creamy Pasta", "Pasta", 120, 40, 8, 2, "Penne in white sauce with chicken"),
        ("Salad Box", "Salad", 80, 35, 5, 3, "Fresh veggies with lemon dressing"),
        ("Pizza Slices", "Pizza", 60, 50, 12, 4, "Margherita, 2 slices per portion"),
        ("Grilled Chicken Box", "Grill", 150, 45, 4, 5, "Half chicken, rice and salad"),
        ("Butter Croissants", "Bakery", 50, 60, 10, 6, "Baked this morning, bag of 3")], 1)]


def apply_discount(price, pct): return round(price * (1 - pct / 100))


def convert_to_time(ts):
    d = datetime.fromtimestamp(ts)
    day = "Today" if d.date() == datetime.now().date() else "Tomorrow"
    return f"{day} {d.strftime('%I:%M %p').lstrip('0')}"


def time_left(ts):
    m = max(0, int((ts - time.time()) // 60))
    return f"{m // 60}h {m % 60}m left"

GREEN, GREEN2, LEAF = "#1f5a3a", "#2f7a50", "#dcebc8"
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


def logo(parent, size=17):
    f = tk.Frame(parent, bg=parent["bg"])
    c = tk.Canvas(f, width=26, height=26, bg=parent["bg"], highlightthickness=0)
    c.create_polygon(4, 22, 4, 12, 14, 3, 23, 4, 22, 14, 12, 23, smooth=True, fill="#8fbf6a", outline="")
    c.create_line(7, 20, 19, 7, fill=GREEN, width=2)
    c.pack(side="left")
    label(f, " LastBite", size, True, "white", family=SERIF).pack(side="left")
    return f


def button(parent, text, cmd, kind="primary"):
    bg, fg = {"primary": (GREEN, "white"), "orange": (ORANGE, "#2b1700"), "red": (RED, "white"),
              "ghost": (parent["bg"], GREEN), "light": (LEAF, GREEN)}[kind]
    b = tk.Label(parent, text=text, bg=bg, fg=fg, font=(FONT, 10, "bold"), padx=16, pady=8, cursor="hand2")
    if kind == "ghost":
        b.config(highlightthickness=2, highlightbackground=GREEN)
    b.bind("<Button-1>", lambda e: cmd())
    return b


def entry(parent, var, show=None, width=30):
    return tk.Entry(parent, textvariable=var, show=show, width=width, relief="flat", bg="white", fg=INK,
                    font=(FONT, 11), highlightthickness=1, highlightbackground=LINE,
                    highlightcolor=GREEN, insertbackground=INK)


def field(parent, title, var, show=None):
    label(parent, title, 10, True).pack(anchor="w", pady=(8, 2))
    entry(parent, var, show).pack(fill="x", ipady=6)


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

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("LastBite - Orders")
        self.geometry("1120x720")
        self.minsize(960, 620)
        self.configure(bg=CREAM)
        self.is_admin, self.page, self.body, self._toast = False, "meals", None, None
        self.admin_uid = tk.StringVar(value=str(USER_ID))    
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_all(ev, self.on_wheel)
        
        self.go("meals")
        self.after(400, lambda: self.toast(orders_home()[1]))  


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
        if self._toast:
            self._toast.destroy()
        t = self._toast = tk.Label(self, text=msg, bg=INK, fg="white", font=(FONT, 11), padx=18, pady=10)
        t.place(relx=0.5, rely=0.96, anchor="s")
        self.after(3200, lambda: t.winfo_exists() and t.destroy())

    def act(self, fn, *args, then=None):
       
        ok, msg = fn(*args)
        self.toast(msg)
        if ok:
            self.go(then or self.page)

   
    def go(self, page):
        self.page = page
        self.reset()
        side = tk.Frame(self.body, bg=GREEN, width=215)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo(side, 17).pack(anchor="w", padx=18, pady=(22, 18))
        items = [("meals", "Available Meals"), ("manage", "Manage Orders") if self.is_admin else ("orders", "My Orders")]
        
        for key, text in items:
            on = key == page
            n = label(side, "   " + text, 11, on, "#14361f" if on else "white", bg=LEAF if on else GREEN,
                      anchor="w", pady=10, cursor="hand2")
            n.pack(fill="x", padx=10, pady=2)
            n.bind("<Button-1>", lambda e, k=key: self.go(k))
        out = label(side, "   Switch to " + ("User" if self.is_admin else "Admin"), 11, fg="white", anchor="w",
                    pady=10, cursor="hand2")
        out.pack(side="bottom", fill="x", padx=10, pady=14)
        out.bind("<Button-1>", lambda e: self.switch_role())
        self.content = tk.Frame(self.body, bg=CREAM)
        self.content.pack(side="left", fill="both", expand=True, padx=32, pady=24)
        {"meals": self.page_meals, "orders": self.page_orders, "manage": self.page_manage}[page]()

    def switch_role(self):
        
        self.is_admin = not self.is_admin
        self.go("manage" if self.is_admin else "meals")

    def header(self, title, sub):
        label(self.content, title, 24, True, GREEN, family=SERIF).pack(anchor="w")
        label(self.content, sub, 11, fg=MUTE).pack(anchor="w", pady=(0, 12))

    def badge(self, parent, status):
        bg, fg = STATUS.get(status, ("#e5e3dc", "#444444"))
        return tk.Label(parent, text=status.capitalize(), bg=bg, fg=fg, font=(FONT, 9, "bold"), padx=12, pady=3)


    def meal_card(self, parent, p):
        c = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        top = tk.Frame(c, bg=LEAF)
        top.pack(fill="x")
        cat_icon(top, p["category"], 56).pack(pady=14)
        b = tk.Frame(c, bg=CARD, padx=12, pady=10)
        b.pack(fill="both", expand=True)
        label(b, p["name"], 12, True, family=SERIF).pack(anchor="w")
        label(b, p["owner"], 9, fg=MUTE).pack(anchor="w")
        label(b, f"Pick up by {convert_to_time(p['expiry'])}", 9, True, RED).pack(anchor="w")
        label(b, time_left(p["expiry"]), 9, fg=RED).pack(anchor="w")
        label(b, p["description"], 9, fg=MUTE, wraplength=230, justify="left").pack(anchor="w")
        pr = tk.Frame(b, bg=CARD)
        pr.pack(anchor="w", pady=6)
        label(pr, f"{apply_discount(p['price'], p['discount'])} EGP", 14, True, GREEN).pack(side="left")
        tk.Label(pr, text=f" {p['price']:g} ", font=(FONT, 10, "overstrike"), fg=MUTE, bg=CARD).pack(side="left")
        tk.Label(pr, text=f"-{p['discount']}%", bg=ORANGE, fg="#2b1700", font=(FONT, 8, "bold"), padx=6).pack(side="left", padx=4)
        if not self.is_admin:
            button(b, "Order", lambda pid=p["id"]: self.act(
                create_order, USER_ID, [{"product_id": pid, "quantity": 1}], then="orders")).pack(fill="x")
        return c

    def page_meals(self):
        self.header("Available Meals", "Pick a meal and rescue it before it expires.")
        grid = tk.Frame(self.content, bg=CREAM)
        sf = ScrollFrame(self.content)
        sf.pack(fill="both", expand=True)
        sf.inner.columnconfigure((0, 1, 2), weight=1, uniform="c")
        for i, p in enumerate(SAMPLE_PRODUCTS):
            self.meal_card(sf.inner, p).grid(row=i // 3, column=i % 3, padx=7, pady=7, sticky="nsew")

    
    def order_card(self, parent, o, admin=False):
        pend = o["status"] == "pending"
        card = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE, padx=14, pady=10)
        card.pack(fill="x", pady=6, padx=2)
        top = tk.Frame(card, bg=CARD)
        top.pack(fill="x")
        label(top, f"Order #{o['id']}", 12, True).pack(side="left")
        label(top, "   " + fmt_date(o["created_at"]), 9, fg=MUTE).pack(side="left")
        self.badge(top, o["status"]).pack(side="right")
        label(top, f"{o['total']:g} EGP   ", 11, True, GREEN).pack(side="right")
        for it in o["items"]:
            r = tk.Frame(card, bg=CARD)
            r.pack(fill="x", pady=3)
            cat_icon(r, it["category"] or it["name"], 30).pack(side="left", padx=(0, 10))
            label(r, it["name"], 10, True).pack(side="left")
            label(r, f"   {it['price']:g} EGP", 9, fg=MUTE).pack(side="left")
            if pend and not admin:
                button(r, "+", lambda o=o, it=it: self.change_qty(o, it, 1), "ghost").pack(side="right")
                label(r, f" {it['quantity']} ", 11, True).pack(side="right")
                button(r, "−", lambda o=o, it=it: self.change_qty(o, it, -1), "ghost").pack(side="right")
            else:
                label(r, f"× {it['quantity']}", 10, fg=MUTE).pack(side="right")
        if admin:                                               
            bar = tk.Frame(card, bg=CARD)
            bar.pack(fill="x", pady=(6, 0))
            label(bar, "Change status:", 9, fg=MUTE).pack(side="left")
            var = tk.StringVar(value=o["status"])
            cb = ttk.Combobox(bar, textvariable=var, values=list(STATUS), state="readonly", width=12)
            cb.pack(side="left", padx=8)
            cb.bind("<<ComboboxSelected>>", lambda e, i=o["id"], v=var: self.act(update_order_status, i, v.get(), then="manage"))
        elif pend:                                             
            bar = tk.Frame(card, bg=CARD)
            bar.pack(fill="x", pady=(6, 0))
            button(bar, "Cancel order", lambda i=o["id"]: self.act(cancel_order, i, USER_ID), "red").pack(side="right")

    def change_qty(self, o, it, d):                             
        new = it["quantity"] + d
        if new < 1:
            return self.toast("Minimum is 1. Cancel the order instead.")
        self.act(edit_order, o["id"], USER_ID, it["product_id"], new)

    def show_orders(self, uid, admin):
        orders, err = get_user_data(uid)
        sf = ScrollFrame(self.content)
        sf.pack(fill="both", expand=True)
        if err:
            label(sf.inner, err, 11, fg=RED, wraplength=650, justify="left").pack(anchor="w", pady=8)
        elif not orders:
            label(sf.inner, "No orders found.", 11, fg=MUTE).pack(anchor="w", pady=8)
        for o in orders:
            self.order_card(sf.inner, o, admin)

   
    def page_orders(self):
        self.header("My Orders", "Change quantities or cancel while the order is still pending.")
        bar = tk.Frame(self.content, bg=CREAM)
        bar.pack(fill="x", pady=(0, 6))
        button(bar, "Refresh", lambda: self.go("orders"), "light").pack(side="left")
        self.show_orders(USER_ID, admin=False)

    
    def page_manage(self):
        self.header("Manage Orders", "Load a customer's orders, then change their status.")
        bar = tk.Frame(self.content, bg=CREAM)
        bar.pack(fill="x", pady=(0, 6))
        label(bar, "Customer user ID:", 10, True).pack(side="left", padx=(0, 8))
        entry(bar, self.admin_uid, width=8).pack(side="left", ipady=5)
        button(bar, "Load", lambda: self.go("manage"), "primary").pack(side="left", padx=8)
       
       
        uid = self.admin_uid.get().strip()
        if uid.isdigit():
            self.show_orders(int(uid), admin=True)
        else:
            label(self.content, "Enter a numeric user ID.", 11, fg=RED).pack(anchor="w", pady=8)



if __name__ == "__main__":
    App().mainloop()
