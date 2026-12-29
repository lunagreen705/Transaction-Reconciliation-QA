"""Run: python app.py --db reconciliation.sqlite3 --port 8765"""
import argparse, json, sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from reconciliation import ROOT, connect, import_pair, report, independent_sql, export_csv

def make_handler(db_path):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, payload, mime='application/json; charset=utf-8', filename=None):
            body=payload if isinstance(payload,bytes) else json.dumps(payload,ensure_ascii=False).encode()
            self.send_response(status);self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            if filename:self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
            self.end_headers();self.wfile.write(body)
        def do_GET(self):
            url=urlsplit(self.path)
            resources={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css')}
            if url.path in resources:
                name,mime=resources[url.path];return self.reply(200,(ROOT/'static'/name).read_bytes(),mime+'; charset=utf-8')
            if url.path not in ('/api/report','/api/export'):return self.reply(404,{'error':'找不到頁面'})
            db=connect(db_path)
            try:
                with db:
                    db.execute('BEGIN')
                    rows=report(db);sql=independent_sql(db)
                    agrees=sorted((r['order_id'],f) for r in rows for f in r['flags'])==sorted(sql)
                q=parse_qs(url.query);flag=q.get('flag',['all'])[0];query=q.get('q',[''])[0].lower()
                filtered=[r for r in rows if (flag=='all' or flag in r['flags']) and query in r['order_id'].lower()]
                if url.path=='/api/export':
                    return self.reply(200,('\ufeff'+export_csv(filtered)).encode(),'text/csv; charset=utf-8','reconciliation.csv')
                counts={}
                for row in rows:
                    for f in row['flags']:counts[f]=counts.get(f,0)+1
                return self.reply(200,{'total':len(rows),'matched':counts.get('MATCH',0),'counts':counts,'sql_agrees':agrees,'rows':filtered})
            finally:db.close()
        def do_POST(self):
            if self.path!='/api/import':return self.reply(404,{'error':'找不到頁面'})
            host=self.headers.get('Host','')
            if not (host.startswith('127.0.0.1:') or host.startswith('localhost:')) or (self.headers.get('Origin') and self.headers.get('Origin')!='http://'+host):
                return self.reply(403,{'error':'只接受同源本機請求'})
            if self.headers.get_content_type()!='application/json':return self.reply(415,{'error':'需要 JSON'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=8_000_000:raise ValueError('請求太大或空白')
                obj=json.loads(self.rfile.read(n))
                if not isinstance(obj,dict) or set(obj)!={'orders','ledger'}:raise ValueError('請提供 orders 與 ledger CSV')
                db=connect(db_path)
                try:result=import_pair(db,obj['orders'],obj['ledger'])
                finally:db.close()
                return self.reply(200,{'imported':result})
            except (ValueError,UnicodeError) as e:return self.reply(400,{'error':str(e)})
            except sqlite3.Error:return self.reply(503,{'error':'資料庫暫時無法寫入；請稍後重試'})
    return Handler

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',default='reconciliation.sqlite3');parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args();db=connect(args.db);db.close()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),make_handler(args.db))
    print(f'http://127.0.0.1:{server.server_port}',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()
