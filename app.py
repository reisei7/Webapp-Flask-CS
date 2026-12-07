from flask import Flask, render_template

app = Flask(__name__)


@app.route("/")
def index():
  items = [
      {"title": "Szybki start", "description": "start z Flaskiem i Jinja2."},
      {"title": "Szablony Jinja2", "description": "wspolny uklad i dziedziczenie szablonow."},
      {"title": "Pełna swoboda", "description": "formularze"},
  ]
  return render_template("index.html", page_title="Strona główna", items=items)


if __name__ == "__main__":
  app.run(debug=True)