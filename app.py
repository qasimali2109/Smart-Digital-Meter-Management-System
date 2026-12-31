"""Smart Digital Meter - Flask + MySQL.
The 'meter' is a background thread: it counts units, saves readings, issues bills at month end,
disconnects after due date and reconnects after payment. The admin only monitors / manages consumers."""
import os, io, re, base64, random, socket, threading, time, secrets, functools
from datetime import datetime, date, timedelta
from decimal import Decimal
import pymysql, qrcode
from flask import Flask, request, jsonify, render_template, session, redirect

def load_env():
    """Read DB_* settings from a .env (or _env) file placed next to app.py."""
    base = os.path.dirname(os.path.abspath(__file__))
    for name in ('.env', '_env'):
        p = os.path.join(base, name)
        if os.path.exists(p):
            for line in open(p, encoding='utf-8-sig'):
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"\''))
load_env()

DB = os.getenv('DB_NAME', 'smart_meter')
CFG = dict(host=os.getenv('DB_HOST', 'localhost'), port=int(os.getenv('DB_PORT', 3306)), user=os.getenv('DB_USER', 'root'),
           password=os.getenv('DB_PASS', ''), charset='utf8mb4', autocommit=True, cursorclass=pymysql.cursors.DictCursor)
SEC_PER_DAY = float(os.getenv('SECONDS_PER_DAY', 24))   # demo speed: 1 simulated hour = SEC_PER_DAY/24 sec
MONTH_DAYS = int(os.getenv('MONTH_DAYS', 3))            # billing cycle length (30 in real life)
DUE_DAYS = int(os.getenv('DUE_DAYS', 1))                # days allowed to pay after bill is issued
ADMIN_USER, ADMIN_PASS = os.getenv('ADMIN_USER', 'admin'), os.getenv('ADMIN_PASS', 'admin123')
METHODS = ['JazzCash', 'Easypaisa', 'Debit Card', 'Bank Transfer']
STATE = {'tick': 0, 'start': date.today()}

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'smart-meter-demo-key')

# ---------- database helpers ----------
def conn(use_db=True):
    return pymysql.connect(**CFG, **({'database': DB} if use_db else {}))

def clean(r):
    for k, v in r.items():
        if isinstance(v, datetime): r[k] = v.strftime('%d %b %Y, %H:%M')
        elif isinstance(v, Decimal): r[k] = float(v)
    return r

def q(sql, a=(), one=False):
    c = conn()
    try:
        with c.cursor() as cur:
            cur.execute(sql, a)
            rows = [clean(r) for r in cur.fetchall()]
        return (rows[0] if rows else None) if one else rows
    finally:
        c.close()

def x(sql, a=()):
    c = conn()
    try:
        with c.cursor() as cur:
            cur.execute(sql, a)
            return cur.lastrowid
    finally:
        c.close()

def init_db():
    c = conn(False)
    with c.cursor() as cur:
        for st in open(os.path.join(os.path.dirname(__file__), 'schema.sql'), encoding='utf8').read().split(';'):
            if st.strip(): cur.execute(st)
    c.close()
    t = q("SELECT v FROM settings WHERE k='tick'", one=True)
    s = q("SELECT v FROM settings WHERE k='start'", one=True)
    if s: STATE['start'] = date.fromisoformat(s['v'])
    else: x("INSERT INTO settings VALUES('start',%s)", (STATE['start'].isoformat(),))
    if t: STATE['tick'] = int(t['v'])
    if not q("SELECT id FROM consumers LIMIT 1"):
        for n, cn, ph, ad, kw in [('Ali Raza', '33100-1234567-1', '03001234567', 'House 12, Peoples Colony, Faisalabad', 1.5),
                                  ('Sara Khan', '33100-7654321-2', '03211234567', 'Flat 4, Satiana Road, Faisalabad', 2.2),
                                  ('Usman Traders', '33100-1111111-3', '03331234567', 'Shop 8, Jhang Bazar, Faisalabad', 3.0)]:
            i = x("INSERT INTO consumers(name,cnic,phone,address,load_kw) VALUES(%s,%s,%s,%s,%s)", (n, cn, ph, ad, kw))
            x("UPDATE consumers SET meter_no=%s WHERE id=%s", ('MTR-%04d' % (1000 + i), i))

# ---------- the smart meter (background simulation) ----------
today = lambda: STATE['tick'] // 24            # completed days
sd = lambda d: (STATE['start'] + timedelta(days=d)).strftime('%d %b %Y')
PROFILE = lambda h: .35 if h < 6 else .6 if h < 17 else 1.3 if h < 23 else .6   # night / day / evening peak

def tariff(u):                                  # slab tariff: 12 / 16 / 22 Rs per unit
    e, left = 0, u
    for lim, p in ((100, 12), (100, 16), (1e9, 22)):
        n = min(left, lim); e += n * p; left -= n
        if left <= 0: break
    return round(e)

def sms(cur, phone, body):
    cur.execute("INSERT INTO messages(phone,body) VALUES(%s,%s)", (phone, body))

def make_bill(cur, c, now):
    u = round(c['units_cycle'], 1); e = tariff(u); f = 100; t = round((e + f) * .17); a = e + f + t
    cur.execute("INSERT INTO bills(consumer_id,cycle_no,units,energy_charges,fixed_charges,tax,amount,issue_day,due_day) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (c['id'], now // MONTH_DAYS, u, e, f, t, a, now, now + DUE_DAYS))
    sms(cur, c['phone'], f"Dear {c['name']}, your bill of Rs {a} for {u} units is ready. Due date: {sd(now + DUE_DAYS)}. Scan the QR on your meter to view and pay.")

def step():
    t = STATE['tick']; h = t % 24; d = t // 24
    c = conn(); c.autocommit(False)
    try:
        cur = c.cursor()
        cur.execute("SELECT id,load_kw FROM consumers WHERE status='CONNECTED'")
        for r in cur.fetchall():                # 1) count units every hour
            kw = round(r['load_kw'] * PROFILE(h) * random.uniform(.7, 1.3), 3)
            cur.execute("UPDATE consumers SET kw_now=%s,units_cycle=units_cycle+%s,units_today=units_today+%s,units_total=units_total+%s WHERE id=%s", (kw, kw, kw, kw, r['id']))
        cur.execute("UPDATE consumers SET kw_now=0 WHERE status='DISCONNECTED'")
        if h == 23:                             # end of day
            now = d + 1
            cur.execute("INSERT INTO readings(consumer_id,day_no,units) SELECT id,%s,units_today FROM consumers", (now,))
            cur.execute("UPDATE consumers SET units_today=0")
            if now % MONTH_DAYS == 0:           # 2) end of month: calculate + save bill
                cur.execute("SELECT * FROM consumers")
                for r in cur.fetchall():
                    if r['status'] == 'CONNECTED': make_bill(cur, r, now)   # no new bill while supply is cut
                cur.execute("UPDATE consumers SET units_cycle=0")
            cur.execute("SELECT c.* FROM consumers c WHERE c.status='CONNECTED' AND EXISTS (SELECT 1 FROM bills b WHERE b.consumer_id=c.id AND b.status='UNPAID' AND b.due_day<=%s)", (now,))
            for r in cur.fetchall():            # 3) overdue -> cut supply
                cur.execute("UPDATE consumers SET status='DISCONNECTED',kw_now=0 WHERE id=%s", (r['id'],))
                sms(cur, r['phone'], f"Dear {r['name']}, your bill is overdue and supply is disconnected. Scan the QR on your meter and pay to restore power.")
        STATE['tick'] += 1
        cur.execute("REPLACE INTO settings VALUES('tick',%s)", (STATE['tick'],))
        c.commit()
    except Exception:
        c.rollback(); raise
    finally:
        c.close()

def meter_loop():
    while True:
        try: step()
        except Exception as e: print('meter error:', e)
        time.sleep(SEC_PER_DAY / 24)

# ---------- helpers ----------
def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('8.8.8.8', 80)); ip = s.getsockname()[0]; s.close(); return ip
    except Exception: return 'localhost'

def qr_png(url):
    buf = io.BytesIO(); qrcode.make(url, box_size=8, border=2).save(buf, 'PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()

def admin(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not session.get('admin'):
            return (jsonify(error='Login required'), 401) if request.path.startswith('/api/') else redirect('/login')
        return f(*a, **k)
    return w

def clock():
    return dict(day=today() + 1, hour=STATE['tick'] % 24, date=sd(today()))

# ---------- pages ----------
@app.route('/')
def home(): return redirect('/admin' if session.get('admin') else '/login')

@app.route('/login', methods=['GET', 'POST'])
def login():
    err = ''
    if request.method == 'POST':
        if request.form.get('username') == ADMIN_USER and request.form.get('password') == ADMIN_PASS:
            session['admin'] = True; return redirect('/admin')
        err = 'Wrong username or password.'
    return render_template('login.html', err=err)

@app.route('/logout')
def logout(): session.clear(); return redirect('/login')

@app.route('/admin')
@admin
def admin_page(): return render_template('admin.html')

@app.route('/bill/<int:i>')
def bill_page(i): return render_template('bill.html', id=i)

@app.route('/meter/<int:i>')
def meter_page(i): return render_template('meter.html', id=i)

# ---------- admin API ----------
@app.get('/api/stats')
@admin
def stats():
    s = q("SELECT COUNT(*) total, COALESCE(SUM(status='CONNECTED'),0) connected, COALESCE(SUM(status='DISCONNECTED'),0) disconnected, COALESCE(SUM(kw_now),0) load_kw, COALESCE(SUM(units_today),0) today FROM consumers", one=True)
    s['collected'] = q("SELECT COALESCE(SUM(amount),0) v FROM bills WHERE status='PAID'", one=True)['v']
    s['pending'] = q("SELECT COALESCE(SUM(amount),0) v FROM bills WHERE status='UNPAID'", one=True)['v']
    s['chart'] = q("SELECT * FROM (SELECT day_no, SUM(units) units FROM readings GROUP BY day_no ORDER BY day_no DESC LIMIT 10) t ORDER BY day_no")
    return jsonify(**s, **clock())

@app.get('/api/consumers')
@admin
def consumers():
    return jsonify(q("SELECT c.*, (SELECT COUNT(*) FROM bills b WHERE b.consumer_id=c.id AND b.status='UNPAID') unpaid FROM consumers c ORDER BY id"))

def cdata():
    d = request.get_json(force=True)
    f = {k: str(d.get(k, '')).strip() for k in ('name', 'cnic', 'phone', 'address')}
    try: kw = float(d.get('load_kw') or 1.5)
    except ValueError: kw = 0
    if not f['name'] or not re.fullmatch(r'[0-9+\- ]{10,16}', f['phone']) or not .2 <= kw <= 20: return None
    f['load_kw'] = kw; return f
BAD = 'Name, a valid phone number and an average load between 0.2 and 20 kW are required.'

@app.post('/api/consumers')
@admin
def add_consumer():
    f = cdata()
    if not f: return jsonify(error=BAD), 400
    i = x("INSERT INTO consumers(name,cnic,phone,address,load_kw) VALUES(%s,%s,%s,%s,%s)", (f['name'], f['cnic'], f['phone'], f['address'], f['load_kw']))
    x("UPDATE consumers SET meter_no=%s WHERE id=%s", ('MTR-%04d' % (1000 + i), i))
    return jsonify(id=i)

@app.put('/api/consumers/<int:i>')
@admin
def edit_consumer(i):
    f = cdata()
    if not f: return jsonify(error=BAD), 400
    x("UPDATE consumers SET name=%s,cnic=%s,phone=%s,address=%s,load_kw=%s WHERE id=%s", (f['name'], f['cnic'], f['phone'], f['address'], f['load_kw'], i))
    return jsonify(ok=True)

@app.delete('/api/consumers/<int:i>')
@admin
def del_consumer(i):
    x("DELETE FROM consumers WHERE id=%s", (i,)); return jsonify(ok=True)

@app.get('/api/bills')
@admin
def bills():
    rows = q("SELECT b.*, c.name, c.meter_no FROM bills b JOIN consumers c ON c.id=b.consumer_id ORDER BY b.id DESC")
    for r in rows: r['issue_date'], r['due_date'] = sd(r['issue_day']), sd(r['due_day'])
    return jsonify(rows)

@app.get('/api/payments')
@admin
def payments():
    return jsonify(q("SELECT b.id, b.amount, b.method, b.txn_id, b.paid_at, c.name, c.meter_no FROM bills b JOIN consumers c ON c.id=b.consumer_id WHERE b.status='PAID' ORDER BY b.paid_at DESC"))

@app.get('/api/messages')
@admin
def messages(): return jsonify(q("SELECT * FROM messages ORDER BY id DESC LIMIT 100"))

# ---------- public API (meter display + consumer phone) ----------
def base_url(): return os.getenv('BASE_URL') or f"http://{lan_ip()}:{os.getenv('PORT', 5000)}"

@app.get('/api/meter/<int:i>')
def meter_api(i):
    c = q("SELECT * FROM consumers WHERE id=%s", (i,), one=True)
    if not c: return jsonify(error='Meter not found'), 404
    b = q("SELECT * FROM bills WHERE consumer_id=%s AND status='UNPAID' ORDER BY id DESC LIMIT 1", (i,), one=True)
    if b: b['due_date'] = sd(b['due_day']); c['qr'] = qr_png(f"{base_url()}/bill/{b['id']}")
    return jsonify(**c, bill=b, **clock())

@app.get('/api/bill/<int:i>')
def bill_api(i):
    b = q("SELECT b.*, c.name, c.phone, c.address, c.meter_no, c.status cstatus FROM bills b JOIN consumers c ON c.id=b.consumer_id WHERE b.id=%s", (i,), one=True)
    if not b: return jsonify(error='Bill not found'), 404
    b['issue_date'], b['due_date'] = sd(b['issue_day']), sd(b['due_day'])
    b['overdue'] = b['status'] == 'UNPAID' and b['due_day'] <= today()
    return jsonify(b)

@app.post('/api/bill/<int:i>/pay')
def pay(i):
    d = request.get_json(force=True); m = d.get('method'); acc = str(d.get('account', ''))
    if m not in METHODS or not re.fullmatch(r'\d{11,16}', acc):
        return jsonify(error='Choose a payment method and enter an 11-16 digit mobile or card number.'), 400
    c = conn(); c.autocommit(False)
    try:
        cur = c.cursor()
        cur.execute("SELECT b.*, c.name, c.phone FROM bills b JOIN consumers c ON c.id=b.consumer_id WHERE b.id=%s FOR UPDATE", (i,))
        b = cur.fetchone()
        if not b: return jsonify(error='Bill not found'), 404
        if b['status'] == 'PAID': return jsonify(error='This bill is already paid.'), 400
        txn = 'TXN' + datetime.now().strftime('%y%m%d%H%M%S') + str(random.randint(10, 99))
        cur.execute("UPDATE bills SET status='PAID',paid_at=NOW(),txn_id=%s,method=%s WHERE id=%s", (txn, m, i))
        cur.execute("SELECT COUNT(*) n FROM bills WHERE consumer_id=%s AND status='UNPAID' AND due_day<=%s", (b['consumer_id'], today()))
        restored = False
        if cur.fetchone()['n'] == 0:            # 4) payment received -> reconnect supply
            cur.execute("UPDATE consumers SET status='CONNECTED' WHERE id=%s AND status='DISCONNECTED'", (b['consumer_id'],))
            restored = cur.rowcount > 0
        msg = f"Dear {b['name']}, payment of Rs {b['amount']} received via {m}. Txn ID: {txn}. Thank you!" + (" Your electricity supply has been restored." if restored else "")
        sms(cur, b['phone'], msg); c.commit()
        return jsonify(ok=True, txn=txn, message=msg, restored=restored)
    except Exception:
        c.rollback(); raise
    finally:
        c.close()

if __name__ == '__main__':
    try:
        init_db()
    except pymysql.err.OperationalError as e:
        code = e.args[0] if e.args else 0
        print('\n  MySQL connection FAILED:', e)
        if code == 1045: print('  -> Wrong MySQL user/password. Put the right DB_USER and DB_PASS in the .env file next to app.py.')
        elif code == 2003: print('  -> MySQL is not running. Open Windows Services and start MySQL80.')
        else: print('  -> Check DB_HOST, DB_PORT, DB_USER and DB_PASS in the .env file.')
        raise SystemExit(1)
    threading.Thread(target=meter_loop, daemon=True).start()
    port = int(os.getenv('PORT', 5000))
    print(f"\n  Admin panel : http://localhost:{port}   (admin / admin123)\n  QR base URL : {base_url()}\n")
    app.run(host='0.0.0.0', port=port, use_reloader=False)
