import os, secrets, hashlib, hmac
import psycopg
from psycopg.rows import dict_row
from flask import Flask, request, session, redirect, url_for, render_template_string, abort, jsonify
from assignments import TASKS, POSTER, BONUS
from scoring import score_rows

app=Flask(__name__); app.secret_key=os.environ['SESSION_SECRET']; ADMIN=os.environ['ADMIN_PASSWORD']
app.config.update(MAX_CONTENT_LENGTH=16384, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.environ.get('HTTPS','1')=='1')
NAMES=list(TASKS)
CATS=['Poster Recreation','Human Scavenger Hunt','Undercover Challenge','Christmas Bonus']
class Connection:
    def __enter__(self):
        self.c=psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row, prepare_threshold=None, sslmode='require', connect_timeout=10)
        return self
    def __exit__(self,*args):
        try: return self.c.__exit__(*args)
        finally: self.c.close()
    def execute(self,sql,args=()): return self.c.execute(sql.replace('?', '%s'),args)
def db(): return Connection()
def seed():
    with db() as c:
        c.execute('SELECT pg_advisory_xact_lock(742019)')
        for name,(hunt,prank,team) in TASKS.items():
            c.execute('INSERT INTO people(name) VALUES(?) ON CONFLICT(name) DO NOTHING',(name,))
            person=c.execute('SELECT id FROM people WHERE name=?',(name,)).fetchone()['id']
            for i,body in enumerate([POSTER,'Take a photo with someone who '+hunt,prank,team+': '+BONUS[team]]):
                c.execute('INSERT INTO missions(person,category,body) VALUES(?,?,?) ON CONFLICT(person,category) DO NOTHING',(person,i,body))
@app.cli.command('seed')
def seed_command(): seed()
def digest(t): return hashlib.sha256(t.encode()).hexdigest()
def csrf():
    if 'csrf' not in session: session['csrf']=secrets.token_urlsafe(24)
    return session['csrf']
app.jinja_env.globals.update(csrf=csrf,cats=CATS)
@app.before_request
def protect():
    if request.method=='POST' and not hmac.compare_digest(session.get('csrf','!'),request.form.get('csrf','')): abort(403)
@app.after_request
def headers(r):
    r.headers['Cache-Control']='no-store'; r.headers['Referrer-Policy']='no-referrer'; r.headers['X-Content-Type-Options']='nosniff'; r.headers['X-Frame-Options']='DENY'; return r
def admin():
    if not session.get('admin'): abort(403)
def player():
    if not session.get('person'): abort(403)
    with db() as c: p=c.execute('SELECT token_hash FROM people WHERE id=?',(session['person'],)).fetchone()
    if not p or not hmac.compare_digest(p['token_hash'] or '',session.get('token_hash','!')): session.clear(); abort(403)
    return session['person']
def unlocked(c,p): return c.execute("SELECT count(*) FROM submissions s JOIN missions m ON m.id=s.mission WHERE m.person=? AND m.category<3 AND s.status='approved'",(p,)).fetchone()['count']==3
def team_members(c,p):
    name=c.execute('SELECT name FROM people WHERE id=?',(p,)).fetchone()['name']
    team=TASKS[name][2]
    return [r['id'] for r in c.execute('SELECT id,name FROM people') if r['name'] in TASKS and TASKS[r['name']][2]==team]
def scoring(c):
    rows=c.execute("SELECT s.id,s.batch,m.person,m.category FROM submissions s JOIN missions m ON m.id=s.mission WHERE s.status='approved' ORDER BY s.created,s.id").fetchall()
    return score_rows(rows)

BASE='''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><meta charset="utf-8"><title>Operation Christmas</title><style>
*{box-sizing:border-box}body{margin:0;background:#102e27;color:#fff8e7;font:16px system-ui;line-height:1.5}main{max-width:820px;margin:auto;padding:24px 16px}a{color:#ffdb88}header{display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap}h1{font-size:clamp(26px,6vw,42px);line-height:1.1}h2{font-size:21px}small,.muted{color:#c3d8ce}section{background:#20483b;border:1px solid #46705e;padding:18px;border-radius:16px;margin:16px 0}button,.btn{background:#a92d40;color:white;border:0;border-radius:9px;padding:10px 16px;font:inherit;font-weight:650;cursor:pointer;display:inline-block;text-decoration:none}button.secondary{background:#456758}input,textarea{width:100%;padding:10px;border:1px solid #6a8a7c;border-radius:8px;background:#132f27;color:white;font:inherit;margin:6px 0 12px}textarea{min-height:70px}img{max-width:100%;max-height:380px;border-radius:8px}table{width:100%;border-collapse:collapse}td,th{padding:10px 5px;text-align:left;border-bottom:1px solid #46705e}td:last-child,th:last-child{text-align:right}.gold{color:#ffdb88}.pill{font-size:13px;padding:4px 8px;background:#365b4b;border-radius:20px}.row{display:flex;justify-content:space-between;gap:10px;align-items:center;flex-wrap:wrap}details{margin:12px 0}summary{cursor:pointer}form.inline{display:inline}pre{white-space:pre-wrap;overflow-wrap:anywhere}p{white-space:pre-wrap}.bar{height:8px;background:#456758;border-radius:8px;overflow:hidden}.bar span{display:block;height:100%;background:#ffdb88}</style></head><body><main><header><a href="/">🎄 OPERATION CHRISTMAS</a><a href="/leaderboard">🏆 Leaderboard</a>{% if session.person or session.admin %}<form class="inline" method="post" action="/logout"><input type="hidden" name="csrf" value="{{csrf()}}"><button class="secondary">Log out</button></form>{% endif %}</header>BODY</main></body></html>'''
def page(body,**kw): return render_template_string(BASE.replace('BODY',body),**kw)
@app.get('/')
def home():
    if session.get('admin'): return redirect('/admin')
    if session.get('person'): return redirect('/missions')
    return page('<h1>Santa’s Secret Service</h1><section>Use the private invitation link sent by your host to unlock your missions.</section><a href="/admin/login">Host login</a>')
@app.get('/invite/<token>')
def invite(token):
    with db() as c: p=c.execute('SELECT id FROM people WHERE token_hash=?',(digest(token),)).fetchone()
    if not p: abort(404)
    session.clear(); session['person']=p['id']; session['token_hash']=digest(token); return redirect('/missions')
@app.post('/logout')
def logout(): session.clear(); return redirect('/')
@app.get('/missions')
def missions():
    p=player()
    with db() as c:
        c.execute('SELECT pg_advisory_xact_lock_shared(742019)')
        person=c.execute('SELECT name FROM people WHERE id=?',(p,)).fetchone(); ms=c.execute('''SELECT m.*,s.id sid,s.status,s.feedback FROM missions m LEFT JOIN submissions s ON s.id=(SELECT max(id) FROM submissions WHERE mission=m.id) WHERE m.person=? ORDER BY category''',(p,)).fetchall(); points,totals=scoring(c); bonus=unlocked(c,p); members=team_members(c,p); ready=sum(unlocked(c,x) for x in members)
    return page('''<h1>Agent {{person.name}}</h1><h2 class="gold">{{total}} points</h2><p>Keep your missions secret. Send evidence to the host on WhatsApp, then mark the mission submitted.</p>{% for m in ms %}<section><h2>{{'🎁 ' if m.category==3 else '🎯 '}}{{cats[m.category]}}</h2>{% if m.category==3 and not bonus %}<p>🔒 Unlocks after all three regular missions are approved.</p>{% elif not m.body %}<p>Your host has not assigned this mission yet.</p>{% else %}<p>{{m.body}}</p>{% if m.status=='approved' %}<b class="gold">✓ Approved · +{{points[m.sid]}} points</b>{% elif m.status=='pending' %}<b>⏳ Awaiting host approval</b>{% elif m.category==3 and ready<team_size %}<p>⏳ Waiting for your team: {{ready}}/{{team_size}} agents ready. Find your teammates without revealing other missions.</p>{% else %}{% if m.status=='rejected' %}<p>Submission rejected. {{m.feedback}} You may try again.</p>{% endif %}<form method="post" action="/submit/{{m.id}}"><input type="hidden" name="csrf" value="{{csrf()}}"><button>Mark as submitted</button></form>{% endif %}{% endif %}</section>{% endfor %}<script>let editing=false;document.addEventListener('input',()=>editing=true);setInterval(()=>{if(!editing)location.reload()},15000)</script>''',person=person,ms=ms,points=points,total=totals.get(p,0),bonus=bonus,ready=ready,team_size=len(members))
@app.post('/submit/<int:mid>')
def submit(mid):
    p=player()
    try:
        with db() as c:
            c.execute('SELECT pg_advisory_xact_lock(742019)')
            m=c.execute('SELECT * FROM missions WHERE id=? AND person=?',(mid,p)).fetchone()
            if not m or not m['body']: abort(403)
            if m['category']==3:
                members=team_members(c,p)
                if not all(unlocked(c,x) for x in members): abort(403,'Wait for every teammate to qualify.')
                batch=secrets.token_hex(16)
                for x in [p]+[x for x in members if x!=p]:
                    target=c.execute('SELECT id FROM missions WHERE person=? AND category=3',(x,)).fetchone()['id']
                    c.execute('INSERT INTO submissions(mission,batch,submitted_by,created) VALUES(?,?,?,clock_timestamp())',(target,batch,p))
            else: c.execute('INSERT INTO submissions(mission,submitted_by,created) VALUES(?,?,clock_timestamp())',(mid,p))
    except psycopg.errors.UniqueViolation: abort(409,'Already submitted.')
    return redirect('/missions')
@app.get('/api/leaderboard')
def leaderboard_data():
    with db() as c:
        c.execute('SELECT pg_advisory_xact_lock_shared(742019)')
        _,totals=scoring(c); rows=c.execute("SELECT p.id,p.name,count(s.id) n FROM people p LEFT JOIN missions m ON m.person=p.id LEFT JOIN submissions s ON s.mission=m.id AND s.status='approved' GROUP BY p.id").fetchall()
    return jsonify(sorted([dict(name=r['name'],score=totals.get(r['id'],0),completed=r['n']) for r in rows],key=lambda r:(-r['score'],-r['completed'],r['name'])))
@app.get('/leaderboard')
def leaderboard(): return page('''<h1>🏆 Christmas Leaderboard</h1><p class="muted">Live · Approved missions only</p><section><table><thead><tr><th>Rank</th><th>Agent</th><th>Done</th><th>Points</th></tr></thead><tbody id="board"></tbody></table></section><small id="updated"></small><script>async function refresh(){try{let r=await fetch('/api/leaderboard',{cache:'no-store'});if(!r.ok)throw Error();let data=await r.json(),b=document.getElementById('board');b.replaceChildren();let rank=0,last=null;data.forEach((p,i)=>{if(last!==p.score)rank=i+1;last=p.score;let tr=document.createElement('tr');[rank<=3?['🥇','🥈','🥉'][rank-1]:rank,p.name,p.completed+'/4',p.score].forEach(v=>{let td=document.createElement('td');td.textContent=v;tr.append(td)});b.append(tr)});document.getElementById('updated').textContent='Updated '+new Date().toLocaleTimeString()}catch(e){document.getElementById('updated').textContent='Connection lost. Retrying…'}}refresh();setInterval(refresh,2000)</script>''')
@app.route('/admin/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        if not hmac.compare_digest(request.form.get('password','').encode(),ADMIN.encode()): abort(403,'Incorrect password')
        session.clear(); session['admin']=True; return redirect('/admin')
    return page('<h1>Host login</h1><section><form method="post"><input type="hidden" name="csrf" value="{{csrf()}}"><input type="password" name="password" required autocomplete="current-password"><button>Enter control room</button></form></section>')
@app.get('/admin')
def dashboard():
    admin()
    with db() as c:
        c.execute('SELECT pg_advisory_xact_lock_shared(742019)')
        people=c.execute('SELECT * FROM people ORDER BY name').fetchall(); ms=c.execute('SELECT * FROM missions ORDER BY category').fetchall(); subs=c.execute('SELECT s.id,s.status,s.created,s.feedback,s.batch,m.body,m.category,p.name FROM submissions s JOIN missions m ON m.id=s.mission JOIN people p ON p.id=m.person WHERE s.batch IS NULL OR m.person=s.submitted_by ORDER BY s.id').fetchall(); points,totals=scoring(c)
    return page('''<h1>🎅 Santa’s Control Room</h1><a href="/admin?refresh=1">Refresh submissions</a><h2>Pending reviews ({{subs|selectattr('status','equalto','pending')|list|length}})</h2>{% for s in subs if s.status=='pending' %}<section><div class="row"><b>{{s.name}} · {{cats[s.category]}}</b><small>{{s.created}}</small></div><p>{{s.body}}</p><p>Check WhatsApp evidence from {{s.name}}.</p><form method="post" action="/review/{{s.id}}"><input type="hidden" name="csrf" value="{{csrf()}}"><input name="feedback" placeholder="Optional rejection feedback"><button name="decision" value="approved">Approve</button> <button class="secondary" name="decision" value="rejected">Reject</button></form></section>{% else %}<p>No pending submissions.</p>{% endfor %}<h2>Participants & assignments</h2>{% for p in people %}<section><details><summary><b>{{p.name}}</b> · {{totals.get(p.id,0)}} pts · {{'Link issued' if p.token_hash else 'No link issued'}}</summary><form method="post" action="/token/{{p.id}}"><input type="hidden" name="csrf" value="{{csrf()}}"><button class="secondary">{{'Replace private link' if p.token_hash else 'Generate private link'}}</button></form><form method="post" action="/assign/{{p.id}}"><input type="hidden" name="csrf" value="{{csrf()}}">{% for m in ms if m.person==p.id and m.category<3 %}<label>{{cats[m.category]}}</label><textarea name="m{{m.id}}">{{m.body}}</textarea>{% endfor %}<button>Save missions</button></form></details></section>{% endfor %}<h2>Review history</h2>{% for s in subs if s.status!='pending' %}<details><summary>{{s.name}} · {{cats[s.category]}} · {{s.status}} {{points.get(s.id,0)}} pts</summary><p>Check WhatsApp evidence from {{s.name}}.</p><p>{{s.feedback}}</p></details>{% endfor %}''',people=people,ms=ms,subs=subs,points=points,totals=totals)
@app.post('/assign/<int:p>')
def assign(p):
    admin()
    with db() as c:
        c.execute('SELECT pg_advisory_xact_lock(742019)')
        for m in c.execute('SELECT id FROM missions WHERE person=? AND category<3',(p,)).fetchall():
            if c.execute('SELECT 1 FROM submissions WHERE mission=?',(m['id'],)).fetchone(): continue
            c.execute('UPDATE missions SET body=? WHERE id=?',(request.form.get('m'+str(m['id']),'').strip()[:4000],m['id']))
    return redirect('/admin')
@app.post('/token/<int:p>')
def token(p):
    admin(); t=secrets.token_urlsafe(32)
    with db() as c:
        person=c.execute('SELECT name FROM people WHERE id=?',(p,)).fetchone()
        if not person: abort(404)
        c.execute('UPDATE people SET token_hash=? WHERE id=?',(digest(t),p))
    link=os.environ.get('PUBLIC_URL',request.host_url).rstrip('/')+'/invite/'+t
    return page('<h1>Private link for {{name}}</h1><section><p>Copy and send privately. This link is shown only once.</p><input id="link" readonly value="{{link}}"><button onclick="navigator.clipboard.writeText(document.getElementById(\'link\').value)">Copy link</button></section><a href="/admin">Back to admin</a>',name=person['name'],link=link)
@app.post('/review/<int:sid>')
def review(sid):
    admin(); decision=request.form.get('decision')
    if decision not in ('approved','rejected'): abort(400)
    with db() as c:
        c.execute('SELECT pg_advisory_xact_lock(742019)')
        row=c.execute('SELECT batch FROM submissions WHERE id=?',(sid,)).fetchone()
        if not row: abort(404)
        if row['batch']: c.execute("UPDATE submissions SET status=?,feedback=? WHERE batch=? AND status='pending'",(decision,request.form.get('feedback','')[:1000],row['batch']))
        else: c.execute("UPDATE submissions SET status=?,feedback=? WHERE id=? AND status='pending'",(decision,request.form.get('feedback','')[:1000],sid))
    return redirect('/admin')
if __name__=='__main__': app.run(host='127.0.0.1',port=int(os.environ.get('PORT',5000)))
