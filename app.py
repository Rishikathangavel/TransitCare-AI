import os,csv,io,uuid,secrets
from datetime import datetime
from flask import Flask,request,session,redirect,render_template,flash,abort,Response,url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash as H,check_password_hash
from ai.classifier import classify

app=Flask(__name__)
app.config.update(SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(16),MAX_CONTENT_LENGTH=4*1024*1024,
 SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL","mysql+pymysql://root:@localhost/transitcare?charset=utf8mb4"))
db=SQLAlchemy(app); C=db.Column; I=db.Integer; S=db.String; T=db.Text
def FK(t): return C(I,db.ForeignKey(t+".id"))
def now(): return C(db.DateTime,default=datetime.now)
class Bus(db.Model):
    id=C(I,primary_key=True); number=C(S(30),unique=True); kind=C(S(40)); route=C(I); demo=C(db.Boolean,default=False)
class User(db.Model):
    id=C(I,primary_key=True); name=C(S(80)); email=C(S(120),unique=True); pw=C(S(255)); role=C(S(20),index=True)
    emp=C(S(20)); bus_id=FK("bus"); active=C(db.Boolean,default=True); bus=db.relationship(Bus)
class Stop(db.Model):
    id=C(I,primary_key=True); route=C(I,index=True); seq=C(I); name=C(S(80))
class Schedule(db.Model):
    id=C(I,primary_key=True); bus_id=FK("bus"); time=C(S(10)); sample=C(db.Boolean,default=False); bus=db.relationship(Bus)
class Complaint(db.Model):
    id=C(I,primary_key=True); user_id=FK("user"); bus_id=FK("bus"); text=C(T); category=C(S(40)); photo=C(S(80))
    status=C(S(30),default="Submitted"); shared=C(db.Boolean,default=False); at=now()
    user=db.relationship(User); bus=db.relationship(Bus)
class Log(db.Model):
    id=C(I,primary_key=True); complaint_id=FK("complaint"); by=C(S(80)); note=C(T); private=C(db.Boolean,default=True); at=now()
class Note(db.Model):
    id=C(I,primary_key=True); user_id=FK("user"); msg=C(S(200)); at=now()
class Report(db.Model):
    id=C(I,primary_key=True); user_id=FK("user"); kind=C(S(30)); text=C(T); bus_id=FK("bus"); at=now()
    user=db.relationship(User); bus=db.relationship(Bus)

R1="Chathiram Bus Stand,Teppakulam,Singarathope,Marakkadai,Market,Palakarai,Warehouse,Melapudur,Joseph Hospital,Junction,Central Bus Stand,Mannarpuram,Subramaniyapuram,Jail Corner,Palpannai,Airport".split(",")
R2=R1+["Puthu Theru","Morai City","Sembattu"]
TRUNK=R2+"Gundur,MIET College,Mathur,Ayyampatti,Kumbakudi,Anna Nagar Road".split(",")
ROUTES={1:("Chathiram – Airport",R1),2:("Chathiram – Sembattu",R2),
 3:("Chathiram – Police Colony",TRUNK+["Anna Nagar Phase 1","Anna Nagar Phase 2","Anna Nagar Phase 3","Samathuvapuram","Police Colony"]),
 4:("Chathiram – Thuppaki Tholichalei / OFT",TRUNK+["Pungankudi","HAPP","Thuppaki Tholichalei / OFT"])}
# Sample return routes: 5-8 are routes 1-4 reversed, run by the same buses
for n,end in zip(range(1,5),["Airport","Sembattu","Police Colony","Thuppaki Tholichalei / OFT"]):
    ROUTES[n+4]=(f"{end} – Chathiram",ROUTES[n][1][::-1])
app.jinja_env.filters["back"]=lambda t:f"{(int(t[:2])+2)%24:02}{t[2:]}"
STATUS=["Submitted","Under Review","Verified","Forwarded to Staff","Explanation Pending","Explanation Submitted","Under Investigation","Action Taken","Resolved","Rejected"]
KINDS={"passenger":["Feedback","Lost and Found","Emergency","Crowd level"],"driver":["Maintenance","Route delay","Start Trip","End Trip"],"conductor":["Maintenance","Crowd level","Operational issue"],"admin":[]}

def seed():
    db.create_all()
    if User.query.first(): return
    for r,(_,stops) in ROUTES.items():
        db.session.add_all([Stop(route=r,seq=i,name=n) for i,n in enumerate(stops,1)])
    buses=[Bus(number="DEMO-E1",kind="Government Electric",route=1,demo=True),Bus(number="DEMO-P2",kind="Private",route=2,demo=True)]
    buses+=[Bus(number=n,kind="Government",route=3) for n in ["59C","59E","59F","59G","59H"]]
    buses+=[Bus(number=n,kind="Private",route=4) for n in ["RRS","CVS"]]
    db.session.add_all(buses); db.session.flush()
    pw=H("Demo@123")
    def add(n,e,role,emp=None,b=None): db.session.add(User(name=n,email=e,pw=pw,role=role,emp=emp,bus_id=b.id if b else None))
    add("Transport Officer","admin@demo.in","admin"); add("Demo Passenger","passenger@demo.in","passenger")
    mine=[buses[0],buses[1],buses[2],buses[7],buses[8]]
    for role,p,names in [("driver","DRV","Arun Kumar,Prakash,Vignesh,Saravanan,Rajesh"),("conductor","CON","Karthik,Suresh,Balamurugan,Dinesh,Murugan")]:
        for i,(n,b) in enumerate(zip(names.split(","),mine),1): add(n,f"{role}{i}@demo.in",role,f"DEMO-{p}-{i:03}",b)
    db.session.commit()

def sample_times():
    old=Schedule.query.filter_by(sample=True).all()
    if any(x.time!="08:00" for x in old): return
    for x in old: db.session.delete(x)
    for i,b in enumerate(Bus.query.order_by(Bus.id).limit(9)):
        for trip in range(3):
            m=360+i*20+trip*240
            db.session.add(Schedule(bus_id=b.id,time=f"{m//60:02}:{m%60:02}",sample=True))
    db.session.commit()

def me(): 
    u=db.session.get(User,session.get("uid",0))
    return u if u and u.active else None
def notify(users,msg):
    for u in users: db.session.add(Note(user_id=u.id,msg=msg))
def admins(): return User.query.filter_by(role="admin").all()
def crew(bus_id): return User.query.filter(User.bus_id==bus_id,User.role.in_(["driver","conductor"])).all() if bus_id else []

import live

@app.before_request
def csrf():
    session.setdefault("csrf",secrets.token_hex(16))
    if request.method=="POST" and request.form.get("csrf")!=session["csrf"]: abort(400)

@app.route("/",methods=["GET","POST"])
def login():
    if me(): return redirect("/dashboard")
    if request.method=="POST":
        f=request.form; email=f.get("email","").strip().lower(); pw=f.get("password",""); role=f.get("role")
        u=User.query.filter_by(email=email).first()
        if f.get("mode")=="register":
            if u or len(pw)<8 or "@" not in email or not f.get("name"): flash("Use a new email, your name and 8+ character password.")
            else:
                db.session.add(User(name=f["name"][:80],email=email,pw=H(pw),role="passenger")); db.session.commit(); flash("Account created. Sign in now.")
        elif u and u.active and u.role==role and check_password_hash(u.pw,pw):
            session.clear(); session["uid"]=u.id; log_event(u,"Signed in"); db.session.commit(); return redirect("/dashboard")
        else: flash("Email, password or portal is wrong.")
        return redirect("/")
    return render_template("login.html")

@app.post("/logout")
def logout():
    u=me()
    if u: log_event(u,"Signed out"); db.session.commit()
    session.clear(); flash("Signed out."); return redirect("/")

@app.route("/dashboard")
def dashboard():
    u=me()
    if not u: return redirect("/")
    a=u.role=="admin"
    q=Complaint.query.order_by(Complaint.id.desc())
    if u.role=="passenger": q=q.filter_by(user_id=u.id)
    elif not a: q=q.filter(db.or_(Complaint.user_id==u.id,db.and_(Complaint.shared,Complaint.bus_id==u.bus_id)))
    comps=q.all()
    logs={c.id:[l for l in Log.query.filter_by(complaint_id=c.id) if a or not l.private or l.by==u.name] for c in comps}
    src,dst=request.args.get("src"),request.args.get("dst"); found=[]
    if src and dst:
        found=[n for n,(_,s) in ROUTES.items() if src in s and dst in s and s.index(src)<s.index(dst)]
    buses=Bus.query.order_by(Bus.route).all()
    stats={"Buses":len(buses),"Routes":len(ROUTES),"Passengers":User.query.filter_by(role="passenger").count(),
     "Drivers":User.query.filter_by(role="driver").count(),"Conductors":User.query.filter_by(role="conductor").count(),
     "Pending":sum(c.status not in ("Resolved","Rejected") for c in comps),"Resolved":sum(c.status=="Resolved" for c in comps)} if a else {}
    chart={}
    for c in comps: chart[c.category]=chart.get(c.category,0)+1
    reports=Report.query.order_by(Report.id.desc())
    if not a: reports=reports.filter_by(user_id=u.id)
    return render_template("dash.html",u=u,comps=comps,logs=logs,buses=buses,routes=ROUTES,found=found,stats=stats,chart=chart,
     stops=sorted({s for _,l in ROUTES.values() for s in l}),scheds=Schedule.query.order_by(Schedule.time).all(),kinds=KINDS[u.role],STATUS=STATUS,
     notes=Note.query.filter_by(user_id=u.id).order_by(Note.id.desc()).limit(8),reports=reports.limit(20),
     users=User.query.filter(User.role!="admin").all() if a else [])

@app.post("/act/<what>")
def act(what):
    u=me(); f=request.form
    if not u: return redirect("/")
    bus=f.get("bus_id",type=int)
    if u.role in ("driver","conductor"): bus=u.bus_id
    a=u.role=="admin"
    if what=="complaint" and not a and f.get("text","").strip():
        name=None; p=request.files.get("photo")
        if p and p.filename:
            ext=p.filename.rsplit(".",1)[-1].lower(); head=p.stream.read(8); p.stream.seek(0)
            if ext in ("jpg","jpeg","png") and (head.startswith(b"\xff\xd8") or head.startswith(b"\x89PNG")):
                name=f"{uuid.uuid4().hex}.{ext}"; p.save(os.path.join(app.static_folder,"uploads",name))
            else: flash("Only JPG or PNG photos are accepted."); return redirect("/dashboard")
        c=Complaint(user_id=u.id,bus_id=bus,text=f["text"][:1000],category=classify(f["text"]),photo=name,shared=u.role=="passenger")
        db.session.add(c); db.session.flush()
        notify(admins()+(crew(bus) if c.shared else []),f"New complaint #{c.id}: {c.category}")
    elif what=="report" and f.get("kind") in KINDS[u.role]:
        db.session.add(Report(user_id=u.id,bus_id=bus,kind=f["kind"],text=f.get("text","")[:500]))
        notify(admins(),f"{f['kind']} from {u.name}")
    elif what=="explain" and u.role in ("driver","conductor") and f.get("text"):
        c=db.get_or_404(Complaint,f.get("id",type=int))
        if not (c.shared and c.bus_id==u.bus_id): abort(403)
        c.status="Explanation Submitted"; db.session.add(Log(complaint_id=c.id,by=u.name,note=f["text"][:500]))
        notify(admins(),f"Explanation received for #{c.id}")
    elif what=="status" and a and f.get("status") in STATUS:
        c=db.get_or_404(Complaint,f.get("id",type=int)); note=f.get("note","").strip()
        if f["status"] in ("Resolved","Rejected") and not note: flash("Add a reason before resolving or rejecting."); return redirect("/dashboard")
        c.status=f["status"]; c.bus_id=bus or c.bus_id
        if c.status in ("Forwarded to Staff","Explanation Pending"):
            c.shared=True; notify(crew(c.bus_id),f"Please explain complaint #{c.id}")
        public=c.status in ("Resolved","Rejected")
        db.session.add(Log(complaint_id=c.id,by=u.name,note=f"{c.status}: {note}",private=not public))
        notify([c.user],f"Complaint #{c.id} is now {c.status}")
    elif what=="bus" and a and f.get("number") and f.get("route",type=int) in (1,2,3,4):
        r=f.get("route",type=int); kind={1:"Government Electric",2:"Private",3:"Government",4:"Private"}[r]
        if Bus.query.filter_by(number=f["number"]).first(): flash("That bus number already exists.")
        else: db.session.add(Bus(number=f["number"][:30],route=r,kind=kind,demo=True))
    elif what=="schedule" and a and bus and f.get("time"):
        db.session.add(Schedule(bus_id=bus,time=f["time"]))
    elif what=="delschedule" and a:
        db.session.delete(db.get_or_404(Schedule,f.get("id",type=int)))
    elif what=="delbus" and a:
        b=db.get_or_404(Bus,bus)
        if crew(b.id) or Complaint.query.filter_by(bus_id=b.id).first() or Report.query.filter_by(bus_id=b.id).first(): flash("Bus has staff or history, so it cannot be deleted.")
        else: Schedule.query.filter_by(bus_id=b.id).delete(); db.session.delete(b)
    else: flash("Check the form and try again."); return redirect("/dashboard")
    db.session.commit(); flash("Saved."); return redirect("/dashboard")

@app.route("/export.csv")
def export():
    u=me()
    if not u or u.role!="admin": abort(403)
    o=io.StringIO(); w=csv.writer(o); w.writerow(["id","date","bus","category","status","text"])
    for c in Complaint.query:
        t=c.text if not c.text.startswith(("=","+","-","@")) else "'"+c.text
        w.writerow([c.id,c.at,c.bus.number if c.bus else "",c.category,c.status,t])
    return Response(o.getvalue(),mimetype="text/csv",headers={"Content-Disposition":"attachment; filename=complaints.csv"})

import team
log_event,Duty,Pin=live.register(app,db,User,Bus,me,ROUTES)
setup_team=team.register(app,db,User,Bus,me,notify,Report,ROUTES,Duty,Pin)
def t12(t): return f"{(int(t[:2])%12) or 12}:{t[3:5]} {'PM' if int(t[:2])>=12 else 'AM'}"
app.jinja_env.filters["t12"]=t12
with app.app_context(): seed(); sample_times(); setup_team()
if __name__=="__main__":
    if os.getenv("HTTPS"): app.run(host="0.0.0.0",ssl_context="adhoc")
    else: app.run()
