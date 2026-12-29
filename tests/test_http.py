import json,tempfile,threading,unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from app import make_handler
from reconciliation import ROOT
class TestHTTP(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(Path(self.tmp.name)/'sample.sqlite3'))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base='http://127.0.0.1:'+str(self.server.server_port)
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()
    def get_json(self,path):
        with urlopen(self.base+path) as res:return json.load(res)
    def post(self,data):
        req=Request(self.base+'/api/import',data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
        with urlopen(req) as res:return json.load(res)
    def test_user_entrypoint(self):
        with urlopen(self.base+'/') as res:
            html=res.read().decode();self.assertIn('交易對帳工作台',html);self.assertIn('self',res.headers['Content-Security-Policy'])
        with urlopen(self.base+'/app.js') as res:self.assertIn(b'/api/import',res.read())
        payload={k:(ROOT/'data'/f'{k}.csv').read_text() for k in ('orders','ledger')}
        self.assertEqual(self.post(payload)['imported']['ledger']['inserted'],13)
        data=self.get_json('/api/report?flag=DUPLICATE_PAYMENT')
        self.assertEqual((data['total'],data['matched'],len(data['rows']),data['sql_agrees']),(9,2,1,True))
        with urlopen(self.base+'/api/export?q=O-004') as res:
            csv=res.read().decode('utf-8-sig');self.assertIn('attachment',res.headers['Content-Disposition']);self.assertIn('O-004',csv);self.assertNotIn('O-003',csv)
        self.assertEqual(self.post(payload)['imported']['ledger']['replayed'],13)
        with self.assertRaises(HTTPError) as err:self.post({'orders':'broken','ledger':payload['ledger']})
        self.assertEqual(err.exception.code,400)
        self.assertEqual(self.get_json('/api/report')['total'],9)
