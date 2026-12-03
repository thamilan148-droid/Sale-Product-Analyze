import json
import os
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)

app = Flask(__name__)
app.secret_key = "smartstock_secret_key_2026"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "products.json")

LOW_STOCK_LIMIT = 5

ADMIN_USERNAME = "shope_admin"
ADMIN_PASSWORD = "6250"

def load_data():
    if not os.path.exists(DATA_FILE):
        return {
            "products": {},
            "total_profit": 0,
            "sales_history": []
        }

    with open(DATA_FILE, "r") as file:
        data = json.load(file)

    data.setdefault("products", {})
    data.setdefault("total_profit", 0)
    data.setdefault("sales_history", [])

    return data


def save_data(data):
    temp_file = DATA_FILE + ".tmp"

    with open(temp_file, "w") as file:
        json.dump(data, file, indent=4)

    os.replace(temp_file, DATA_FILE)


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("home"))
        return function(*args, **kwargs)
    return wrapper


@app.route("/")
def home():
    if "username" in session:
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username")
    password = request.form.get("password")

    if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
        session["username"] = username
        flash("Login successful!", "success")
        return redirect(url_for("dashboard"))

    flash("Invalid username or password!", "error")
    return redirect(url_for("home"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    data = load_data()
    products = data["products"]

    total_products = len(products)
    total_quantity = sum(
        int(p.get("quantity", 0)) for p in products.values()
    )

    low_stock = sum(
        1 for p in products.values()
        if int(p.get("quantity", 0)) <= LOW_STOCK_LIMIT
    )

    stock_value = sum(
        float(p.get("purchase_price", 0)) *
        int(p.get("quantity", 0))
        for p in products.values()
    )

    return render_template(
        "dashboard.html",
        total_products=total_products,
        total_quantity=total_quantity,
        low_stock=low_stock,
        stock_value=stock_value,
        total_profit=data.get("total_profit", 0)
    )


@app.route("/products")
@login_required
def products():
    data = load_data()

    products_list = []

    for product_id, product in data["products"].items():
        products_list.append({
            "product_id": product_id,
            "name": product.get("name", ""),
            "quantity": product.get("quantity", 0),
            "purchase_price": product.get("purchase_price", 0),
            "selling_price": product.get("selling_price", 0)
        })

    return render_template(
        "products.html",
        products=products_list,
        low_stock_limit=LOW_STOCK_LIMIT
    )


@app.route("/add-product", methods=["GET", "POST"])
@login_required
def add_product():
    if request.method == "POST":
        data = load_data()

        product_id = request.form.get("product_id", "").strip()
        name = request.form.get("name", "").strip()

        try:
            quantity = int(request.form.get("quantity", 0))
            purchase_price = float(request.form.get("purchase_price", 0))
            selling_price = float(request.form.get("selling_price", 0))
        except ValueError:
            flash("Please enter valid product details!", "error")
            return redirect(url_for("add_product"))

        if not product_id or not name:
            flash("Product ID and name are required!", "error")
            return redirect(url_for("add_product"))

        if product_id in data["products"]:
            flash("Product ID already exists!", "error")
            return redirect(url_for("add_product"))

        if quantity < 0 or purchase_price < 0 or selling_price < 0:
            flash("Values cannot be negative!", "error")
            return redirect(url_for("add_product"))

        data["products"][product_id] = {
            "name": name,
            "purchase_price": purchase_price,
            "selling_price": selling_price,
            "quantity": quantity
        }

        save_data(data)
        flash("Product added successfully!", "success")
        return redirect(url_for("products"))

    return render_template("add_product.html")


@app.route("/restock/<product_id>", methods=["POST"])
@login_required
def restock_product(product_id):
    data = load_data()

    if product_id not in data["products"]:
        flash("Product not found!", "error")
        return redirect(url_for("products"))

    try:
        refill_quantity = int(request.form.get("refill_quantity", 0))
    except ValueError:
        flash("Enter a valid refill quantity!", "error")
        return redirect(url_for("products"))

    if refill_quantity <= 0:
        flash("Refill quantity must be greater than zero!", "error")
        return redirect(url_for("products"))

    product = data["products"][product_id]

    old_quantity = int(product.get("quantity", 0))
    new_quantity = old_quantity + refill_quantity

    product["quantity"] = new_quantity

    save_data(data)

    flash(
        f"{product['name']} restocked successfully! "
        f"New stock: {new_quantity}",
        "success"
    )

    return redirect(url_for("products"))


@app.route("/delete-product/<product_id>", methods=["POST"])
@login_required
def delete_product(product_id):
    data = load_data()

    if product_id in data["products"]:
        del data["products"][product_id]
        save_data(data)
        flash("Product deleted successfully!", "success")
    else:
        flash("Product not found!", "error")

    return redirect(url_for("products"))


@app.route("/sales", methods=["GET", "POST"])
@login_required
def sales():
    data = load_data()

    if request.method == "POST":
        product_id = request.form.get("product_id")
        try:
            quantity = int(request.form.get("quantity", 0))
        except ValueError:
            flash("Enter a valid quantity!", "error")
            return redirect(url_for("sales"))

        if product_id not in data["products"]:
            flash("Product not found!", "error")
            return redirect(url_for("sales"))

        product = data["products"][product_id]

        if quantity <= 0:
            flash("Quantity must be greater than zero!", "error")
            return redirect(url_for("sales"))

        if quantity > int(product["quantity"]):
            flash("Insufficient stock!", "error")
            return redirect(url_for("sales"))

        profit = (
            float(product["selling_price"]) -
            float(product["purchase_price"])
        ) * quantity

        product["quantity"] = int(product["quantity"]) - quantity
        data["total_profit"] = float(data.get("total_profit", 0)) + profit

        data["sales_history"].append({
            "product_id": product_id,
            "product_name": product["name"],
            "quantity": quantity,
            "selling_price": product["selling_price"],
            "profit": profit,
            "date": datetime.now().strftime("%d-%m-%Y %H:%M:%S")
        })

        save_data(data)
        flash("Sale completed successfully!", "success")
        return redirect(url_for("sales"))

    products_list = [
        {"product_id": pid, **product}
        for pid, product in data["products"].items()
    ]

    history = list(reversed(data.get("sales_history", [])))

    return render_template(
        "sales.html",
        products=products_list,
        history=history
    )


@app.route("/reports")
@login_required
def reports():
    data = load_data()

    stock_value = sum(
        float(p.get("purchase_price", 0)) *
        int(p.get("quantity", 0))
        for p in data["products"].values()
    )

    low_stock_products = [
        {"product_id": pid, **product}
        for pid, product in data["products"].items()
        if int(product.get("quantity", 0)) <= LOW_STOCK_LIMIT
    ]

    return render_template(
        "reports.html",
        total_profit=data.get("total_profit", 0),
        stock_value=stock_value,
        low_stock_products=low_stock_products,
        sales_history=list(reversed(data.get("sales_history", [])))
    )


if __name__ == "__main__":
    app.run(debug=True)