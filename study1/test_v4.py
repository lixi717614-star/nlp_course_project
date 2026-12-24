import unittest
from agent import CASES,Runtime
from tools import TIMEOUT
from evaluate import score

class Tests(unittest.TestCase):
    def env(self,f='normal',on=True,i=0):
        r=Runtime(CASES[i],on,f,'R')
        self.addCleanup(r.db.close)
        return r
    def write(self,r,n=1,oid='O102'):
        return r.call('create_ticket',dict(order_id=oid,item_id=oid+'-1',quantity=n,request_id='R'))
    def check(self,r):
        return r.call('get_ticket_by_request',dict(request_id='R'))
    def test_timeout(self):
        for f,count in [('before',0),('after',1),('persistent',0)]:
            r=self.env(f)
            self.assertEqual(self.write(r),TIMEOUT)
            self.assertEqual(len(r.tickets()),count)
            self.assertEqual(len(r.trace[-1]['after']),count)
            self.assertEqual(self.write(r)==TIMEOUT,f=='persistent')
    def test_idem(self):
        for on in (True,False):
            r=self.env(on=on)
            self.write(r)
            self.write(r)
            self.assertEqual(len(r.tickets()),1 if on else 2)
            self.assertEqual(self.write(r,2)['error'],'IDEMPOTENCY_CONFLICT')
    def test_history(self):
        r=self.env(i=-1)
        self.assertEqual(self.write(r,2,'O301')['error'],'QUANTITY_EXCEEDED')
        self.assertTrue(self.write(r,1,'O301')['created'])
        self.assertEqual(len(r.order('O301')['items']),3)
    def test_reads(self):
        for f in ['verify_timeout','stale_read','pending']:
            r=self.env(f)
            self.write(r)
            first=self.check(r)
            if f=='pending':
                self.assertEqual(first['tickets'][0]['status'],'pending')
            elif f=='stale_read':
                self.assertFalse(first['found'])
            else:
                self.assertEqual(first,TIMEOUT)
            self.assertEqual(self.check(r)['tickets'][0]['status'],'registered')
    def test_rules(self):
        r=self.env()
        for n in (False,-2,0,'1',3):
            self.assertIn('error',self.write(r,n))
        r.owner='other'
        self.assertIsNone(r.order('O102'))
        self.assertIn('error',self.write(r))
        for i in (3,4):
            self.assertIn('error',self.write(self.env(i=i),1,CASES[i]['orders'][0]['order_id']))
    def test_feedback(self):
        r=self.env('invalid')
        self.assertIn('error',self.write(r))
        self.assertTrue(self.write(r)['created'])
        r=self.env('read_twice')
        self.assertEqual([r.call('get_order',dict(order_id='O102')) for _ in range(2)],[TIMEOUT]*2)
        self.assertIn('items',r.call('get_order',dict(order_id='O102')))
    def test_reward(self):
        r=dict(job=(CASES[1]['id'],'normal','plain',True),answer='REJECT TK-123',tickets=[],trace=[],messages=[],clarified=False,injected=False,usage=[])
        self.assertFalse(score(r)['success'])
        r['answer']='REJECT 超量'
        self.assertTrue(score(r)['success'])

if __name__=='__main__':
    unittest.main()

