# Restaurant Backend (Flask + MySQL)

## Project structure

```
RestaurantBackend/
├── app.py              # starts the server and registers all modules
├── config.py           # MySQL settings (host, user, password, db name)
├── db.py               # get_connection() - the database connection
├── database.sql        # creates resturant_db and its tables
├── requirements.txt    # Python packages
└── modules/
    ├── products/routes.py   # /api/products  (create_product is done)
    ├── orders/routes.py     # /api/orders
    ├── users/routes.py      # /api/users
    └── admin/routes.py      # /api/admin
```

## How to run

1. Install MySQL (MySQL Server + MySQL Workbench).
2. Open `database.sql` in Workbench and run it. This creates `resturant_db` and its tables.
3. Put your MySQL password in `config.py`.
4. Install the packages: `pip install -r requirements.txt`
5. Test the connection: `python db.py`
6. If your database was created from an older `database.sql`, update it: `python migrate_db.py` (safe to run more than once)
7. Start the server: `python app.py` (it runs at http://127.0.0.1:5000)
8. Start the desktop app (in a second terminal): `python lastbite_app.py`
   - Customers: browse meals, order, edit or cancel pending orders
   - Admins (`role = 'admin'` in the `users` table): see all orders (filter by status, search by customer) and change their status; add/edit/delete products and their images
   - Product images are saved in `uploads/products/` and served at `http://127.0.0.1:5000/uploads/products/<file>`

## Try create_product

Send a `POST` request to `http://127.0.0.1:5000/api/products` with this JSON body (Postman or Thunder Client works):

```json
{ "name": "Margherita Pizza", "price": 120, "description": "Cheese and tomato", "category": "Pizza" }
```

If it works, you get status `201` and the new product with its `id`.

## Connecting a frontend

The backend and the frontend are two separate programs. They talk over HTTP with JSON:

```
Frontend (HTML/JS, React...)  --- fetch() / JSON --->  Flask API (port 5000)  --->  MySQL
                              <--- JSON response ----
```

1. Keep the backend running (`python app.py`).
2. In the frontend, call the API with `fetch`:

```html
<form id="productForm">
  <input id="name" placeholder="Name" required>
  <input id="price" type="number" placeholder="Price" required>
  <input id="category" placeholder="Category">
  <button type="submit">Add product</button>
</form>
<p id="result"></p>

<script>
const API_URL = "http://127.0.0.1:5000/api";

document.getElementById("productForm").addEventListener("submit", async (e) => {
  e.preventDefault();

  const response = await fetch(`${API_URL}/products`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: document.getElementById("name").value,
      price: document.getElementById("price").value,
      category: document.getElementById("category").value,
    }),
  });

  const data = await response.json();
  document.getElementById("result").textContent =
    response.ok ? `Created product #${data.product.id}` : data.error;
});
</script>
```

3. Open the HTML page with VS Code's **Live Server** (don't double-click the file).

Some rules to remember:
- **CORS** is already turned on in `app.py` (`CORS(app)`). Without it, the browser blocks requests from the frontend to the backend.
- Always send `Content-Type: application/json` and use `JSON.stringify(...)` on the body.
- Check `response.ok` (or the status code) to tell success from errors.
- Put the API address in one constant (`API_URL`), so you only change it in one place.
- For React, Vue or Angular, the `fetch` call is the same. Put it inside your component or a small `api.js` file.
