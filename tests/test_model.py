import unittest
from pipeline import connect, ROOT


def setUpModule():
    if not (ROOT / '.env').exists():
        raise unittest.SkipTest('needs the local database: see README setup')


class ModelTest(unittest.TestCase):
    def setUp(self):
        db = connect()
        self.addCleanup(db.close)
        self.addCleanup(db.rollback)
        self.db = db
        sql = (ROOT / 'sql/model.sql').read_text()
        db.execute(sql.replace('SCHEMA IF NOT EXISTS cg', 'SCHEMA cg_test')
                   .replace('search_path TO cg', 'search_path TO cg_test'))
        db.execute("""INSERT INTO orders SELECT id,'delivered',now(),now(),now(),'buyer'
                    FROM unnest(ARRAY['a','b','c','d','e']) AS id;
                    INSERT INTO items VALUES ('a',1,'s',10,1),('a',2,'s',20,2),
                    ('b',1,'s',1,0),('c',1,'s',1,0),('d',1,'s',1,0);
                    INSERT INTO payments VALUES ('a',1,20),('a',2,13),('c',1,1.01),
                    ('d',1,0.98),('e',1,9)""")

    def test_split(self):
        row = self.db.execute("SELECT expected_brl,paid_brl FROM reconciliation WHERE order_id='a'").fetchone()
        self.assertEqual(row, (33,33))

    def test_exceptions(self):
        results = self.db.execute('SELECT result FROM reconciliation ORDER BY order_id').fetchall()
        self.assertEqual([r[0] for r in results], ['Exact','Missing payment','Within cent',
                                                   'Below expected','Missing items'])

    def test_cancellations(self):
        self.db.execute("""INSERT INTO retail VALUES ('C1','a',-2,now(),4,'UK'),
                        ('C1','b',-1,now(),2,'UK'),('2','c',-1,now(),9,'UK')""")
        self.assertEqual(self.db.execute('SELECT cancellation_invoices,cancelled_gbp FROM cancellations').fetchone(), (1,10))

    def investigate(self):
        self.db.execute((ROOT / 'sql/investigate.sql').read_text())

    def test_review(self):
        self.db.execute("""INSERT INTO payment_detail VALUES
            ('a',1,'voucher',1,20),('a',2,'voucher',1,13),
            ('c',1,'card',1,1.01),('d',1,'card',1,0.98),('e',1,'voucher',1,9)""")
        self.investigate()
        self.assertEqual(self.db.execute('SELECT order_id,priority FROM review_queue ORDER BY position').fetchall(),
                         [('b',60),('e',60),('d',35)])

    def test_repeated_amount_is_signal(self):
        self.db.execute("""INSERT INTO payment_detail VALUES
            ('a',1,'voucher',1,16.5),('a',2,'voucher',1,16.5)""")
        self.investigate()
        self.assertEqual(self.db.execute("SELECT priority FROM review_queue WHERE order_id='a'").fetchone(),(15,))

    def test_simulations(self):
        self.investigate()
        self.assertEqual(self.db.execute("SELECT outcome,balance FROM simulated_refunds ORDER BY case_id").fetchall(),
                         [('Balanced',0),('Partial',30),('Excess',-40),('Missing',30),('Unapproved',-25)])

    def test_period(self):
        self.db.execute("UPDATE orders SET purchased='2018-01-31',delivered='2018-02-12',estimated='2018-02-01' WHERE order_id='a'")
        self.investigate()
        self.assertEqual(self.db.execute("SELECT different_month,over_week FROM delivery WHERE month_start='2018-01-01'").fetchone(), (1,1))

    def test_duplicate_and_join_control(self):
        from psycopg.errors import UniqueViolation
        joined=self.db.execute("SELECT sum(amount) FROM items JOIN payments USING(order_id) WHERE order_id='a'").fetchone()[0]
        self.assertEqual(joined,66)
        with self.assertRaises(UniqueViolation):
            self.db.execute("INSERT INTO payments VALUES ('a',1,20)")
