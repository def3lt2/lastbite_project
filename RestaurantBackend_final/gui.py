import tkinter as tk
from tkinter import ttk, messagebox
import requests

# Backend address (run: python app.py).
API_URL = "http://127.0.0.1:5000/api/products"


# Sends a request to the backend; returns the JSON reply, or None on error.
def api(method, url, **kwargs):
    try:
        response = requests.request(method, url, timeout=10, **kwargs)
        data = response.json()
    except (requests.RequestException, ValueError):
        messagebox.showerror("Error", "Cannot reach the server. Is app.py running?")
        return None
    if not response.ok:
        messagebox.showerror("Error", data.get("error", "Request failed"))
        return None
    return data


# 1. Reads and checks the input fields.
def read_form():
    name = name_entry.get().strip()
    try:
        price = float(price_entry.get())
        quantity = int(quantity_entry.get())
    except ValueError:
        messagebox.showerror("Error", "Enter valid numbers")
        return None
    if not name or price < 0 or quantity < 0:
        messagebox.showerror("Error", "Check product information")
        return None
    return {"name": name, "price": price, "available_quantity": quantity}


# Returns the URL of the product whose ID is typed in.
def product_url():
    product_id = id_entry.get().strip()
    if not product_id.isdigit():
        messagebox.showerror("Error", "Enter a valid product ID")
        return None
    return f"{API_URL}/{product_id}"


# 3. Creates a new product.
def create_product():
    product = read_form()
    if product and api("POST", API_URL, json=product):
        get_all_products()
        messagebox.showinfo("Success", "Product added")


# 4. Displays all products in the table.
def get_all_products():
    data = api("GET", API_URL)
    if data is None:
        return
    table.delete(*table.get_children())
    for p in data["products"]:
        table.insert("", "end", values=(
            p["id"], p["name"], float(p["price"]), p["discount_percentage"],
            p["discounted_price"], p["available_quantity"],
            f'{p["discount_start_time"][:5]} - {p["discount_end_time"][:5]}'
        ))


# 5. Finds a product by ID and fills the input fields.
def get_product():
    url = product_url()
    data = url and api("GET", url)
    if not data:
        return
    p = data["product"]
    for entry, value in zip(
        [name_entry, price_entry, quantity_entry],
        [p["name"], float(p["price"]), p["available_quantity"]]
    ):
        entry.delete(0, tk.END)
        entry.insert(0, value)


# 6. Updates the product that matches the entered ID.
def updated_product():
    url = product_url()
    product = url and read_form()
    if product and api("PUT", url, json=product):
        get_all_products()
        messagebox.showinfo("Success", "Product updated")


# 7. Deletes a product using its ID.
def delete_product():
    url = product_url()
    if url and api("DELETE", url):
        get_all_products()
        messagebox.showinfo("Success", "Product deleted")


# -------------------- GUI --------------------
root = tk.Tk()
root.title("Last Bite - Product Management")
root.geometry("900x590")
root.configure(bg="#F5F5F0")

tk.Label(
    root, text="Last Bite - Product Management",
    font=("Arial", 22, "bold"), bg="#F5F5F0", fg="#2E7D32"
).pack(pady=15)

form = tk.Frame(root, bg="#F5F5F0")
form.pack()

# Create labels and input boxes.
labels = ["Product ID", "Name", "Price", "Quantity"]
entries = []
for row, label in enumerate(labels):
    tk.Label(form, text=label, bg="#F5F5F0").grid(
        row=row, column=0, padx=10, pady=5, sticky="w"
    )
    box = tk.Entry(form, width=25)
    box.grid(row=row, column=1, padx=10, pady=5)
    entries.append(box)

id_entry, name_entry, price_entry, quantity_entry = entries

# Create buttons for the seven product operations.
buttons = tk.Frame(root, bg="#F5F5F0")
buttons.pack(pady=15)
actions = [
    ("Create Product", create_product),
    ("View All", get_all_products),
    ("Search", get_product),
    ("Update", updated_product),
    ("Delete", delete_product)
]
for col, (label, action) in enumerate(actions):
    tk.Button(
        buttons, text=label, command=action, width=14,
        bg="#2E7D32", fg="white"
    ).grid(row=0, column=col, padx=4)

# Table displays product details.
columns = ("ID", "Name", "Price", "Discount", "Final Price", "Quantity", "Discount Hours")
table = ttk.Treeview(root, columns=columns, show="headings", height=10)
for col in columns:
    table.heading(col, text=col)
    table.column(col, width=115, anchor="center")
table.pack(fill="x", padx=15, pady=15)

get_all_products()
root.mainloop()
