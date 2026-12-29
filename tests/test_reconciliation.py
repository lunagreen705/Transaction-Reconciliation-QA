import unittest,tempfile
from pathlib import Path
from reconciliation import connect,parse,cents,import_pair,report,independent_sql,export_csv,ROOT

O='order_id,amount,status\n'
L='transaction_id,order_id,kind,amount\n'
class TestQA(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.db=connect(Path(self.tmp.name)/'test.sqlite3');self.addCleanup(self.db.close)
    def demo(self):
        return import_pair(self.db,(ROOT/'data/orders.csv').read_text(),(ROOT/'data/ledger.csv').read_text())
    def test_money(self):
        self.assertEqual(cents('0.01'),1);self.assertEqual(cents('88.87'),8887)
        for value in ('0.00','1','1.1','1.001','-1.00','1e2',' 1.00','01.00','1,000.00','NaN','1000000000.00'):
            with self.subTest(value=value),self.assertRaises(ValueError):cents(value)
    def test_demo_and_independent_sql(self):
        self.assertEqual(self.demo()['orders']['inserted'],8)
        rows={r['order_id']:r for r in report(self.db)}
        expected={'O-001':['MATCH'],'O-002':['DUPLICATE_PAYMENT','PAYMENT_AMOUNT_MISMATCH'],'O-003':['MISSING_PAYMENT'],'O-004':['PAYMENT_AMOUNT_MISMATCH'],'O-005':['MATCH'],'O-006':['MISSING_REFUND'],'O-007':['UNEXPECTED_REFUND','OVER_REFUND'],'O-008':['DUPLICATE_REFUND','REFUND_AMOUNT_MISMATCH'],'O-999':['ORPHAN_LEDGER']}
        self.assertEqual({k:v['flags'] for k,v in rows.items()},expected)
        self.assertEqual(rows['O-004']['net_difference_cents'],-1)
        self.assertEqual(sorted(independent_sql(self.db)),sorted((k,f) for k,fs in expected.items() for f in fs))
        self.assertIn('O-004,paid,8888,0,8887',export_csv(report(self.db)))
    def test_idempotency(self):
        self.demo();before=report(self.db)
        self.assertEqual(self.demo(),{'orders':{'inserted':0,'replayed':8},'ledger':{'inserted':0,'replayed':13}})
        self.assertEqual(report(self.db),before)
    def test_conflict_atomic(self):
        self.demo();before=report(self.db)
        with self.assertRaises(ValueError):import_pair(self.db,O+'new,1.00,paid\n',L+'T-new,new,payment,1.00\nT-001,O-001,payment,99.00\n')
        self.assertEqual(report(self.db),before)
    def test_invalid_and_exact_duplicate_within_batch(self):
        for source in (O+'x,2.00,bad\n',O+'=cmd,1.00,paid\n',O+'x,2.000,paid\n','wrong\n',O+'x,"1.00,paid\n'):
            with self.assertRaises(ValueError):import_pair(self.db,source,L)
        self.assertEqual(report(self.db),[])
        self.assertEqual(import_pair(self.db,O+'x,1.00,paid\nx,1.00,paid\n',L+'txn,x,payment,1.00\ntxn,x,payment,1.00\n')['ledger'],{'inserted':1,'replayed':1})
        self.assertEqual(report(self.db)[0]['flags'],['MATCH'])
    def test_zero_net_difference_is_not_match(self):
        import_pair(self.db,O+'x,10.00,paid\n',L+'one,x,payment,5.00\ntwo,x,payment,5.00\n')
        row=report(self.db)[0];self.assertEqual(row['net_difference_cents'],0);self.assertEqual(row['flags'],['DUPLICATE_PAYMENT'])
if __name__=='__main__':unittest.main()
