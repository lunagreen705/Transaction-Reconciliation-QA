-- Independent SQLite reconciliation, one row per order/flag. All values integer cents.
WITH keys AS (
 SELECT order_id FROM orders UNION SELECT order_id FROM ledger
), sums AS (
 SELECT order_id,
 SUM(CASE WHEN kind='payment' THEN amount_cents ELSE 0 END) AS paid,
 SUM(CASE WHEN kind='refund' THEN amount_cents ELSE 0 END) AS refunded,
 SUM(kind='payment') AS n_pay, SUM(kind='refund') AS n_ref
 FROM ledger GROUP BY order_id
), base AS (
 SELECT k.order_id, o.status, o.amount_cents AS expected,
 COALESCE(s.paid,0) AS paid, COALESCE(s.refunded,0) AS refunded,
 COALESCE(s.n_pay,0) AS n_pay, COALESCE(s.n_ref,0) AS n_ref
 FROM keys k LEFT JOIN orders o ON k.order_id=o.order_id LEFT JOIN sums s ON k.order_id=s.order_id
), flags AS (
 SELECT order_id,'ORPHAN_LEDGER' AS flag FROM base WHERE status IS NULL
 UNION ALL SELECT order_id,'MISSING_PAYMENT' FROM base WHERE status IS NOT NULL AND n_pay=0
 UNION ALL SELECT order_id,'DUPLICATE_PAYMENT' FROM base WHERE status IS NOT NULL AND n_pay>1
 UNION ALL SELECT order_id,'PAYMENT_AMOUNT_MISMATCH' FROM base WHERE status IS NOT NULL AND n_pay>0 AND paid<>expected
 UNION ALL SELECT order_id,'MISSING_REFUND' FROM base WHERE status='refunded' AND n_ref=0
 UNION ALL SELECT order_id,'UNEXPECTED_REFUND' FROM base WHERE status='paid' AND n_ref>0
 UNION ALL SELECT order_id,'DUPLICATE_REFUND' FROM base WHERE status IS NOT NULL AND n_ref>1
 UNION ALL SELECT order_id,'REFUND_AMOUNT_MISMATCH' FROM base WHERE status='refunded' AND n_ref>0 AND refunded<>expected
 UNION ALL SELECT order_id,'OVER_REFUND' FROM base WHERE refunded>paid
)
SELECT order_id,flag FROM flags
UNION ALL SELECT order_id,'MATCH' FROM base b WHERE NOT EXISTS(SELECT 1 FROM flags f WHERE f.order_id=b.order_id)
ORDER BY order_id,flag;
