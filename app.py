import os
import sqlite3
from pathlib import Path
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "student-secret-key")

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "bioenergy.db"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)

    if db is not None:
        db.close()


def init_db():
    DB_PATH.parent.mkdir(exist_ok=True)

    db = sqlite3.connect(DB_PATH)
    cursor = db.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            short_text TEXT NOT NULL,
            full_text TEXT NOT NULL
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM articles")
    count = cursor.fetchone()[0]

    if count == 0:
        articles = [
            (
                "Что такое биоэнергетика",
                "Основы",
                "Краткое описание идеи внутренней энергии и личного ресурса.",
                "В этом учебном проекте биоэнергетика рассматривается как набор практик для наблюдения за состоянием, дыханием, вниманием и уровнем внутреннего ресурса. Такой подход можно использовать для личной организации дня, отдыха и концентрации."
            ),
            (
                "Энергетическая гигиена",
                "Практики",
                "Простые действия для уменьшения информационного шума.",
                "Энергетическая гигиена помогает снизить перегрузку. Например, можно выключить лишние уведомления, сделать паузу, записать мысли и вернуться к основной задаче."
            ),
            (
                "Фокус внимания",
                "Концентрация",
                "Как выбрать главное действие и не распыляться.",
                "Фокус внимания помогает не тратить силы на большое количество задач одновременно. Один простой способ — выбрать одно главное дело на ближайшие 25 минут."
            ),
            (
                "Вечернее восстановление",
                "Восстановление",
                "Мягкое завершение дня и снижение напряжения.",
                "Вечернее восстановление можно начать с короткого ритуала: приглушить свет, отложить телефон, сделать несколько спокойных вдохов и записать одну главную мысль дня."
            ),
            (
                "Энергетический дневник",
                "Дневник",
                "Как отслеживать состояние и замечать закономерности.",
                "Дневник состояния помогает видеть, какие действия дают больше спокойствия, а какие приводят к усталости. Можно каждый день отмечать уровень энергии, настроение и основную мысль."
            )
        ]

        cursor.executemany("""
            INSERT INTO articles (title, category, short_text, full_text)
            VALUES (?, ?, ?, ?)
        """, articles)

    db.commit()
    db.close()


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Сначала войдите в аккаунт.", "warning")
            return redirect(url_for("login"))

        return func(*args, **kwargs)

    return wrapper


@app.before_request
def load_user():
    user_id = session.get("user_id")
    g.user = None

    if user_id:
        db = get_db()
        g.user = db.execute(
            "SELECT id, username, email FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()


@app.route("/")
def index():
    db = get_db()
    articles = db.execute("SELECT * FROM articles ORDER BY id DESC LIMIT 3").fetchall()

    return render_template("index.html", articles=articles)


@app.route("/articles")
def articles():
    db = get_db()
    category = request.args.get("category", "all")

    if category == "all":
        items = db.execute("SELECT * FROM articles ORDER BY id").fetchall()
    else:
        items = db.execute(
            "SELECT * FROM articles WHERE category = ? ORDER BY id",
            (category,)
        ).fetchall()

    categories = db.execute("SELECT DISTINCT category FROM articles ORDER BY category").fetchall()

    return render_template(
        "articles.html",
        articles=items,
        categories=categories,
        current_category=category
    )


@app.route("/article/<int:article_id>")
def article_detail(article_id):
    db = get_db()
    article = db.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()

    if article is None:
        flash("Материал не найден.", "warning")
        return redirect(url_for("articles"))

    return render_template("article_detail.html", article=article)


@app.route("/practices")
@login_required
def practices():
    practices_list = [
        {
            "title": "Дыхание 4–4",
            "time": "2 минуты",
            "text": "Медленный вдох на 4 счёта и выдох на 4 счёта."
        },
        {
            "title": "Фокус одной задачи",
            "time": "25 минут",
            "text": "Выбрать одну задачу и убрать отвлекающие факторы."
        },
        {
            "title": "Вечерняя разгрузка",
            "time": "5 минут",
            "text": "Записать три мысли дня и закрыть рабочие вкладки."
        }
    ]

    return render_template("practices.html", practices=practices_list)


@app.route("/profile")
@login_required
def profile():
    return render_template("profile.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        password_repeat = request.form.get("password_repeat", "")

        if not username or not email or not password:
            flash("Заполните все поля.", "danger")
            return redirect(url_for("register"))

        if password != password_repeat:
            flash("Пароли не совпадают.", "danger")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Пароль должен быть не короче 6 символов.", "danger")
            return redirect(url_for("register"))

        db = get_db()
        user_exists = db.execute(
            "SELECT id FROM users WHERE username = ? OR email = ?",
            (username, email)
        ).fetchone()

        if user_exists:
            flash("Пользователь с таким именем или email уже существует.", "danger")
            return redirect(url_for("register"))

        password_hash = generate_password_hash(password)

        db.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, password_hash)
        )
        db.commit()

        flash("Регистрация прошла успешно. Теперь войдите в аккаунт.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username_or_email = request.form.get("username_or_email", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ? OR email = ?",
            (username_or_email, username_or_email.lower())
        ).fetchone()

        if user is None:
            flash("Пользователь не найден.", "danger")
            return redirect(url_for("login"))

        if not check_password_hash(user["password_hash"], password):
            flash("Неверный пароль.", "danger")
            return redirect(url_for("login"))

        session.clear()
        session["user_id"] = user["id"]

        flash("Вы успешно вошли в аккаунт.", "success")
        return redirect(url_for("profile"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Вы вышли из аккаунта.", "success")
    return redirect(url_for("index"))


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
