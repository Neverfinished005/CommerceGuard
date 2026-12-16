from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from decimal import Decimal
import hashlib
from dashboard import build
from overview import add_overview
from tableau import package
from executive import executive
from presentation_tableau import compact
from context_data import context
import pandas as pd
import psycopg

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data/raw'
OUT = ROOT / 'reports'


def connect():
    password = (ROOT / '.env').read_text().strip().split('=', 1)[1]
    return psycopg.connect(host='127.0.0.1', port=55432, user='postgres',
                           dbname='commerceguard', password=password)


def sources():
    for line in (ROOT / 'checksums.txt').read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected source version: {name}')
    with ZipFile(RAW / 'olist.zip') as archive:
        def read(name, fields):
            cols = fields.split()
            with archive.open(f'olist_{name}_dataset.csv') as stream:
                return pd.read_csv(stream, dtype=str, usecols=cols)[cols]

        orders = read('orders', 'order_id order_status order_purchase_timestamp order_delivered_customer_date order_estimated_delivery_date customer_id')
        customers = read('customers', 'customer_id customer_unique_id')
        yield 'orders', orders.merge(customers, how='left', validate='1:1').drop(columns='customer_id')
        yield 'items', read('order_items', 'order_id order_item_id seller_id price freight_value')
        payments = read('order_payments', 'order_id payment_sequential payment_type payment_installments payment_value')
        yield 'payments', payments.iloc[:, [0,1,4]]
        yield 'payment_detail', payments
        yield 'order_context', context(orders, read, archive)
    with ZipFile(RAW / 'retail.zip') as archive:
        cols = 'InvoiceNo StockCode Quantity InvoiceDate UnitPrice Country'.split()
        retail = pd.read_excel(BytesIO(archive.read('Online Retail.xlsx')), usecols=cols)
        yield 'retail', retail[cols]


def load(db):
    db.execute((ROOT / 'sql/model.sql').read_text())
    counts = {}
    for table, frame in sources():
        digest = hashlib.sha256(pd.util.hash_pandas_object(frame,index=False).values.tobytes()).hexdigest()
        last = db.execute("SELECT digest FROM load_history WHERE source_name=%s ORDER BY run_id DESC LIMIT 1", (table,)).fetchone()
        changed = 0
        if table != 'retail' or last != (digest,):
            db.execute(f'CREATE TEMP TABLE incoming (LIKE {table} INCLUDING INDEXES) ON COMMIT DROP')
            with db.cursor().copy('COPY incoming FROM STDIN WITH (FORMAT CSV)') as copy:
                for i in range(0, len(frame), 25000):
                    copy.write(frame.iloc[i:i+25000].to_csv(header=False, index=False))
            if table == 'retail':
                db.execute('TRUNCATE retail')
                changed = db.execute('INSERT INTO retail SELECT * FROM incoming').rowcount
            else:
                keys = {'order_context':'order_id','orders':'order_id','items':'order_id,item_no',
                        'payments':'order_id,seq','payment_detail':'order_id,seq'}[table]
                columns = [c.name for c in db.execute('SELECT * FROM incoming LIMIT 0').description]
                updates = ','.join(f'{c}=excluded.{c}' for c in columns if c not in keys.split(','))
                changed = db.execute(f"""INSERT INTO {table} AS t SELECT * FROM incoming
                    ON CONFLICT ({keys}) DO UPDATE SET {updates}
                    WHERE t.* IS DISTINCT FROM excluded.*""").rowcount
            db.execute('DROP TABLE incoming')
        print(table,len(frame),changed,flush=True)
        db.execute("INSERT INTO load_history(source_name,digest,row_count,changed) VALUES (%s,%s,%s,%s)",
                   (table,digest,len(frame),changed))
        counts[table] = db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
        if not counts[table] or counts[table] != len(frame):
            raise ValueError(table)
    db.execute((ROOT / 'sql/investigate.sql').read_text())
    if not db.execute("""SELECT count(*)=count(DISTINCT order_id)
        AND count(*)=(SELECT count(*) FROM orders)
        AND sum(expected_brl)=(SELECT sum(price+freight) FROM items)
        AND sum(paid_brl)=(SELECT sum(amount) FROM payments)
        FROM reconciliation""").fetchone()[0]:
        raise ValueError('Order or amount conservation failed')


def report(db):
    OUT.mkdir(exist_ok=True)
    query = (ROOT / 'dashboards/Orders.pq').read_text()
    directory = str(OUT).replace('"', '""')
    (OUT / 'Orders-local.pq').write_text(
        query.replace('let\n', f'let\n    ReportsFolder = "{directory}",\n', 1))
    db.execute('SET LOCAL search_path TO cg')
    queries = {
        'Summary': """SELECT result, count(*) AS orders, count(*) FILTER
            (WHERE status='delivered') AS delivered, sum(abs(gap_brl)) AS absolute_gap_brl
            FROM reconciliation GROUP BY 1 ORDER BY 2 DESC""",
        'Queue': 'SELECT q.*, c.customer_state,c.categories,c.seller_states,c.review_score FROM review_queue q JOIN order_context c USING(order_id) ORDER BY position',
        'Service': 'SELECT * FROM service_quality ORDER BY customer_state,delivery_group',
        'RetailControl': 'SELECT * FROM cancellation_control ORDER BY classification',
        'Capacity': '''SELECT n AS review_limit, count(*) AS reviewed,
            count(*) FILTER(WHERE abs(gap_brl)>0.01) AS gaps,
            sum(abs(gap_brl)) FILTER(WHERE abs(gap_brl)>0.01) AS absolute_gap_brl
            FROM review_queue CROSS JOIN (VALUES (25),(50),(100),(300)) limits(n)
            WHERE position<=n GROUP BY n ORDER BY n''',
        'Delivery': 'SELECT * FROM delivery ORDER BY month_start',
        'PaymentPatterns': 'SELECT methods, count(*) AS delivered, count(*) FILTER(WHERE abs(gap_brl)>0.01) AS discrepancies, sum(abs(gap_brl)) AS absolute_gap_brl FROM fact_order WHERE status=$$delivered$$ GROUP BY 1 ORDER BY 2 DESC',
        'SimulatedRefunds': 'SELECT * FROM simulated_refunds ORDER BY case_id',
        'Audit': 'SELECT run_id,loaded_at AT TIME ZONE $$UTC$$ AS loaded_utc,source_name,row_count,changed,digest FROM load_history ORDER BY run_id DESC LIMIT 50',
        'Exceptions': "SELECT * FROM reconciliation WHERE result <> 'Exact' ORDER BY abs(gap_brl) DESC NULLS LAST, order_id",
        'Sellers': 'SELECT * FROM seller_review ORDER BY delay_rank, seller_id',
        'Cancellations': 'SELECT * FROM cancellations ORDER BY month, country',
        'Orders': 'SELECT * FROM reconciliation ORDER BY purchase_date, order_id',
    }
    with pd.ExcelWriter(OUT / 'CommerceGuard.xlsx', engine='xlsxwriter') as writer:
        writer.book.add_worksheet('Overview')
        for name, sql in queries.items():
            cur = db.execute(sql)
            frame = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
            frame.to_csv(OUT / f'{name}.csv', index=False)
            if name == 'Orders':
                continue
            # pandas otherwise exports PostgreSQL Decimal objects as Excel text.
            # Preserve Decimal precision in SQL and CSV. Convert only the Excel copy.
            numeric = []
            for idx, column in enumerate(frame):
                sample = frame[column].dropna()
                if len(sample) and isinstance(sample.iloc[0], Decimal):
                    frame[column] = frame[column].astype(float)
                    numeric.append(idx)
            if name == 'Summary':
                print(frame.to_string(index=False))
            frame.to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            sheet.hide_gridlines(2)
            sheet.set_row(0, 26)
            sheet.set_zoom(85)
            sheet.set_tab_color('#CD7629' if name == 'SimulatedRefunds' else '#316484')
            sheet.freeze_panes(1, 1)
            sheet.set_column(0, len(frame.columns)-1, 23)
            sheet.set_column(0, 0, 38)
            if name == 'Queue':
                sheet.set_column(1, 1, 40)
                sheet.set_column(15, 15, 38)
                sheet.conditional_format('N2:N'+str(len(frame)+1), {'type':'data_bar','bar_color':'#139786'})
            for idx in numeric:
                sheet.set_column(idx, idx, 23, writer.book.add_format({'num_format':'#,##0.00'}))
            sheet.add_table(0, 0, len(frame), len(frame.columns)-1,
                            {'columns': [{'header': c} for c in frame.columns],
                             'style': 'Table Style Medium 2'})
        summary = writer.sheets['Summary']
        summary.write('F1','Delivered checks')
        summary.write('F2','Over one cent')
        summary.write_formula('G2','=COUNTIF(Queue!G:G,">0.01")+COUNTIF(Queue!G:G,"<-0.01")',None,
                              int(pd.read_csv(OUT/'Queue.csv').gap_brl.abs().gt(.01).sum()))
        summary.write('F3','Missing payment')
        summary.write_formula('G3','=COUNTIF(Queue!D:D,"Missing payment")',None,
                              int(pd.read_csv(OUT/'Queue.csv').result.eq('Missing payment').sum()))
        summary.set_column('F:G',24)
        chart = writer.book.add_chart({'type': 'bar'})
        chart.add_series({'categories': '=Summary!$A$3:$A$7', 'values': '=Summary!$B$3:$B$7',
                          'fill': {'color': '#008579'}, 'data_labels': {'value': True}})
        chart.set_title({'name': 'Non-exact orders by reconciliation result'})
        chart.set_legend({'none': True})
        writer.sheets['Summary'].insert_chart('A10', chart)
        add_overview(writer, OUT)


if __name__ == '__main__':
    with connect() as db:
        load(db)
        report(db)
    build(OUT)
    package(OUT)
    compact(OUT)
    executive(OUT)
