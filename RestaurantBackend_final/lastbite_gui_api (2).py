import re
import string
import tkinter as tk
from tkinter import messagebox
import requests   # مكتبة بتبعت طلبات HTTP للباك إند (pip install requests)

# ---------------------------------------------------------
# عنوان الباك إند (BaseURL) - لو اتغير نغيره هنا بس
# ---------------------------------------------------------
BASE_URL = "http://127.0.0.1:5000"

# حجم كل النوافذ
WIDTH = 800
HEIGHT = 600

# ---------------------------------------------------------
# الألوان والخط (نفس ألوان تصميم LastBite)
# ---------------------------------------------------------
GREEN = "#1F5C3A"
LIGHT_GREEN = "#C8E0A8"
CREAM = "#F7F3E8"
WHITE = "#FFFFFF"
ORANGE = "#F29A38"
RED = "#C0392B"
GRAY = "#7A7A7A"
FONT = "Segoe UI"


# ---------------------------------------------------------
# دوال النوافذ (الحجم، النص، الانتقال بين الخطوات)
# ---------------------------------------------------------
# بتخلي النافذة 800x600 وفي نص الشاشة بالظبط
def center_window(win):
    x = (win.winfo_screenwidth() - WIDTH) // 2     # نص عرض الشاشة - نص عرض النافذة
    y = (win.winfo_screenheight() - HEIGHT) // 2
    win.geometry(f"{WIDTH}x{HEIGHT}+{x}+{y}")


# بتفتح نافذة جديدة وبتخبي اللي قبلها، فيبقى على الشاشة نافذة واحدة بس
def new_window(parent, title):
    parent.withdraw()                    # نخفي النافذة القديمة
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=CREAM)
    win.resizable(False, False)
    center_window(win)
    # لو المستخدم قفل النافذة بعلامة X يرجع للنافذة اللي قبلها
    win.protocol("WM_DELETE_WINDOW", lambda: go_back(win, parent))
    return win


# بتقفل النافذة الحالية وبترجّع اللي قبلها
def go_back(win, parent):
    win.destroy()
    parent.deiconify()


# ---------------------------------------------------------
# دوال التحقق من البيانات
# ---------------------------------------------------------
# الإيميل لازم فيه @ وينتهي بـ .com (مثال: sara@gmail.com)
def is_valid_email(email):
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.com", email) is not None


# بترجّع رسالة الخطأ لو الباسورد ضعيف، أو None لو الباسورد تمام
def check_password(password):
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if not any(c.isalpha() for c in password):
        return "Password must contain at least one letter."
    if not any(c in string.punctuation for c in password):
        return "Password must contain at least one symbol (like @ # ! $)."
    return None


# ---------------------------------------------------------
# دوال مساعدة للتصميم
# ---------------------------------------------------------
# بتعمل زرار بنفس الشكل في كل البرنامج
def make_button(parent, text, command, bg=GREEN, fg=WHITE, width=20):
    return tk.Button(
        parent, text=text, command=command, bg=bg, fg=fg,
        font=(FONT, 11, "bold"), relief="flat", cursor="hand2",
        width=width, pady=6, activebackground=LIGHT_GREEN,
    )


# بتعمل عنوان (Label) + خانة كتابة (Entry) + ملاحظة صغيرة (hint) وترجّع الخانة
def make_field(parent, label, show="", hint=""):
    tk.Label(parent, text=label, bg=CREAM, fg=GREEN, anchor="w",
             font=(FONT, 10, "bold")).pack(fill="x")
    entry = tk.Entry(parent, width=36, font=(FONT, 11), show=show)
    entry.pack(pady=(0, 2 if hint else 10), ipady=4)
    if hint:
        tk.Label(parent, text=hint, bg=CREAM, fg=GRAY, anchor="w",
                 font=(FONT, 9)).pack(fill="x", pady=(0, 10))
    return entry


# ---------------------------------------------------------
# send_request()  (بدل get_db_connection)
# الـ GUI مبقاش يفتح الداتا بيز بنفسه، الباك إند هو اللي بيعمل ده.
# الدالة دي هي الوحيدة اللي بتكلم الباك إند، وكل الشاشات بتستخدمها.
# بترجّع: (نجح؟ , الرد على شكل dictionary)
# ---------------------------------------------------------
def send_request(method, path, data=None):
    try:
        # method = "GET" أو "POST" ... و json=data بتحوّل الداتا لـ JSON لوحدها
        response = requests.request(method, BASE_URL + path, json=data, timeout=5)
    except requests.exceptions.ConnectionError:
        return False, {"error": "Can't reach the server.\nMake sure the backend is running (python app.py)."}
    except requests.exceptions.RequestException:
        return False, {"error": "The request failed. Please try again."}

    # الـ API ده لسه متعملش في الباك إند
    if response.status_code in (404, 405):
        return False, {"error": "This feature is not ready in the backend yet."}

    try:
        result = response.json()     # نحوّل رد الباك من JSON لـ dictionary
    except ValueError:
        return False, {"error": "The server sent an unexpected response."}

    return response.ok, result       # response.ok = True لو الكود 200 أو 201 ...


# ---------------------------------------------------------
# 2. users_home()
# الصفحة اللي بتفتح بعد تسجيل الدخول
# ---------------------------------------------------------
def users_home(parent, name):
    home = new_window(parent, "LastBite - Home")

    # شريط أخضر في الأعلى فيه اسم المشروع
    header = tk.Frame(home, bg=GREEN)
    header.pack(fill="x")
    tk.Label(header, text="💚 LastBite", bg=GREEN, fg=WHITE,
             font=(FONT, 16, "bold")).pack(pady=12)

    tk.Label(home, text=f"Hello, {name}! 👋", bg=CREAM, fg=GREEN,
             font=(FONT, 28, "bold")).pack(pady=(100, 5))
    tk.Label(home, text="Let's rescue more meals together.", bg=CREAM, fg=GRAY,
             font=(FONT, 12)).pack()

    # صندوق أخضر فاتح فيه رسالة المشروع
    box = tk.Frame(home, bg=LIGHT_GREEN, padx=20, pady=12)
    box.pack(pady=30)
    tk.Label(box, text="🌿 Reducing food waste and spreading kindness",
             bg=LIGHT_GREEN, fg=GREEN, font=(FONT, 11, "bold")).pack()

    # تسجيل الخروج بيقفل الصفحة ويرجّع النافذة الرئيسية
    make_button(home, "Logout", lambda: go_back(home, parent), bg=RED, width=14).pack()


# ---------------------------------------------------------
# 3. test_db()
# بتجرب الاتصال بالباك إند (GET /) وبتعرض الرد
# ---------------------------------------------------------
def test_db():
    ok, result = send_request("GET", "/")
    if ok:
        messagebox.showinfo("Connection Test", result.get("message", "Connected successfully."))
    else:
        messagebox.showerror("Connection Test", result["error"])


# ---------------------------------------------------------
# 4. register()
# نافذة إنشاء حساب جديد
# ---------------------------------------------------------
def register(parent):
    win = new_window(parent, "Register")

    tk.Label(win, text="💚 LastBite", bg=CREAM, fg=GREEN,
             font=(FONT, 24, "bold")).pack(pady=(30, 0))
    tk.Label(win, text="Create Account", bg=CREAM, fg=GREEN,
             font=(FONT, 16, "bold")).pack(pady=(5, 20))

    # الخانات جوه إطار (Frame) عشان تبقى في النص ومترتبة
    form = tk.Frame(win, bg=CREAM)
    form.pack()
    name_entry = make_field(form, "Full Name")
    email_entry = make_field(form, "Email Address", hint="Must contain @ and end with .com")
    pass_entry = make_field(form, "Password", show="*",   # show="*" بتخفي الباسورد
                            hint="At least 8 characters, with a letter and a symbol")

    def save_user():
        # 1) ناخد اللي المستخدم كتبه ونحطه في dictionary (ده شكل الـ JSON)
        data = {
            "name": name_entry.get().strip(),
            "email": email_entry.get().strip().lower(),
            "password": pass_entry.get(),
        }

        # 2) نتأكد إن كل الخانات مليانة
        if "" in data.values():
            messagebox.showwarning("Missing data", "Please fill in all fields.")
            return

        # 3) نتأكد إن الإيميل والباسورد بالشروط المطلوبة
        if not is_valid_email(data["email"]):
            messagebox.showwarning("Invalid email", "Email must contain @ and end with .com")
            return
        password_error = check_password(data["password"])
        if password_error:
            messagebox.showwarning("Weak password", password_error)
            return

        # 4) نبعت الداتا للباك إند (POST = إضافة حاجة جديدة)
        ok, result = send_request("POST", "/api/users/register", data)

        # 5) الباك بيرد، ونعرض النتيجة
        if ok:
            messagebox.showinfo("Account created", result.get("message", "Account created successfully."))
            go_back(win, parent)       # نرجع للنافذة الرئيسية
        else:
            messagebox.showerror("Register", result.get("error", "Something went wrong."))

    make_button(win, "Create Account", save_user, width=30).pack(pady=(10, 8))
    make_button(win, "← Back", lambda: go_back(win, parent), bg=WHITE, fg=GREEN, width=30).pack()


# ---------------------------------------------------------
# 5. login()
# نافذة تسجيل الدخول، بتبعت الإيميل والباسورد للباك إند يتحقق منهم
# ---------------------------------------------------------
def login(parent):
    win = new_window(parent, "Login")

    tk.Label(win, text="💚 LastBite", bg=CREAM, fg=GREEN,
             font=(FONT, 24, "bold")).pack(pady=(40, 0))
    tk.Label(win, text="Welcome Back!", bg=CREAM,
             font=(FONT, 16, "bold")).pack(pady=(10, 0))
    tk.Label(win, text="Log in to continue", bg=CREAM, fg=GRAY).pack(pady=(0, 25))

    form = tk.Frame(win, bg=CREAM)
    form.pack()
    email_entry = make_field(form, "Email Address")
    pass_entry = make_field(form, "Password", show="*")

    def check_login():
        data = {
            "email": email_entry.get().strip().lower(),
            "password": pass_entry.get(),
        }
        if "" in data.values():
            messagebox.showwarning("Missing data", "Please enter your email and password.")
            return

        ok, result = send_request("POST", "/api/users/login", data)

        if ok:
            name = result.get("user", {}).get("name", "")
            win.destroy()                  # نقفل نافذة اللوجين (والرئيسية متخبية)
            users_home(parent, name)       # ونفتح الصفحة الرئيسية للمستخدم
        else:
            messagebox.showerror("Login", result.get("error", "Wrong email or password."))

    make_button(win, "Login", check_login, width=30).pack(pady=(10, 8))
    make_button(win, "← Back", lambda: go_back(win, parent), bg=WHITE, fg=GREEN, width=30).pack()


# ---------------------------------------------------------
# النافذة الرئيسية للبرنامج
# ---------------------------------------------------------
root = tk.Tk()
root.title("LastBite")
root.configure(bg=CREAM)
root.resizable(False, False)
center_window(root)

tk.Label(root, text="💚", bg=CREAM, font=(FONT, 50)).pack(pady=(40, 0))
tk.Label(root, text="Last", bg=CREAM, fg=GREEN, font=(FONT, 34, "bold")).pack()
tk.Label(root, text="Bite", bg=CREAM, fg=ORANGE, font=(FONT, 34, "bold")).pack()
tk.Label(root, text="Save Food. Save Money.", bg=CREAM, fg=GREEN,
         font=(FONT, 13, "bold")).pack(pady=(5, 25))

make_button(root, "Login", lambda: login(root)).pack(pady=5)
make_button(root, "Register", lambda: register(root), bg=WHITE, fg=GREEN).pack(pady=5)
make_button(root, "Test Connection", test_db, bg=ORANGE).pack(pady=5)

root.mainloop()
