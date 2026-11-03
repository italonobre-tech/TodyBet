"""Servidor local do projeto escolar. Python 3.10+, sem dependências externas."""
from datetime import datetime, timezone
import base64, hashlib, hmac, json, mimetypes, re, secrets, sqlite3, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit
from threading import Lock
ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'tody.sqlite3'
GAMES = json.loads((ROOT / 'data/games.json').read_text())
ATTEMPTS = {}; LOCK = Lock()
def connect():
    db = sqlite3.connect(DB, timeout=15); db.row_factory = sqlite3.Row; return db
def initialize():
    with connect() as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE NOT NULL,name TEXT NOT NULL,team TEXT NOT NULL DEFAULT '',salt TEXT NOT NULL,password TEXT NOT NULL,avatar BLOB,mime TEXT,prefs TEXT NOT NULL DEFAULT '{"favorites":[],"picks":{}}');CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id INTEGER NOT NULL,expires REAL NOT NULL);''')
        db.execute("CREATE TABLE IF NOT EXISTS wallet_transactions(user_id INTEGER NOT NULL, request_id TEXT NOT NULL, kind TEXT NOT NULL, amount INTEGER NOT NULL, balance INTEGER NOT NULL, created REAL NOT NULL, PRIMARY KEY(user_id,request_id))")
def wallet(db,uid):
    rows=db.execute('SELECT * FROM wallet_transactions WHERE user_id=? ORDER BY created DESC,rowid DESC',(uid,)).fetchall()
    return {'demo':True,'balance':rows[0]['balance'] if rows else 0,'transactions':[{'id':r['request_id'],'type':r['kind'],'amount':r['amount'],'balance':r['balance'],'date':datetime.fromtimestamp(r['created'],timezone.utc).isoformat()} for r in rows]}
def digest(password,salt):
    return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600000).hex()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,obj=None,headers=None,raw=None,mime='application/json; charset=utf-8'):
        data=raw if raw is not None else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status)
        for k,v in {'Content-Type':mime,'Content-Length':str(len(data)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin','X-Frame-Options':'DENY',**(headers or {})}.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(data)
    def user(self):
        try:
            c=SimpleCookie(self.headers.get('Cookie',''));self.token=c['tody_session'].value
        except (KeyError,ValueError):return None
        with connect() as db:return db.execute('SELECT users.* FROM users JOIN sessions ON users.id=sessions.user_id WHERE token=? AND expires>?',(hashlib.sha256(self.token.encode()).hexdigest(),time.time())).fetchone()
    def public(self,u):return {'name':u['name'],'team':u['team'],'email':u['email'],'hasAvatar':u['avatar'] is not None}
    def session(self,uid):
        token=secrets.token_urlsafe(32)
        with connect() as db:
            db.execute('DELETE FROM sessions WHERE expires<?',(time.time(),));db.execute('INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),uid,time.time()+28800))
        return {'Set-Cookie':f'tody_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800'}
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/api/me':
            u=self.user();return self.reply(200,{'user':self.public(u),'preferences':json.loads(u['prefs'])}) if u else self.reply(401,{'error':'Entre na sua conta para continuar.'})
        if path.startswith('/api/'):
            u=self.user()
            if not u:return self.reply(401,{'error':'Entre na sua conta para continuar.'})
            if path=='/api/wallet':
                with connect() as db:return self.reply(200,wallet(db,u['id']))
            if path=='/api/games':return self.reply(200,{'games':GAMES,'demo':True})
            if path=='/api/avatar':
                return self.reply(200,raw=u['avatar'],mime=u['mime']) if u['avatar'] else self.reply(404,{'error':'Nenhuma foto cadastrada.'})
            return self.reply(404,{'error':'Rota não encontrada.'})
        if path=='/':path='/index.html'
        allowed={'/index.html','/Index2.html','/Perfil.html','/Carteira.html','/Sobre.html','/Entrada.html','/Cadastro.html','/assets/site.css','/assets/site.js','/assets/auth.js','/assets/demo-api.js','/assets/games-demo.js','/Saldo.html'}
        if path not in allowed:return self.reply(404,{'error':'Página não encontrada.'})
        if path.endswith('.html') and path not in ['/Entrada.html','/Cadastro.html'] and not self.user():return self.reply(303,{},headers={'Location':'/Entrada.html'})
        file=ROOT/path.lstrip('/')
        self.reply(200,raw=file.read_bytes(),mime=mimetypes.guess_type(str(file))[0] or 'application/octet-stream')
    def do_POST(self):self.mutate()
    def do_PUT(self):self.mutate()
    def do_DELETE(self):self.mutate()
    def mutate(self):
        origin=self.headers.get('Origin');host=self.headers.get('Host','')
        if origin and origin!=f'http://{host}':return self.reply(403,{'error':'Origem não permitida.'})
        if self.headers.get('Sec-Fetch-Site')=='cross-site':return self.reply(403,{'error':'Origem não permitida.'})
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.reply(415,{'error':'Envie JSON.'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n<0 or n>3_000_000:return self.reply(413,{'error':'Arquivo grande demais. Limite: 2 MB.'})
            body=json.loads(self.rfile.read(n) or b'{}')
            if not isinstance(body,dict):raise ValueError()
        except (ValueError,UnicodeDecodeError):return self.reply(400,{'error':'Dados inválidos.'})
        path=urlsplit(self.path).path
        if path in ['/api/register','/api/login'] and self.command=='POST':
            key=self.client_address[0]
            with LOCK:
                ATTEMPTS[key]=[t for t in ATTEMPTS.get(key,[]) if t>time.time()-60]
                if len(ATTEMPTS[key])>=15:return self.reply(429,{'error':'Muitas tentativas. Aguarde um minuto.'})
                ATTEMPTS[key].append(time.time())
            email=str(body.get('email','')).strip().lower();password=body.get('password','');name=str(body.get('name','')).strip()
            if not isinstance(password,str) or not 8<=len(password)<=128 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254:return self.reply(400,{'error':'Confira o e-mail e use uma senha de 8 a 128 caracteres.'})
            with connect() as db:
                if path=='/api/register':
                    if not 1<=len(name)<=35:return self.reply(400,{'error':'Informe um nome de até 35 caracteres.'})
                    salt=secrets.token_hex(16)
                    try:uid=db.execute('INSERT INTO users(email,name,salt,password) VALUES(?,?,?,?)',(email,name,salt,digest(password,salt))).lastrowid;db.commit()
                    except sqlite3.IntegrityError:return self.reply(409,{'error':'Este e-mail já foi cadastrado. Acesse sua conta.'})
                else:
                    u=db.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
                    computed=digest(password,u['salt'] if u else '00'*16)
                    if not u or not hmac.compare_digest(computed,u['password']):return self.reply(401,{'error':'E-mail ou senha não conferem.'})
                    uid=u['id']
            return self.reply(200,{'ok':True},headers=self.session(uid))
        u=self.user()
        if not u:return self.reply(401,{'error':'Sua sessão terminou. Entre novamente.'})
        if path=='/api/logout' and self.command=='POST':
            with connect() as db:db.execute('DELETE FROM sessions WHERE token=?',(hashlib.sha256(self.token.encode()).hexdigest(),))
            return self.reply(200,{'ok':True},headers={'Set-Cookie':'tody_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'})
        if path=='/api/wallet/transactions' and self.command=='POST':
            amount=body.get('amount');kind=body.get('type');request_id=body.get('requestId')
            if type(amount) is not int or not 1<=amount<=10000 or kind not in ['deposit','withdraw'] or not isinstance(request_id,str) or not 1<=len(request_id)<=100:return self.reply(400,{'error':'Informe de 1 a 10.000 créditos inteiros.'})
            with connect() as db:
                db.execute('BEGIN IMMEDIATE')
                prior=db.execute('SELECT * FROM wallet_transactions WHERE user_id=? AND request_id=?',(u['id'],request_id)).fetchone()
                if prior:
                    if prior['amount']!=amount or prior['kind']!=kind:return self.reply(409,{'error':'Operação já utilizada com outros dados.'})
                    return self.reply(200,wallet(db,u['id']))
                current=wallet(db,u['id'])['balance']
                if kind=='withdraw' and amount>current:return self.reply(400,{'error':'Você não tem créditos suficientes para essa retirada simulada.'})
                balance=current+(amount if kind=='deposit' else -amount)
                if balance>1000000:return self.reply(400,{'error':'Limite da demonstração: 1.000.000 de créditos.'})
                db.execute('INSERT INTO wallet_transactions VALUES(?,?,?,?,?,?)',(u['id'],request_id,kind,amount,balance,time.time()))
                data=wallet(db,u['id']);db.commit()
            return self.reply(200,data)
        if path=='/api/profile' and self.command=='PUT':
            name=body.get('name');team=body.get('team','')
            if not isinstance(name,str) or not 1<=len(name.strip())<=35 or not isinstance(team,str) or len(team)>50:return self.reply(400,{'error':'Confira seu nome e seu time.'})
            with connect() as db:db.execute('UPDATE users SET name=?,team=? WHERE id=?',(name.strip(),team.strip(),u['id']))
            return self.reply(200,{'ok':True})
        if path=='/api/preferences' and self.command=='PUT':
            fav=body.get('favorites');picks=body.get('picks');ids={g['id'] for g in GAMES};upcoming={g['id'] for g in GAMES if g['stage']=='upcoming'}
            if not isinstance(fav,list) or len(fav)>12 or any(not isinstance(i,str) or i not in ids for i in fav) or not isinstance(picks,dict) or any(k not in upcoming or v not in ['a','draw','b'] for k,v in picks.items()):return self.reply(400,{'error':'Escolhas inválidas. Use apenas partidas que ainda não começaram.'})
            with connect() as db:db.execute('UPDATE users SET prefs=? WHERE id=?',(json.dumps({'favorites':list(dict.fromkeys(fav)),'picks':picks}),u['id']))
            return self.reply(200,{'ok':True})
        if path=='/api/avatar' and self.command in ['PUT','DELETE']:
            data=mime=None
            if self.command=='PUT':
                try:data=base64.b64decode(body.get('image',''),validate=True)
                except (ValueError,TypeError):return self.reply(400,{'error':'Foto inválida.'})
                if not data or len(data)>2*1024*1024:return self.reply(400,{'error':'Escolha uma imagem de até 2 MB.'})
                mime='image/png' if data.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if data.startswith(b'\xff\xd8\xff') else 'image/webp' if data[:4]==b'RIFF' and data[8:12]==b'WEBP' else None
                if not mime:return self.reply(400,{'error':'Use PNG, JPG ou WebP.'})
            with connect() as db:db.execute('UPDATE users SET avatar=?,mime=? WHERE id=?',(data,mime,u['id']))
            return self.reply(200,{'ok':True})
        self.reply(404,{'error':'Rota não encontrada.'})
if __name__=='__main__':
    initialize()
    print('TodyBet: abra http://127.0.0.1:8000  |  Ctrl+C para encerrar',flush=True)
    try:ThreadingHTTPServer(('127.0.0.1',8000),Handler).serve_forever()
    except KeyboardInterrupt:print('\nServidor encerrado.')
