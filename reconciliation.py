"""Local synthetic reconciliation; monetary values are integer cents."""
import csv
import io
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_ROWS = 20_000
MAX_TEXT = 2_000_000
ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')
AMOUNT = re.compile(r'(0|[1-9][0-9]{0,8})\.[0-9]{2}\Z')
HEADERS = {'orders': ['order_id','amount','status'], 'ledger': ['transaction_id','order_id','kind','amount']}

def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS orders(
      order_id TEXT PRIMARY KEY, amount_cents INTEGER NOT NULL CHECK(amount_cents>0),
      status TEXT NOT NULL CHECK(status IN ('paid','refunded')));
    CREATE TABLE IF NOT EXISTS ledger(
      transaction_id TEXT PRIMARY KEY, order_id TEXT NOT NULL,
      kind TEXT NOT NULL CHECK(kind IN ('payment','refund')),
      amount_cents INTEGER NOT NULL CHECK(amount_cents>0));
    CREATE INDEX IF NOT EXISTS ledger_order_idx ON ledger(order_id);
    """)
    return db

def parse(text, table):
    if table not in HEADERS or not isinstance(text,str) or len(text)>MAX_TEXT:
        raise ValueError("CSV 類型或大小不合規")
    reader=csv.reader(io.StringIO(text.removeprefix('\ufeff'),newline=''),strict=True)
    try:
        if next(reader,None)!=HEADERS[table]:
            raise ValueError(f"{table}: CSV 欄位或順序錯誤")
        rows=[]
        for lineno, raw in enumerate(reader,2):
            if len(rows)>=MAX_ROWS or len(raw)!=len(HEADERS[table]):
                raise ValueError("欄位數錯誤或超過列數限制")
            if table=='orders':
                key,amount,status=raw
                if not ID.fullmatch(key) or status not in ('paid','refunded'):
                    raise ValueError("訂單 ID 或狀態無效")
                rows.append((key,cents(amount),status))
            else:
                key,order,kind,amount=raw
                if not ID.fullmatch(key) or not ID.fullmatch(order) or kind not in ('payment','refund'):
                    raise ValueError("交易 ID、訂單 ID 或類型無效")
                rows.append((key,order,kind,cents(amount)))
        return rows
    except (csv.Error,ValueError) as e:
        raise ValueError(f"{table} 第 {reader.line_num or 1} 列: {e}") from e

def cents(amount):
    if not AMOUNT.fullmatch(amount):
        raise ValueError("金額必須為正數並保留兩位小數；不得含逗號、負號或指數")
    whole,frac=amount.split('.')
    value=int(whole)*100+int(frac)
    if not value: raise ValueError("金額不得為零")
    return value

def import_pair(db,orders,ledger):
    sources={'orders':parse(orders,'orders'),'ledger':parse(ledger,'ledger')}
    summary={}
    with db:  # both files commit or rollback together
        db.execute("BEGIN IMMEDIATE")
        for table,rows in sources.items():
            key='order_id' if table=='orders' else 'transaction_id'
            inserted=replayed=0
            for row in rows:
                prev=db.execute(f'SELECT * FROM {table} WHERE {key}=?',(row[0],)).fetchone()
                if prev is None:
                    marks=','.join('?' for _ in row)
                    db.execute(f'INSERT INTO {table} VALUES ({marks})',row)
                    inserted+=1
                elif tuple(prev)==row:
                    replayed+=1
                else:
                    raise ValueError(f'{table} 同 ID 不同內容：{row[0]}；已取消整批匯入')
            if db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]>MAX_ROWS:
                raise ValueError(f'{table} 資料庫總筆數不得超過 {MAX_ROWS}')
            summary[table]={'inserted':inserted,'replayed':replayed}
    return summary

def report(db):
    orders={r['order_id']:r for r in db.execute('SELECT * FROM orders')}
    groups={}
    for row in db.execute('SELECT * FROM ledger ORDER BY transaction_id'):
        groups.setdefault(row['order_id'],[]).append(row)
    result=[]
    for oid in sorted(orders.keys() | groups.keys()):
        order=orders.get(oid)
        entries=groups.get(oid,[])
        pay=[r for r in entries if r['kind']=='payment']
        ref=[r for r in entries if r['kind']=='refund']
        paid=sum(r['amount_cents'] for r in pay); refunded=sum(r['amount_cents'] for r in ref)
        expected=order['amount_cents'] if order else 0
        expected_ref=expected if order and order['status']=='refunded' else 0
        flags=[]
        if not order: flags.append('ORPHAN_LEDGER')
        else:
            if not pay: flags.append('MISSING_PAYMENT')
            elif len(pay)>1: flags.append('DUPLICATE_PAYMENT')
            if pay and paid!=expected: flags.append('PAYMENT_AMOUNT_MISMATCH')
            if expected_ref and not ref: flags.append('MISSING_REFUND')
            if ref and not expected_ref: flags.append('UNEXPECTED_REFUND')
            if len(ref)>1: flags.append('DUPLICATE_REFUND')
            if ref and expected_ref and refunded!=expected_ref: flags.append('REFUND_AMOUNT_MISMATCH')
        if refunded>paid: flags.append('OVER_REFUND')
        result.append(dict(order_id=oid,status=order['status'] if order else 'unknown',
                           expected_cents=expected,expected_refund_cents=expected_ref,
                           payment_cents=paid,refund_cents=refunded,
                           net_difference_cents=paid-refunded-expected+expected_ref,
                           payment_count=len(pay),refund_count=len(ref),flags=flags or ['MATCH']))
    return result

def independent_sql(db):
    """Independent SQL aggregates and anomaly predicates; no call to report()."""
    return [(r['order_id'],r['flag']) for r in db.execute((ROOT/'checks.sql').read_text(encoding='utf-8'))]

def export_csv(rows):
    out=io.StringIO(newline='')
    fields=['order_id','status','expected_cents','expected_refund_cents','payment_cents','refund_cents',
            'net_difference_cents','payment_count','refund_count','flags']
    writer=csv.DictWriter(out,fieldnames=fields,lineterminator='\r\n')
    writer.writeheader()
    for row in rows: writer.writerow({**row,'flags':'|'.join(row['flags'])})
    return out.getvalue()
