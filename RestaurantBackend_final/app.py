import os

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from modules.admin.routes import admin_bp
from modules.orders.routes import orders_bp
from modules.products.routes import products_bp
from modules.users.routes import users_bp

app = Flask(__name__)
CORS(app)  # allows the frontend (another port/domain) to call this API
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # uploads (product images) up to 5 MB

UPLOADS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")

# Each module has its own URL prefix
app.register_blueprint(products_bp, url_prefix="/api/products")
app.register_blueprint(orders_bp, url_prefix="/api/orders")
app.register_blueprint(users_bp, url_prefix="/api/users")
app.register_blueprint(admin_bp, url_prefix="/api/admin")


@app.route("/")
def home():
    return jsonify({"message": "Restaurant API is running"})


# Serves uploaded files, e.g. /uploads/products/abc123.jpg
@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOADS_DIR, filename)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
