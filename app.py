from flask import Flask, render_template, request, redirect, url_for, session, flash
import json
import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret")

DATA_FILE = "data.json"
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "secret123")

# MongoDB setup: expects MONGODB_URI in env
MONGODB_URI = os.environ.get("MONGODB_URI")
mongo_client = None
collection = None
if MONGODB_URI:
    try:
        mongo_client = MongoClient(MONGODB_URI)
        db = mongo_client.get_database("form")
        collection = db.get_collection("anket")
        # additional collections for auth and verification codes
        admin_collection = db.get_collection("admin")
        codes_collection = db.get_collection("verification_codes")
    except Exception:
        mongo_client = None
        collection = None
        admin_collection = None
        codes_collection = None

# Auth persistence for admin credentials and email
AUTH_FILE = "auth.json"
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "sldrknsss@gmail.com")

def load_auth():
    # prefer MongoDB-stored admin if available
    if 'admin_collection' in globals() and admin_collection is not None:
        try:
            doc = admin_collection.find_one({})
            if doc:
                # remove MongoDB _id
                doc.pop('_id', None)
                return doc
        except Exception:
            pass
    # fallback to file-based auth
    if os.path.exists(AUTH_FILE):
        try:
            with open(AUTH_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    # create from env defaults
    auth = {
        "username": os.environ.get("ADMIN_USER", "admin"),
        "password": os.environ.get("ADMIN_PASS", "secret123"),
        "email": ADMIN_EMAIL,
    }
    # persist to MongoDB if available, else to file
    try:
        if 'admin_collection' in globals() and admin_collection is not None:
            admin_collection.replace_one({}, auth, upsert=True)
        else:
            with open(AUTH_FILE, "w", encoding="utf-8") as f:
                json.dump(auth, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    return auth


def save_auth(auth):
    # save to MongoDB if available, else to file
    try:
        if 'admin_collection' in globals() and admin_collection is not None:
            admin_collection.replace_one({}, auth, upsert=True)
        else:
            with open(AUTH_FILE, "w", encoding="utf-8") as f:
                json.dump(auth, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# Temporary in-memory store for verification codes: {email: (code, expiry_ts)}
import time, random
VERIFICATION_CODES = {}


def store_verification_code(email, code, expiry):
    # persist to MongoDB if available
    try:
        if 'codes_collection' in globals() and codes_collection is not None:
            codes_collection.replace_one({'email': email}, {'email': email, 'code': code, 'expiry': expiry}, upsert=True)
            return
    except Exception:
        pass
    VERIFICATION_CODES[email] = (code, expiry)


def get_and_remove_verification_code(email):
    # try MongoDB first
    try:
        if 'codes_collection' in globals() and codes_collection is not None:
            doc = codes_collection.find_one({'email': email})
            if doc:
                codes_collection.delete_one({'_id': doc.get('_id')})
                return doc.get('code'), doc.get('expiry')
    except Exception:
        pass
    # fallback to in-memory
    return VERIFICATION_CODES.pop(email, (None, None))


def gen_code():
    return "%06d" % random.randint(0, 999999)


def send_email(to_addr, subject, body):
    import smtplib, ssl, traceback
    from email.message import EmailMessage
    # read from env; if missing try reloading .env at runtime so users can add creds without restarting
    SMTP_USER = os.environ.get("SMTP_USER")
    SMTP_PASS = os.environ.get("SMTP_PASS")
    if not SMTP_USER or not SMTP_PASS:
        # try reload .env (if user created/updated it after starting server)
        try:
            from dotenv import load_dotenv as _load
            _load(override=True)
            SMTP_USER = os.environ.get("SMTP_USER")
            SMTP_PASS = os.environ.get("SMTP_PASS")
        except Exception:
            pass
    if not SMTP_USER or not SMTP_PASS:
        return False, "SMTP credentials not configured"
    msg = EmailMessage()
    msg["From"] = SMTP_USER
    msg["To"] = to_addr
    msg["Subject"] = subject
    # set plain text content with utf-8
    msg.set_content(body)
    context = ssl.create_default_context()
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
        return True, "Message sent"
    except Exception as e:
        tb = traceback.format_exc()
        return False, f"{str(e)}\n{tb}"


def load_data():
    if collection:
        docs = list(collection.find({}))
        res = []
        for d in docs:
            res.append({
                "name": d.get("name", ""),
                "color": d.get("color", ""),
                "city": d.get("city", ""),
                "email": d.get("email", ""),
            })
        return res
    # fallback to JSON file for local testing
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except Exception:
            return []


def save_data_local(entries):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username")
    password = request.form.get("password")
    auth = load_auth()
    if username == auth.get("username") and password == auth.get("password"):
        session["admin"] = True
        return redirect(url_for("admin"))
    flash("Geçersiz giriş bilgileri")
    return redirect(url_for("index"))


@app.route("/admin")
def admin():
    if not session.get("admin"):
        return redirect(url_for("index"))
    entries = load_data()
    return render_template("admin.html", entries=entries)


@app.route('/admin/test_smtp')
def admin_test_smtp():
    if not session.get('admin'):
        return redirect(url_for('index'))
    auth = load_auth()
    to = auth.get('email')
    ok, msg = send_email(to, 'SMTP Test', 'Bu bir test mesajıdır.')
    if ok:
        return f'SMTP test başarılı: {msg}'
    return f'SMTP test başarısız: <pre>{msg}</pre>'


@app.route('/reset', methods=['GET', 'POST'])
def reset_request():
    if request.method == 'POST':
        email = request.form.get('email')
        auth = load_auth()
        if email != auth.get('email'):
            flash('E-posta adresi eşleşmedi.')
            return redirect(url_for('reset_request'))
        code = gen_code()
        expiry = time.time() + 10 * 60
        store_verification_code(email, code, expiry)
        ok, msg = send_email(email, 'Doğrulama Kodu', f'Yenileme kodunuz: {code}')
        if ok:
            flash('Doğrulama kodu gönderildi. E-postanızı kontrol edin.')
        else:
            flash('Doğrulama kodu gönderilemedi: ' + msg)
        return redirect(url_for('reset_verify'))
    return render_template('reset_request.html')


@app.route('/reset/verify', methods=['GET', 'POST'])
def reset_verify():
    if request.method == 'POST':
        email = request.form.get('email')
        code = request.form.get('code')
        stored_code, expiry = get_and_remove_verification_code(email)
        if not stored_code:
            flash('Kod bulunamadı veya süresi doldu.')
            return redirect(url_for('reset_verify'))
        if time.time() > expiry:
            VERIFICATION_CODES.pop(email, None)
            flash('Kodun süresi doldu.')
            return redirect(url_for('reset_request'))
        if code != stored_code:
            flash('Kod yanlış.')
            return redirect(url_for('reset_verify'))
        # verified
        session['reset_email'] = email
        VERIFICATION_CODES.pop(email, None)
        return redirect(url_for('reset_set'))
    return render_template('reset_verify.html')


@app.route('/reset/set', methods=['GET', 'POST'])
def reset_set():
    if 'reset_email' not in session:
        return redirect(url_for('reset_request'))
    if request.method == 'POST':
        newpw = request.form.get('password')
        auth = load_auth()
        auth['password'] = newpw
        save_auth(auth)
        session.pop('reset_email', None)
        flash('Şifreniz başarıyla değiştirildi.')
        return redirect(url_for('index'))
    return render_template('reset_set.html')


@app.route("/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for("index"))


@app.route("/survey", methods=["GET", "POST"])
def survey():
    if request.method == "POST":
        name = request.form.get("name", "")
        color = request.form.get("color", "")
        city = request.form.get("city", "")
        email = request.form.get("email", "")
        entry = {"name": name, "color": color, "city": city, "email": email}
        if collection:
            try:
                collection.insert_one(entry)
            except Exception:
                # if insert fails, fallback to local JSON
                entries = load_data()
                entries.append(entry)
                save_data_local(entries)
        else:
            entries = load_data()
            entries.append(entry)
            save_data_local(entries)
        return render_template("thanks.html")
    return render_template("form.html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_ENV", "production") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
