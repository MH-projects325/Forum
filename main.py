import random
import sqlite3
import os
from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.secret_key = "secret_key"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER


# ---------------- DB ---------------- #

def get_db():
    conn = sqlite3.connect("forum.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    conn.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS posts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        caption TEXT,
        filename TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()


init_db()


# ---------------- REGISTER (ORIGINAL STYLE) ---------------- #

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()

        existing = conn.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()

        if existing:
            conn.close()
            return "Username already exists."

        hashed = generate_password_hash(password)

        conn.execute(
            "INSERT INTO users(username,password) VALUES(?,?)",
            (username, hashed)
        )

        conn.commit()
        conn.close()

        return redirect("/login")

    return render_template("register.html")


# ---------------- LOGIN (ORIGINAL STYLE) ---------------- #

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()

        user = conn.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):

            session["user_id"] = user["id"]
            session["username"] = user["username"]

            return redirect("/")

        return "Incorrect username or password."

    return render_template("login.html")


# ---------------- LOGOUT ---------------- #

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ---------------- HOME ---------------- #

@app.route("/")
def index():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    ids = conn.execute("""
        SELECT id FROM posts
    """).fetchall()

    ids = [row["id"] for row in ids]

    random.shuffle(ids)

    session["feed_order"] = ids

    first_ids = ids[:5]

    posts = []

    for pid in first_ids:
        post = conn.execute("""
            SELECT posts.*, users.username
            FROM posts
            JOIN users
            ON posts.user_id = users.id
            WHERE posts.id=?
        """,(pid,)).fetchone()

        if post:
            posts.append(post)

    conn.close()

    return render_template("index.html", posts=posts)


@app.route("/load_posts")
def load_posts():

    offset = int(request.args.get("offset", 0))

    conn = get_db()

    posts = conn.execute("""
        SELECT posts.*, users.username
        FROM posts
        JOIN users
        ON posts.user_id = users.id
        ORDER BY RANDOM()
        LIMIT 5 OFFSET ?
    """, (offset,)).fetchall()

    conn.close()

    return render_template("posts.html", posts=posts)

@app.route("/create", methods=["GET", "POST"])
def create():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":

        caption = request.form["caption"]
        file = request.files["media"]

        filename = ""

        if file and file.filename != "":
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

        conn = get_db()

        conn.execute("""
            INSERT INTO posts(user_id, caption, filename)
            VALUES(?,?,?)
        """, (
            session["user_id"],
            caption,
            filename
        ))

        conn.commit()
        conn.close()

        return redirect("/")

    return render_template("create_post.html")


# ---------------- UPLOADS ---------------- #

@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

@app.route("/profile/<username>")
def profile(username):
    conn = get_db()

    user = conn.execute(
        "SELECT * FROM users WHERE username=?",
        (username,)
    ).fetchone()

    if not user:
        return "User not found"

    posts = conn.execute("""
        SELECT * FROM posts
        WHERE user_id=?
        ORDER BY created_at DESC
    """, (user["id"],)).fetchall()

    conn.close()

    return render_template("profile.html", user=user, posts=posts)

if __name__ == "__main__":
    app.run(debug=True)
else:
    pass