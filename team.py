from flask import request,redirect,render_template,flash,abort
from werkzeug.security import generate_password_hash as H
D="Arun Kumar,Prakash,Vignesh,Saravanan,Rajesh,Manikandan,Senthil,Ramesh,Ganesh,Velu,Kumaresan,Ashok,Mohan,Selvam,Raja,Anand,Bharath,Gokul,Naveen,Santhosh".split(",")
C="Balamurugan,Suresh,Karthik,Dinesh,Murugan,Ajith,Vimal,Sathish,Deepak,Muthu,Kannan,Siva,Hari,Vinoth,Babu,Irfan,Joseph,Lokesh,Madhan,Praveen".split(",")
# Estimated positions for the demo only; admin can correct them on the map
ANCHOR={"Chathiram Bus Stand":(10.831,78.6933),"Palakarai":(10.811,78.695),"Junction":(10.795,78.6855),"Central Bus Stand":(10.7985,78.6815),
"Mannarpuram":(10.793,78.694),"Airport":(10.765,78.71),"Sembattu":(10.754,78.718),"Mathur":(10.708,78.735),"Anna Nagar Road":(10.702,78.765),
"Police Colony":(10.69,78.775),"Thuppaki Tholichalei / OFT":(10.705,78.79)}

def register(app,db,User,Bus,me,notify,Report,ROUTES,Duty,Pin):
    class Profile(db.Model):
        user_id=db.Column(db.Integer,primary_key=True); years=db.Column(db.Integer); note=db.Column(db.String(200))
    class Done(db.Model):
        report_id=db.Column(db.Integer,primary_key=True); note=db.Column(db.String(200))
    def setup():
        for n in (1,2,3,4):
            stops=ROUTES[n][1]; idx=[i for i,s in enumerate(stops) if s in ANCHOR]
            for a,b in zip(idx,idx[1:]):
                for i in range(a,b+1):
                    f=(i-a)/(b-a); p,q=ANCHOR[stops[a]],ANCHOR[stops[b]]
                    if not db.session.get(Pin,stops[i]): db.session.add(Pin(name=stops[i],lat=p[0]+(q[0]-p[0])*f,lng=p[1]+(q[1]-p[1])*f)); db.session.flush()
        if User.query.filter_by(role="driver").count()<20:
            buses=Bus.query.order_by(Bus.id).limit(9).all()
            for role,code,names in [("driver","DRV",D),("conductor","CON",C)]:
                for u in User.query.filter_by(role=role): u.bus_id=None
                for i,n in enumerate(names):
                    u=User.query.filter_by(role=role,name=n).first()
                    if not u:
                        u=User(name=n,email=f"{role}{i+1}@demo.in",pw=H("Demo@123"),role=role,emp=f"DEMO-{code}-{i+1:03}"); db.session.add(u); db.session.flush()
                    u.bus_id=buses[i].id if i<len(buses) else None
                    db.session.merge(Duty(user_id=u.id,on=i<15))
        db.session.commit()

    def years(u):
        p=db.session.get(Profile,u.id)
        return (p.years,p.note) if p else (3+u.id%12,"Demo record")

    @app.context_processor
    def extra():
        return dict(done={d.report_id:d.note for d in Done.query},experience=years)

    @app.route("/staff/<int:i>",methods=["GET","POST"])
    def staff_page(i):
        u=me(); s=db.get_or_404(User,i)
        if not u or s.role not in ("driver","conductor") or not(u.role=="admin" or u.id==i): abort(403)
        if request.method=="POST":
            if u.role!="admin": abort(403)
            f=request.form; new=f.get("bus_id",type=int); old=s.bus_id
            if new and new!=old:
                for o in User.query.filter(User.role==s.role,User.bus_id==new,User.id!=i): o.bus_id=old; old=None
            s.bus_id=new; s.name=f.get("name","").strip()[:80] or s.name; s.active=f.get("active")=="1"
            db.session.merge(Duty(user_id=i,on=f.get("duty")=="1" and s.active))
            db.session.merge(Profile(user_id=i,years=max(0,min(f.get("years",0,type=int),50)),note=f.get("note","")[:200]))
            db.session.commit(); flash("Staff details saved."); return redirect(f"/staff/{i}")
        d=db.session.get(Duty,i); y,note=years(s)
        return render_template("staff.html",u=u,s=s,years=y,note=note,onduty=bool(d and d.on),buses=Bus.query.all())

    @app.post("/staff/new")
    def staff_new():
        u=me(); f=request.form; role=f.get("role")
        if not u or u.role!="admin" or role not in ("driver","conductor"): abort(403)
        name=f.get("name","").strip()[:80]
        if not name: flash("Enter a name."); return redirect("/dashboard")
        n=User.query.filter_by(role=role).count()+1
        while User.query.filter_by(email=f"{role}{n}@demo.in").first(): n+=1
        s=User(name=name,email=f"{role}{n}@demo.in",pw=H("Demo@123"),role=role,emp=f"DEMO-{'DRV' if role=='driver' else 'CON'}-{n:03}")
        db.session.add(s); db.session.commit(); flash(f"Added. Login: {s.email} / Demo@123"); return redirect(f"/staff/{s.id}")

    @app.post("/solve")
    def solve():
        u=me(); f=request.form
        if not u or u.role!="admin": abort(403)
        r=db.get_or_404(Report,f.get("id",type=int)); note=f.get("note","").strip()[:200]
        if not note: flash("Write what was done.")
        else:
            db.session.merge(Done(report_id=r.id,note=note)); notify([r.user],f"Your {r.kind} report is solved: {note}"); db.session.commit()
        return redirect("/dashboard")
    return setup
