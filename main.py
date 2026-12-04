import base64, hashlib, os, re, secrets, sqlite3
from datetime import datetime, timedelta
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

DB = "salon.db"
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@korkem.kz")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
OPEN, CLOSE, STEP = 10, 20, 30  # жұмыс уақыты 10:00-20:00, слот қадамы 30 мин
STATUSES = ["Күтілуде", "Расталды", "Орындалды", "Бас тартылды"]
UPLOAD_DIR = os.path.join("static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
app = FastAPI(title="Сұлулық салонының қызметтерін басқару жүйесі")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY", "ауыстыр-мені"), max_age=60 * 60 * 24 * 7)

SERVICES = [
    ("Әйелдер шаш қырқуы", "Шаш", 5000, 45, "✂️"), ("Ерлер шаш қырқуы", "Шаш", 3000, 30, "💈"),
    ("Шашты бояу", "Шаш", 15000, 120, "🎨"), ("Сәндеп жинау (укладка)", "Шаш", 4000, 45, "💇"),
    ("Классикалық маникюр", "Маникюр", 4000, 60, "💅"), ("Гель-лак жабу", "Маникюр", 6500, 90, "💅"),
    ("Педикюр", "Маникюр", 7000, 90, "🦶"), ("Бетті тазалау", "Бет күтімі", 9000, 60, "🧖"),
    ("Бетке арналған маска", "Бет күтімі", 5000, 30, "🌿"), ("Бас массажы", "Массаж", 3500, 30, "💆"),
    ("Релакс массаж", "Массаж", 12000, 60, "🕯️"), ("Қас түзету", "Қас-кірпік", 2500, 30, "👁️"),
    ("Кірпік ұзарту", "Қас-кірпік", 11000, 120, "✨"),
]
MASTERS = [("Айгүл", "Шаш"), ("Динара", "Шаш"), ("Мәдина", "Маникюр"), ("Гүлнар", "Маникюр"),
           ("Сәуле", "Бет күтімі"), ("Нұрсұлтан", "Массаж"), ("Әсел", "Қас-кірпік")]


DESC = {
    "Әйелдер шаш қырқуы": "Бет пішініне сай қырқу, шашты жуу және құрғату кіреді.",
    "Ерлер шаш қырқуы": "Классикалық және заманауи ерлер қырқымы, шаш пен сақал пішімі.",
    "Шашты бояу": "Бір түсті бояу немесе күрделі техника, қорғаныш күтімімен.",
    "Сәндеп жинау (укладка)": "Мерекеге немесе күнделікті өмірге арналған сәнді шаш үлгісі.",
    "Классикалық маникюр": "Тырнаққа күтім жасап, пішін беру және күтімді майлармен өңдеу.",
    "Гель-лак жабу": "Ұзақ тозбайтын түрлі түсті жабын, дайындық пен өңдеу кіреді.",
    "Педикюр": "Аяқ терісі мен тырнағына толық күтім, жұмсарту және өңдеу.",
    "Бетті тазалау": "Терең тазалау, бетті бумен жұмсарту және ылғалдандыру.",
    "Бетке арналған маска": "Тері түріне сай қоректік немесе ылғалдандыратын маска.",
    "Бас массажы": "Шаршауды басып, қан айналымын жақсартатын жеңіл массаж.",
    "Релакс массаж": "Бүкіл денеге арналған босаңсытатын массаж, хош иісті майлармен.",
    "Қас түзету": "Қасты бет пішініне қарай түзеу және қажет болса бояу.",
    "Кірпік ұзарту": "Табиғи көрініс беретін кірпік ұзарту, көлемі мен ұзындығы таңдалады.",
}
BIO = {
    "Айгүл": ("Шаш қырқу мен сәндеу бойынша маман. Әр клиентке жеке көзқараспен қарайды.", 8),
    "Динара": ("Шашты бояу және күрделі техникалар шебері.", 5),
    "Мәдина": ("Классикалық және гель-лак маникюрі бойынша маман.", 6),
    "Гүлнар": ("Педикюр мен тырнақ дизайнын жасайды.", 4),
    "Сәуле": ("Бетті тазалау және тері күтімі бойынша косметолог.", 7),
    "Нұрсұлтан": ("Релакс және бас массажы бойынша массажист.", 9),
    "Әсел": ("Қас түзету және кірпік ұзарту шебері.", 3),
}


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()


with db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, phone TEXT, salt TEXT, pw TEXT, is_admin INT DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY, name TEXT, cat TEXT, price INT, minutes INT, icon TEXT, active INT DEFAULT 1)")
    c.execute("CREATE TABLE IF NOT EXISTS masters(id INTEGER PRIMARY KEY, name TEXT, cat TEXT, active INT DEFAULT 1)")
    c.execute("""CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY, user_id INT, service_id INT, master_id INT,
                 start TEXT, minutes INT, price INT, status TEXT, note TEXT, created TEXT)""")
    if not c.execute("SELECT 1 FROM services").fetchone():
        c.executemany("INSERT INTO services(name,cat,price,minutes,icon) VALUES(?,?,?,?,?)", SERVICES)
        c.executemany("INSERT INTO masters(name,cat) VALUES(?,?)", MASTERS)
    if not c.execute("SELECT 1 FROM users WHERE email=?", (ADMIN_EMAIL,)).fetchone():
        s = secrets.token_hex(8)
        c.execute("INSERT INTO users(name,email,phone,salt,pw,is_admin) VALUES(?,?,?,?,?,1)",
                  ("Әкімші", ADMIN_EMAIL, "", s, hash_pw(ADMIN_PASSWORD, s)))


with db() as c:  # ескі базаны жаңарту және сипаттамаларды толтыру
    for ddl in ("ALTER TABLE services ADD COLUMN description TEXT", "ALTER TABLE services ADD COLUMN photo TEXT",
                "ALTER TABLE masters ADD COLUMN bio TEXT", "ALTER TABLE masters ADD COLUMN experience INT DEFAULT 0",
                "ALTER TABLE masters ADD COLUMN photo TEXT", "ALTER TABLE users ADD COLUMN master_id INT"):
        try:
            c.execute(ddl)
        except sqlite3.OperationalError:
            pass
    c.execute("CREATE TABLE IF NOT EXISTS categories(name TEXT PRIMARY KEY, photo TEXT)")
    for n, t in DESC.items():
        c.execute("UPDATE services SET description=? WHERE name=? AND description IS NULL", (t, n))
    for n, (b, e) in BIO.items():
        c.execute("UPDATE masters SET bio=?, experience=? WHERE name=? AND bio IS NULL", (b, e, n))
    m = c.execute("SELECT id FROM masters WHERE name='Айгүл'").fetchone()  # демонстрациялық шебер аккаунты
    if m and not c.execute("SELECT 1 FROM users WHERE master_id=? OR email='aigul@korkem.kz'", (m["id"],)).fetchone():
        s = secrets.token_hex(8)
        c.execute("INSERT INTO users(name,email,phone,salt,pw,master_id) VALUES(?,?,?,?,?,?)",
                  ("Айгүл", "aigul@korkem.kz", "", s, hash_pw("master123", s), m["id"]))


def current_user(request: Request):
    uid = request.session.get("uid")
    with db() as c:
        u = c.execute("SELECT id,name,email,phone,is_admin,master_id FROM users WHERE id=?", (uid,)).fetchone() if uid else None
    if not u:
        raise HTTPException(401, "Алдымен жүйеге кіріңіз")
    return dict(u)


def worker_user(request: Request):
    u = current_user(request)
    if not u["master_id"]:
        raise HTTPException(403, "Бұл бөлім тек шеберлерге арналған")
    return u


def admin_user(request: Request):
    u = current_user(request)
    if not u["is_admin"]:
        raise HTTPException(403, "Бұл бөлім тек әкімшіге арналған")
    return u


class Register(BaseModel):
    name: str
    email: str
    phone: str
    password: str


class Login(BaseModel):
    email: str
    password: str


class BookingIn(BaseModel):
    service_id: int
    master_id: int
    date: str
    time: str
    note: str = ""


class StatusIn(BaseModel):
    status: str


class ServiceIn(BaseModel):
    name: str = ""
    cat: str = "Шаш"
    price: int
    minutes: int = 60
    description: str = ""
    icon: str = "✨"
    active: bool = True


class MasterIn(BaseModel):
    name: str = ""
    cat: str = "Шаш"
    bio: str = ""
    experience: int = 0
    active: bool = True


@app.post("/api/register")
def register(d: Register, request: Request):
    if len(d.password) < 6 or "@" not in d.email or len(d.name.strip()) < 2:
        raise HTTPException(400, "Деректерді тексеріңіз: құпиясөз кемінде 6 таңба, email дұрыс болуы керек")
    salt = secrets.token_hex(8)
    try:
        with db() as c:
            cur = c.execute("INSERT INTO users(name,email,phone,salt,pw) VALUES(?,?,?,?,?)",
                            (d.name.strip(), d.email.lower(), d.phone, salt, hash_pw(d.password, salt)))
    except sqlite3.IntegrityError:
        raise HTTPException(400, "Бұл email бұрын тіркелген")
    request.session["uid"] = cur.lastrowid
    return {"name": d.name.strip()}


@app.post("/api/login")
def login(d: Login, request: Request):
    with db() as c:
        u = c.execute("SELECT * FROM users WHERE email=?", (d.email.lower(),)).fetchone()
    if not u or not secrets.compare_digest(u["pw"], hash_pw(d.password, u["salt"])):
        raise HTTPException(400, "Email немесе құпиясөз қате")
    request.session["uid"] = u["id"]
    return {"name": u["name"], "is_admin": u["is_admin"], "master_id": u["master_id"]}


@app.post("/api/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@app.get("/api/me")
def me(request: Request):
    try:
        return current_user(request)
    except HTTPException:
        return None


@app.get("/api/services")
def services():
    with db() as c:
        return [dict(r) for r in c.execute("SELECT s.*, COALESCE(s.photo, c.photo) AS img FROM services s LEFT JOIN categories c ON c.name=s.cat WHERE s.active=1 ORDER BY s.id")]


@app.get("/api/masters")
def masters():
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM masters WHERE active=1 ORDER BY id")]


def parse_day(s):
    try:
        d = datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(400, "Күн форматы қате")
    if d.date() < datetime.now().date() or d.date() > (datetime.now() + timedelta(days=60)).date():
        raise HTTPException(400, "Күнді келесі 60 күн ішінен таңдаңыз")
    return d


def free_slots(c, minutes, master_id, day):
    now, need = datetime.now(), timedelta(minutes=minutes)
    busy = []
    for r in c.execute("SELECT start,minutes FROM bookings WHERE master_id=? AND start LIKE ? AND status!='Бас тартылды'",
                       (master_id, day.strftime("%Y-%m-%d") + "%")):
        b = datetime.strptime(r["start"], "%Y-%m-%d %H:%M")
        busy.append((b, b + timedelta(minutes=r["minutes"])))
    t, end, out = day.replace(hour=OPEN), day.replace(hour=CLOSE), []
    while t + need <= end:
        if t > now and all(t + need <= b0 or t >= b1 for b0, b1 in busy):
            out.append(t.strftime("%H:%M"))
        t += timedelta(minutes=STEP)
    return out


@app.get("/api/slots")
def slots(service_id: int, master_id: int, date: str):
    day = parse_day(date)
    with db() as c:
        s = c.execute("SELECT minutes FROM services WHERE id=?", (service_id,)).fetchone()
        if not s:
            raise HTTPException(404, "Қызмет табылмады")
        return free_slots(c, s["minutes"], master_id, day)


@app.post("/api/bookings")
def book(d: BookingIn, request: Request):
    u = current_user(request)
    day = parse_day(d.date)
    with db() as c:
        s = c.execute("SELECT * FROM services WHERE id=? AND active=1", (d.service_id,)).fetchone()
        m = c.execute("SELECT * FROM masters WHERE id=? AND active=1", (d.master_id,)).fetchone()
        if not s or not m or s["cat"] != m["cat"]:
            raise HTTPException(400, "Қызмет пен шебер сәйкес емес")
        if d.time not in free_slots(c, s["minutes"], m["id"], day):
            raise HTTPException(409, "Бұл уақыт бос емес. Басқа уақытты таңдаңыз")
        cur = c.execute("INSERT INTO bookings(user_id,service_id,master_id,start,minutes,price,status,note,created) VALUES(?,?,?,?,?,?,?,?,?)",
                        (u["id"], s["id"], m["id"], f"{d.date} {d.time}", s["minutes"], s["price"], "Күтілуде",
                         d.note.strip()[:200], datetime.now().isoformat(timespec="seconds")))
    return {"id": cur.lastrowid}


BOOKING_SQL = """SELECT b.*, s.name service, s.icon, m.name master, u.name uname, u.phone uphone
                 FROM bookings b JOIN services s ON s.id=b.service_id JOIN masters m ON m.id=b.master_id
                 JOIN users u ON u.id=b.user_id """


@app.get("/api/bookings")
def my_bookings(request: Request):
    u = current_user(request)
    with db() as c:
        return [dict(r) for r in c.execute(BOOKING_SQL + "WHERE b.user_id=? ORDER BY b.start DESC", (u["id"],))]


@app.post("/api/bookings/{bid}/cancel")
def cancel(bid: int, request: Request):
    u = current_user(request)
    with db() as c:
        r = c.execute("SELECT * FROM bookings WHERE id=? AND user_id=?", (bid, u["id"])).fetchone()
        if not r or r["status"] in ("Орындалды", "Бас тартылды"):
            raise HTTPException(400, "Бұл жазылуды бас тарту мүмкін емес")
        c.execute("UPDATE bookings SET status='Бас тартылды' WHERE id=?", (bid,))
    return {"ok": True}


# ---------- Әкімші панелі ----------
@app.get("/api/admin/stats")
def stats(request: Request):
    admin_user(request)
    today = datetime.now().strftime("%Y-%m-%d")
    with db() as c:
        q = lambda sql, *a: c.execute(sql, a).fetchone()[0]
        return {"total": q("SELECT COUNT(*) FROM bookings"),
                "today": q("SELECT COUNT(*) FROM bookings WHERE start LIKE ? AND status!='Бас тартылды'", today + "%"),
                "pending": q("SELECT COUNT(*) FROM bookings WHERE status='Күтілуде'"),
                "revenue": q("SELECT COALESCE(SUM(price),0) FROM bookings WHERE status='Орындалды'"),
                "clients": q("SELECT COUNT(*) FROM users WHERE is_admin=0")}


@app.get("/api/admin/bookings")
def admin_bookings(request: Request):
    admin_user(request)
    with db() as c:
        return [dict(r) for r in c.execute(BOOKING_SQL + "ORDER BY b.start DESC")]


@app.post("/api/admin/bookings/{bid}/status")
def set_status(bid: int, d: StatusIn, request: Request):
    admin_user(request)
    if d.status not in STATUSES:
        raise HTTPException(400, "Қате статус")
    with db() as c:
        c.execute("UPDATE bookings SET status=? WHERE id=?", (d.status, bid))
    return {"ok": True}


@app.get("/api/admin/services")
def admin_services(request: Request):
    admin_user(request)
    with db() as c:
        return [dict(r) for r in c.execute("SELECT s.*, COALESCE(s.photo, c.photo) AS img FROM services s LEFT JOIN categories c ON c.name=s.cat ORDER BY s.id")]


@app.post("/api/admin/services")
def add_service(d: ServiceIn, request: Request):
    admin_user(request)
    if len(d.name.strip()) < 2 or d.price <= 0 or d.minutes < 15:
        raise HTTPException(400, "Атауы, бағасы және ұзақтығын дұрыс енгізіңіз")
    with db() as c:
        c.execute("INSERT INTO services(name,cat,price,minutes,icon,description) VALUES(?,?,?,?,?,?)", (d.name.strip(), d.cat.strip(), d.price, d.minutes, d.icon, d.description.strip()[:300]))
    return {"ok": True}


@app.post("/api/admin/services/{sid}")
def edit_service(sid: int, d: ServiceIn, request: Request):
    admin_user(request)
    if d.price <= 0:
        raise HTTPException(400, "Баға 0-ден үлкен болуы керек")
    with db() as c:
        c.execute("UPDATE services SET price=?, active=? WHERE id=?", (d.price, int(d.active), sid))
    return {"ok": True}


@app.get("/api/admin/masters")
def admin_masters(request: Request):
    admin_user(request)
    with db() as c:
        return [dict(r) for r in c.execute("SELECT m.*, (SELECT email FROM users u WHERE u.master_id=m.id) AS login FROM masters m ORDER BY m.id")]


@app.post("/api/admin/masters")
def add_master(d: MasterIn, request: Request):
    admin_user(request)
    if len(d.name.strip()) < 2:
        raise HTTPException(400, "Шебердің атын енгізіңіз")
    with db() as c:
        c.execute("INSERT INTO masters(name,cat,bio,experience) VALUES(?,?,?,?)", (d.name.strip(), d.cat.strip(), d.bio.strip()[:300], max(0, d.experience)))
    return {"ok": True}


@app.post("/api/admin/masters/{mid}")
def edit_master(mid: int, d: MasterIn, request: Request):
    admin_user(request)
    with db() as c:
        c.execute("UPDATE masters SET active=? WHERE id=?", (int(d.active), mid))
    return {"ok": True}


class AccountIn(BaseModel):
    email: str
    password: str


class ProfileIn(BaseModel):
    bio: str = ""
    experience: int = 0


@app.post("/api/admin/masters/{mid}/account")
def master_account(mid: int, d: AccountIn, request: Request):
    admin_user(request)
    if len(d.password) < 6 or "@" not in d.email:
        raise HTTPException(400, "Email дұрыс болуы керек, құпиясөз кемінде 6 таңба")
    with db() as c:
        m = c.execute("SELECT name FROM masters WHERE id=?", (mid,)).fetchone()
        if not m:
            raise HTTPException(404, "Шебер табылмады")
        if c.execute("SELECT 1 FROM users WHERE master_id=?", (mid,)).fetchone():
            raise HTTPException(400, "Бұл шеберге аккаунт бұрын ашылған")
        salt = secrets.token_hex(8)
        try:
            c.execute("INSERT INTO users(name,email,phone,salt,pw,master_id) VALUES(?,?,?,?,?,?)",
                      (m["name"], d.email.lower(), "", salt, hash_pw(d.password, salt), mid))
        except sqlite3.IntegrityError:
            raise HTTPException(400, "Бұл email бұрын тіркелген")
    return {"ok": True}


# ---------- Шебер кабинеті (қызметкер) ----------
NEXT = {"Күтілуде": ("Расталды", "Бас тартылды"), "Расталды": ("Орындалды", "Бас тартылды")}


@app.get("/api/worker/bookings")
def worker_bookings(request: Request):
    u = worker_user(request)
    with db() as c:
        return [dict(r) for r in c.execute(BOOKING_SQL + "WHERE b.master_id=? ORDER BY b.start", (u["master_id"],))]


@app.post("/api/worker/bookings/{bid}/status")
def worker_status(bid: int, d: StatusIn, request: Request):
    u = worker_user(request)
    with db() as c:
        r = c.execute("SELECT status FROM bookings WHERE id=? AND master_id=?", (bid, u["master_id"])).fetchone()
        if not r:
            raise HTTPException(404, "Жазылу табылмады")
        if d.status not in NEXT.get(r["status"], ()):
            raise HTTPException(400, "Бұл статусқа ауыстыру мүмкін емес")
        c.execute("UPDATE bookings SET status=? WHERE id=?", (d.status, bid))
    return {"ok": True}


@app.get("/api/worker/stats")
def worker_stats(request: Request):
    m = worker_user(request)["master_id"]
    today = datetime.now().strftime("%Y-%m-%d") + "%"
    with db() as c:
        q = lambda sql, *a: c.execute(sql, a).fetchone()[0]
        return {"today": q("SELECT COUNT(*) FROM bookings WHERE master_id=? AND start LIKE ? AND status IN ('Күтілуде','Расталды')", m, today),
                "pending": q("SELECT COUNT(*) FROM bookings WHERE master_id=? AND status='Күтілуде'", m),
                "done": q("SELECT COUNT(*) FROM bookings WHERE master_id=? AND status='Орындалды'", m),
                "earned": q("SELECT COALESCE(SUM(price),0) FROM bookings WHERE master_id=? AND status='Орындалды'", m)}


@app.get("/api/worker/profile")
def worker_profile(request: Request):
    u = worker_user(request)
    with db() as c:
        return dict(c.execute("SELECT * FROM masters WHERE id=?", (u["master_id"],)).fetchone())


@app.post("/api/worker/profile")
def worker_profile_save(d: ProfileIn, request: Request):
    u = worker_user(request)
    with db() as c:
        c.execute("UPDATE masters SET bio=?, experience=? WHERE id=?", (d.bio.strip()[:300], max(0, d.experience), u["master_id"]))
    return {"ok": True}


@app.get("/api/categories")
def categories():
    with db() as c:
        return [dict(r) for r in c.execute(
            "SELECT s.cat AS name, c.photo AS photo, MIN(s.icon) AS icon FROM services s "
            "LEFT JOIN categories c ON c.name=s.cat WHERE s.active=1 GROUP BY s.cat ORDER BY MIN(s.id)")]


class UploadIn(BaseModel):
    kind: str
    key: str
    data: str


SIGN = {"jpeg": b"\xff\xd8", "png": b"\x89PNG", "webp": b"RIFF"}


@app.post("/api/admin/upload")
def upload(d: UploadIn, request: Request):
    u = current_user(request)
    if not u["is_admin"] and not (d.kind == "master" and u["master_id"] and d.key == str(u["master_id"])):
        raise HTTPException(403, "Рұқсат жоқ")
    m = re.match(r"data:image/(jpeg|png|webp);base64,(.+)$", d.data, re.S)
    if not m or d.kind not in ("service", "master", "category"):
        raise HTTPException(400, "Сурет форматы қате (JPG, PNG немесе WEBP)")
    try:
        raw = base64.b64decode(m.group(2), validate=True)
    except ValueError:
        raise HTTPException(400, "Сурет бүлінген")
    if len(raw) > 3_000_000 or not raw.startswith(SIGN[m.group(1)]):
        raise HTTPException(400, "Сурет тым үлкен (3 МБ-тан аспауы керек) немесе бүлінген")
    name = f"{d.kind}-{secrets.token_hex(6)}.{'jpg' if m.group(1) == 'jpeg' else m.group(1)}"
    with open(os.path.join(UPLOAD_DIR, name), "wb") as f:
        f.write(raw)
    url = "/static/uploads/" + name
    with db() as c:
        if d.kind == "category":
            c.execute("INSERT INTO categories(name,photo) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET photo=excluded.photo", (d.key, url))
        else:
            if not d.key.isdigit():
                raise HTTPException(400, "Қате идентификатор")
            c.execute(f"UPDATE {'services' if d.kind == 'service' else 'masters'} SET photo=? WHERE id=?", (url, int(d.key)))
    return {"url": url}


def page(name):
    def handler():
        return FileResponse(f"static/{name}.html")
    return handler


# Көп беттік сайт: әр мекенжайға бөлек HTML беті сәйкес келеді
for path, name in {"/": "index", "/services": "services", "/masters": "masters", "/book": "book", "/service": "service", "/master": "master", "/worker": "worker",
                   "/account": "account", "/admin": "admin", "/login": "login", "/contacts": "contacts"}.items():
    app.get(path, include_in_schema=False)(page(name))


app.mount("/static", StaticFiles(directory="static"), name="static")
