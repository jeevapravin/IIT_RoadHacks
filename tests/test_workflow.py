import os,tempfile,unittest,time
from pathlib import Path
from backend import service as s,store
from backend.routing import route,straight
class Workflow(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();os.environ['TRAUMALINK_DB']=str(Path(self.tmp.name)/'test.sqlite3');store.init()
    def tearDown(self):self.tmp.cleanup()
    def call(self,f,*a):
        with store.tx(True) as c:return f(c,*a)
    def new(self,scene='S1'):
        i=self.call(s.create)
        self.call(s.locate,i,1,scene,'CT');return i
    def get(self,i):
        with store.tx() as c:return s.snapshot(c,i)
    def assign(self,i):
        st=self.get(i);p=st['recommended'];self.call(s.plan,i,st['incident']['version'],p['unit'],p['receiver']);return p
    def test_real_routes_reverse_nearest(self):
        self.assertLess(straight('A1','S1'),straight('A2','S1'))
        self.assertGreater(route('A1','S1')['duration_s'],route('A2','S1')['duration_s'])
        self.assertLess(route('A1','S2')['duration_s'],route('A2','S2')['duration_s'])
    def test_reset_starts_clean(self):
        i=self.new();self.assign(i);self.call(s.readiness,'H1',False);self.new()
        before=self.get(None)["events"][0]["seq"]
        j=self.call(s.reset);st=self.get(j)
        self.assertEqual([v["id"] for v in st["incidents"]],[1])
        self.assertEqual(st["incident"]["status"],"REPORTED")
        self.assertFalse(any(u["busy"] for u in st["units"]))
        self.assertTrue(all(h["ready"] and h["fresh"] and not h["occupied"] for h in st["receivers"]))
        self.assertEqual(len(st["events"]),1);self.assertGreater(st["events"][0]["seq"],before)
    def test_unconfirmed_location(self):
        i=self.call(s.create);self.assertIsNone(self.get(i)['recommended'])
    def test_pair_eligibility_and_baseline(self):
        i=self.new();st=self.get(i)
        self.assertEqual((st['recommended']['unit'],st['recommended']['receiver']),('A2','H1'))
        self.assertEqual(st['baseline']['unit'],'A1');self.assertFalse(st['baseline']['eligible'])
    def test_decline_retain_unit(self):
        i=self.new();p=self.assign(i);st=self.get(i)
        self.call(s.respond,i,st['incident']['version'],p['receiver'],False)
        st=self.get(i);self.assertEqual(st['recommended']['unit'],p['unit']);self.assertEqual(st['recommended']['receiver'],'H2')
    def test_ack_expiry_and_reconfirm(self):
        i=self.new();p=self.assign(i);st=self.get(i);self.call(s.respond,i,st['incident']['version'],p['receiver'],True)
        self.assertEqual(self.get(i)['incident']['commitment_state'],'CONFIRMED')
        with store.tx(True) as c:c.execute("UPDATE incidents SET lease_until=? WHERE id=?",(time.time()-1,i))
        self.assertEqual(self.get(i)['incident']['commitment_state'],'REVIEW REQUIRED')
        st=self.get(i);self.call(s.renew,i,st['incident']['version'],p['receiver']);self.assertEqual(self.get(i)['incident']['commitment_state'],'CONFIRMED')
    def test_two_incidents_receiving_conflict(self):
        i=self.new();p=self.assign(i)
        j=self.new();q=self.assign(j)
        self.assertNotEqual(p['unit'],q['unit']);self.assertEqual(p['receiver'],q['receiver'])
        self.call(s.respond,i,self.get(i)['incident']['version'],p['receiver'],True)
        with self.assertRaises(s.Conflict):self.call(s.respond,j,self.get(j)['incident']['version'],q['receiver'],True)
    def test_stale_version(self):
        i=self.new();p=self.assign(i)
        with self.assertRaises(s.Conflict):self.call(s.respond,i,1,p['receiver'],True)
    def test_expired_offer(self):
        i=self.new();p=self.assign(i)
        with store.tx(True) as c:c.execute("UPDATE incidents SET offer_until=? WHERE id=?",(time.time()-1,i))
        with self.assertRaises(s.Conflict):self.call(s.respond,i,self.get(i)['incident']['version'],p['receiver'],True)
    def test_stale_readiness_excluded(self):
        i=self.new()
        with store.tx(True) as c:c.execute("UPDATE receivers SET updated=? WHERE id='H1'",(time.time()-s.READINESS_SECONDS-1,))
        self.assertEqual(self.get(i)['recommended']['receiver'],'H2')
    def test_readiness_withdrawal_before_transport(self):
        i=self.new();p=self.assign(i);self.call(s.respond,i,self.get(i)['incident']['version'],p['receiver'],True)
        self.call(s.readiness,p['receiver'],False);st=self.get(i);self.assertEqual(st['incident']['commitment_state'],'REVIEW REQUIRED')
        q=st['recommended'];self.call(s.plan,i,st['incident']['version'],q['unit'],q['receiver']);self.assertEqual(self.get(i)['incident']['offer'],'H2')
    def test_handover_releases_resources(self):
        i=self.new();p=self.assign(i);self.call(s.respond,i,self.get(i)['incident']['version'],p['receiver'],True)
        for _ in range(4):self.call(s.advance,i,self.get(i)['incident']['version'],p['unit'])
        self.call(s.handover,i,self.get(i)['incident']['version'],p['receiver'])
        st=self.get(i);self.assertEqual(st['incident']['status'],'HANDED_OVER');self.assertFalse(any(u['busy'] for u in st['units']))
    def test_no_ack_does_not_block_crew(self):
        i=self.new();p=self.assign(i)
        for _ in range(3):self.call(s.advance,i,self.get(i)['incident']['version'],p['unit'])
        self.assertEqual(self.get(i)['incident']['status'],'TRANSPORTING')
    def test_missing_route_is_excluded(self):
        from backend.routing import FIXTURE
        from unittest.mock import patch
        i=self.new()
        with patch.dict(FIXTURE["routes"]):
            del FIXTURE["routes"]["A2-S1"]
            st=self.get(i)
            self.assertEqual(st["recommended"]["unit"],"A1")
            for pair in st["pairs"]:
                if pair["unit"]=="A2":
                    self.assertIsNone(pair["drive_s"])
                    self.assertIn("Road route unavailable",pair["reasons"])

    def test_simultaneous_acknowledgements(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        ids=[self.new(),self.new()]
        for i in ids:self.assign(i)
        barrier=Barrier(2)
        def confirm(i):
            version=self.get(i)["incident"]["version"]
            barrier.wait(timeout=3)
            try:
                self.call(s.respond,i,version,"H1",True)
                return True
            except s.Conflict as e:
                self.assertIn("already committed",str(e))
                return False
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(confirm,ids))
        self.assertEqual(sum(results),1)
        loser=self.get(ids[results.index(False)])
        self.assertEqual(loser["recommended"]["receiver"],"H2")
        self.assertEqual(loser["incident"]["commitment_state"],"REVIEW REQUIRED")

    def test_transport_withdrawal_keeps_slot(self):
        i=self.new();self.assign(i)
        self.call(s.respond,i,3,"H1",True)
        for v in range(4,7):self.call(s.advance,i,v,"A2")
        self.call(s.readiness,"H1",False)
        with store.tx(True) as c:c.execute("UPDATE incidents SET lease_until=0 WHERE id=?",(i,))
        st=self.get(i)
        self.assertEqual(st["incident"]["commitment_state"],"REVIEW REQUIRED")
        self.assertIsNone(st["recommended"])
        self.assertTrue(st["receivers"][1]["occupied"])
        with self.assertRaises(s.Conflict):self.call(s.plan,i,7,"A2","H2")
        self.call(s.readiness,"H1",True)
        self.assertEqual(self.get(self.new())["recommended"]["receiver"],"H2")

    def test_transport_does_not_reclaim_an_expired_slot(self):
        i=self.new();self.assign(i);self.call(s.respond,i,3,"H1",True)
        for v in (4,5):self.call(s.advance,i,v,"A2")
        with store.tx(True) as c:c.execute("UPDATE incidents SET lease_until=0 WHERE id=?",(i,))
        j=self.new();self.assign(j);self.call(s.respond,j,3,"H1",True)
        self.call(s.advance,i,6,"A2")
        st=self.get(i)
        self.assertEqual(st["incident"]["status"],"TRANSPORTING")
        self.assertIsNone(st["incident"]["receiver"])
        self.assertEqual(st["incident"]["commitment_state"],"REVIEW REQUIRED")
        self.call(s.renew,j,4,"H1")

    def test_pending_offer_cannot_be_replaced_until_invalid(self):
        i=self.new();self.assign(i)
        self.assertIsNone(self.get(i)["recommended"])
        with self.assertRaises(s.Conflict):self.call(s.plan,i,3,"A2","H2")
        self.call(s.readiness,"H1",False)
        self.assertEqual(self.get(i)["recommended"]["receiver"],"H2")
        self.call(s.plan,i,3,"A2","H2")
        self.assertEqual(self.get(i)["incident"]["offer"],"H2")

if __name__=='__main__':unittest.main()
