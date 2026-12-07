from flask import Flask, redirect, render_template, request, session, url_for

app = Flask(__name__)
# Klucz wymagany do obsługi sesji (koszyka) – w wersji testowej dowolny ciąg znaków
app.secret_key = "dev-test-secret-key-zmien-na-produkcji"

PRODUCTS = [
    {
        "id": 1,
        "name": "Karta graficzna RTX 4070 Super 12GB",
        "category": "GPU",
        "price": 2799.00,
        "stock": 5,
        "specs": "12 GB GDDR6X, DLSS 3, 2x HDMI, 2x DisplayPort",
    },
    {
        "id": 2,
        "name": "Procesor AMD Ryzen 7 7800X3D",
        "category": "CPU",
        "price": 1649.00,
        "stock": 8,
        "specs": "8 rdzeni, 16 wątków, 4.2 GHz (Boost 5.0 GHz), AM5",
    },
    {
        "id": 3,
        "name": "Dysk SSD NVMe 2TB PCIe 4.0",
        "category": "Storage",
        "price": 549.00,
        "stock": 14,
        "specs": "Odczyt do 7300 MB/s, zapis do 6600 MB/s, M.2 2280",
    },
    {
        "id": 4,
        "name": "Pamięć RAM DDR5 32GB (2x16GB) 6000MHz",
        "category": "RAM",
        "price": 489.00,
        "stock": 11,
        "specs": "CL30, AMD EXPO / Intel XMP 3.0",
    },
    {
        "id": 5,
        "name": "Klawiatura mechaniczna TKL (Switch Red)",
        "category": "Peripherals",
        "price": 329.00,
        "stock": 9,
        "specs": "Hot-swap, podświetlenie RGB, USB-C",
    },
]


@app.route("/")
def index():
  selected_category = request.args.get("category", "ALL")
  if selected_category == "ALL":
    filtered_products = PRODUCTS
  else:
    filtered_products = [
        p for p in PRODUCTS if p["category"] == selected_category
    ]

  categories = sorted({p["category"] for p in PRODUCTS})
  cart = session.get("cart", {})
  cart_count = sum(cart.values())

  return render_template(
      "index.html",
      page_title="TechStore – Sprzęt komputerowy",
      products=filtered_products,
      categories=categories,
      selected_category=selected_category,
      cart_count=cart_count,
  )


@app.post("/cart/add/<int:product_id>")
def add_to_cart(product_id):
  product = next((p for p in PRODUCTS if p["id"] == product_id), None)
  if product:
    cart = session.get("cart", {})
    key = str(product_id)
    cart[key] = cart.get(key, 0) + 1
    session["cart"] = cart
  return redirect(request.referrer or url_for("index"))


@app.route("/cart")
def view_cart():
  cart = session.get("cart", {})
  cart_items = []
  total_price = 0.0

  for key, qty in cart.items():
    product = next((p for p in PRODUCTS if p["id"] == int(key)), None)
    if product:
      subtotal = product["price"] * qty
      total_price += subtotal
      cart_items.append({
          "product": product,
          "qty": qty,
          "subtotal": subtotal,
      })

  return render_template(
      "cart.html",
      page_title="Koszyk – TechStore",
      cart_items=cart_items,
      total_price=total_price,
      cart_count=sum(cart.values()),
  )


@app.post("/cart/clear")
def clear_cart():
  session["cart"] = {}
  return redirect(url_for("view_cart"))


if __name__ == "__main__":
  app.run(debug=True)