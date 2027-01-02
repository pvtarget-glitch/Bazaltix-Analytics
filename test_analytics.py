import json
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import main


class Analytics(unittest.TestCase):
    def test_daily_inbox(self):
        self.assertEqual(main.inbox_events("admin"),[])
        with main.database() as db:
            db.executemany("INSERT INTO visits(site,day,sid) VALUES(?,?,?)",
                [(self.site,main.day(d),str(i)) for d in range(2,9) for i in range(10)])
            db.execute("INSERT INTO visits(site,day,sid) VALUES(?,?,?)",(self.site,main.day(1),"first"))
            db.execute("INSERT INTO hits(visit,path,event) VALUES(last_insert_rowid(),'/','form_sent')")
        self.assertEqual([r['kind'] for r in main.inbox_events('admin')],['drop','goal'])
        with main.database() as db:
            db.executemany("INSERT INTO visits(site,day,sid) VALUES(?,?,?)",
                [(self.site,main.day(1),str(i)) for i in range(19)])
        self.assertEqual([r['kind'] for r in main.inbox_events('admin')],['surge','goal'])

    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        password=secrets.token_hex(18)
        self.enterContext(patch.multiple(main,DB=Path(tmp)/"test.db",PASSWORD=password))
        self.client=self.enterContext(TestClient(main.app))
        token=self.client.post("/api/login",json=dict(password=password)).json()["token"]
        self.auth={"Authorization":"Bearer "+token}
        self.origin="https://example.org"
        self.site=self.client.post("/api/sites",headers=self.auth,json=dict(origin=self.origin)).json()["id"]
        self.url="/api/sites/"+self.site

    def send(self,sid="a",event="view",**data):
        return self.client.post("/api/collect/"+self.site,
            headers={"Origin":self.origin,"Content-Type":"text/plain;charset=UTF-8"},
            content=json.dumps(dict({"sid":sid*32,"event":event,"path":"/"},**data)))

    def report(self):
        return self.client.get(self.url+"/report?days=7",headers=self.auth).raise_for_status().json()

    def test_campaigns(self):
        self.client.put(self.url,headers=self.auth,json=dict(steps=["start","form_sent"],keep=30)).raise_for_status()
        for sid in "abc":
            self.send(sid,campaign="winter" if sid!="c" else "summer").raise_for_status()
        for event in ("start","form_sent","form_sent"):
            self.send("a",event,campaign="summer").raise_for_status()
        self.send("c","form_sent")
        self.send("c","start")
        data=self.report()
        self.assertEqual(len(data["daily"]),7)
        self.assertEqual(data["daily"][-1]["goals"],2)
        self.assertEqual(data["funnel"],[["start",2],["form_sent",1]])
        self.assertEqual(data["events"][0],["form_sent",3])
        self.assertEqual([(c["campaign"],c["goals"],c["visits"]) for c in data["campaigns"]],
                         [("winter",1,2),("summer",1,1)])

    def test_origin_and_schema(self):
        self.assertEqual(self.send().headers["access-control-allow-origin"],self.origin)
        for kwargs in [dict(email="test"),dict(path="/?token=test"),dict(ref="site.org/a"),dict(source="x@y"),
                       dict(event="invalid event"),dict(campaign="x"*65)]:
            self.assertEqual(self.send(**kwargs).status_code,400)
        self.assertEqual(self.send(body="x"*2100).status_code,413)
        self.origin="https://other.example"
        self.assertEqual(self.send().status_code,403)
        self.assertEqual(self.report()["pages"],[["/",1]])

    def test_retention_and_delete(self):
        with patch.object(main,"day",return_value=main.day(2)):
            self.send()
        self.send()
        self.assertEqual(self.report()["pages"],[["/",2]])
        self.client.put(self.url,headers=self.auth,json=dict(steps=["lead"],keep=1)).raise_for_status()
        with main.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM hits").fetchone()[0],1)
        self.client.delete(self.url,headers=self.auth).raise_for_status()
        self.assertEqual(self.send().status_code,404)
        with main.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM hits").fetchone()[0],0)

    def test_sites_and_auth(self):
        self.assertEqual(self.client.get(self.url+"/report").status_code,401)
        self.assertEqual(self.client.delete(self.url).status_code,401)
        self.assertEqual(self.client.post("/api/sites",headers=self.auth,json=dict(origin=self.origin+"/")).status_code,409)
        self.send()
        second=self.client.post("/api/sites",headers=self.auth,json=dict(origin="https://other.org")).json()["id"]
        self.url="/api/sites/"+second
        self.assertFalse(self.report()["pages"])
        self.client.post("/api/logout",headers=self.auth)
        self.assertEqual(self.client.get("/api/sites",headers=self.auth).status_code,401)

    def test_admin_settings(self):
        for steps in [[],["view"],["x","!"]]:
            self.assertGreaterEqual(self.client.put(self.url,headers=self.auth,json=dict(steps=steps,keep=10)).status_code,400)
        self.assertEqual(self.client.get(self.url+"/report?days=-1",headers=self.auth).status_code,400)
        self.assertEqual(self.client.get("/api/health").json()["version"],main.VERSION)

    def test_diagnostic_receipt(self):
        route="/api/v1/outcomes"
        secret=self.client.post(self.url+"/partner",headers=self.auth).json()["secret"]
        headers={"Authorization":"Bearer "+secret}
        data=dict(ticket="0"*48,ref="1"*32,step=1)
        self.assertEqual(self.client.get(route+"/check").status_code,401)
        self.assertEqual(self.client.get(route+"/check",headers=headers).json(),dict(service="analytics"))
        r=self.client.post(route+"/test",headers=headers,json=data)
        self.assertEqual(r.json(),dict(service="analytics",stored=False,receipt=data["ref"]))
        self.assertEqual(self.client.post(route+"/test",headers=headers,json={}).status_code,422)
        self.client.delete(self.url+"/partner",headers=self.auth).raise_for_status()
        self.assertEqual(self.client.post(route+"/test",headers=headers,json=data).status_code,401)
        with main.database() as db:
            for table in ("hits","outcomes","visits"):
                self.assertEqual(db.execute("SELECT COUNT(*) FROM "+table).fetchone()[0],0)

    def test_outcome_chain(self):
        self.assertNotIn("x-visit",self.send().headers)
        secret=self.client.post(self.url+"/partner",headers=self.auth).json()["secret"]
        headers={"Authorization":"Bearer "+secret}
        ticket=self.send().headers["x-visit"]
        def post(step,ref="1"*32):
            return self.client.post("/api/v1/outcomes",headers=headers,
                                    json=dict(step=step,ticket=ticket,ref=ref))
        self.assertEqual(self.send(event="order_done").status_code,400)
        for step in (1,1,2,2,1,3,3):
            post(step).raise_for_status()
        post(1,"2"*32).raise_for_status()
        data=self.report()
        self.assertEqual(dict(data["events"]),dict(form_sent=2,order_created=1,order_done=1))
        self.assertEqual(data["daily"][-1]["goals"],1)
        self.assertEqual(data["campaigns"][0]["done"],1)
        self.assertNotIn(secret,str(data))
        self.client.delete(self.url+"/partner",headers=self.auth).raise_for_status()
        self.assertEqual(post(3).status_code,401)
        self.assertNotIn("x-visit",self.send().headers)

    def test_partner_isolation_expiry_and_rotation(self):
        def issue(url):
            return self.client.post(url+"/partner",headers=self.auth).json()["secret"]
        original=issue(self.url)
        ticket=self.send().headers["x-visit"]
        other=self.client.post("/api/sites",headers=self.auth,json=dict(origin="https://other.org")).json()["id"]
        def post(secret,ref="1"*32):
            return self.client.post("/api/v1/outcomes",headers={"Authorization":"Bearer "+secret},
                                    json=dict(step=1,ticket=ticket,ref=ref)).status_code
        self.assertEqual(post(issue("/api/sites/"+other)),410)
        new=issue(self.url)
        self.assertEqual(post(original),401)
        self.assertEqual(post(new),410)
        ticket=self.send().headers["x-visit"]
        with main.database() as db:
            db.execute("UPDATE tickets SET expires=0")
        self.assertEqual(post(new),410)
