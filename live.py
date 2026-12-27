from datetime import datetime,timedelta
from flask import request,redirect,flash,abort,jsonify

def register(app,db,User,Bus,me,ROUTES):
    class Duty(db.Model):
        user_id=db.Column(db.Integer,primary_key=True); on=db.Column(db.Boolean,default=False)
    class Pos(db.Model):
        bus_id=db.Column(db.Integer,primary_key=True); lat=db.Column(db.Float); lng=db.Column(db.Float); at=db.Column(db.DateTime)
    class Pin(db.Model):
        name=db.Column(db.String(80),primary_key=True); lat=db.Column(db.Float); lng=db.Column(db.Float)
    class Event(db.Model):
        id=db.Column(db.Integer,primary_key=True); who=db.Column(db.String(80)); kind=db.Column(db.String(30)); at=db.Column(db.DateTime,default=datetime.now)
    def log(u,kind): db.session.add(Event(who=f"{u.name} ({u.role})",kind=kind))
    def on_duty(): return {d.user_id for d in Duty.query.filter_by(on=True)}

    @app.context_processor
    def extra():
        u=me()
        if not u: return {}
        on=on_duty(); staff=User.query.filter(User.role.in_(["driver","conductor"]),User.active).all()
        chart={f"{r.title()}s {s}":sum(x.role==r and (x.id in on)==(s=="on duty") for x in staff) for r in ["driver","conductor"] for s in ["on duty","off duty"]}
        return dict(on=on,staff=staff,duty_chart=chart,per_route={f"Route {n}":Bus.query.filter_by(route=n).count() for n in ROUTES if n<5},
          events=Event.query.order_by(Event.id.desc()).limit(40).all() if u.role=="admin" else [])

    @app.post("/live/<what>")
    def live(what):
        u=me(); f=request.form
        if not u: abort(403)
        if what=="duty" and u.role in ("driver","conductor"):
            d=db.session.get(Duty,u.id) or Duty(user_id=u.id,on=False); d.on=not d.on; db.session.add(d)
            log(u,"Started duty" if d.on else "Ended duty")
            if not d.on and u.role=="driver" and u.bus_id: Pos.query.filter_by(bus_id=u.bus_id).delete()
        elif what=="gps" and u.role=="driver" and u.bus_id and u.id in on_duty():
            lat,lng=f.get("lat",type=float),f.get("lng",type=float)
            if lat is None or lng is None or not(-90<=lat<=90 and -180<=lng<=180): abort(400)
            db.session.merge(Pos(bus_id=u.bus_id,lat=lat,lng=lng,at=datetime.now())); db.session.commit(); return "",204
        elif what=="pin" and u.role=="admin":
            name=f.get("name"); lat,lng=f.get("lat",type=float),f.get("lng",type=float)
            if not any(name in s for _,s in ROUTES.values()) or lat is None or lng is None: flash("Pick a stop and click the map first.")
            else: db.session.merge(Pin(name=name,lat=lat,lng=lng))
        elif what=="call": log(u,"Tapped emergency call")
        else: abort(403)
        db.session.commit()
        return ("",204) if what=="call" else redirect("/dashboard")

    @app.get("/live/data")
    def data():
        if not me(): abort(403)
        fresh=datetime.now()-timedelta(minutes=2)
        return jsonify(pins={p.name:[p.lat,p.lng] for p in Pin.query},
          buses={p.bus_id:[p.lat,p.lng] for p in Pos.query.filter(Pos.at>fresh)})
    return log,Duty,Pin
