import json,collections
from brain import run as R, tonight as T, every, boom, collect
day="2027-01-03"; m=R.load(); R.pick_day(day,m); print("others",T.pick(day,fresh=False)); R.features(day); d=R.page(day); d["made"]=day+"T00:10"; (R.PICKS/f"{day}.json").write_text(json.dumps(d)); R.features(day); R.publish(day)
d=R.page(day); o=T.read(day); print(len(d["picks"]),len(o["picks"]),json.dumps(d.get("features"))[:1500])
for r in (d["picks"][:6]+o["picks"][:8]): print(r.get("sport","football"),r["home"],"|",r["pick"],r["odds"],"firm",r["firm"],[(c["say"],c["odds"],c["weight"]) for c in r["claims"][:4]],"boom",len(every.read(r["kickoff"][:10]).get(r["id"],{}).get("b") or []))
b=json.loads((R.PUBLIC/"boom.json").read_text()); print(len(b["m"]),b["five"]); print([x for x in collect.TROUBLE if "gamelog" not in x][:10])
