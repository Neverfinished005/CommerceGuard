"""Independent controls on exported artifacts. No native app is launched."""
import unittest
from zipfile import ZipFile

import pandas as pd
from openpyxl import load_workbook
from pipeline import OUT


def setUpModule():
    if not (OUT / 'Queue.csv').exists():
        raise unittest.SkipTest('needs generated reports: run pipeline.py first')


class DesktopInputs(unittest.TestCase):
    def test_excel_formula_controls(self):
        path = OUT / 'CommerceGuard.xlsx'
        source = load_workbook(path, read_only=True)
        cached = load_workbook(path, read_only=True, data_only=True)
        try:
            rows = list(source['Queue'].values)[1:]
            controls = {
                'G2': ('=COUNTIF(Queue!G:G,">0.01")+COUNTIF(Queue!G:G,"<-0.01")',
                       sum(r[6] is not None and abs(r[6]) > .01 for r in rows)),
                'G3': ('=COUNTIF(Queue!D:D,"Missing payment")',
                       sum(r[3] == 'Missing payment' for r in rows))
            }
            for cell, (formula, count) in controls.items():
                self.assertEqual(source['Summary'][cell].value, formula)
                self.assertEqual(cached['Summary'][cell].value, count)
        finally:
            source.close()
            cached.close()

    def test_power_query_source(self):
        df = pd.read_csv(OUT / 'Orders.csv', dtype={'order_id': str})
        self.assertEqual(len(df), 99441)
        self.assertTrue(df.order_id.is_unique)
        self.assertTrue(pd.to_datetime(df.purchase_date,format='%Y-%m-%d').notna().all())
        for field in ['delay_days','customer_orders']:
            self.assertTrue((df[field].dropna()%1==0).all())
        for field in ['paid_brl','expected_brl','gap_brl']:
            self.assertTrue((df[field].round(2)==df[field]).where(df[field].notna(), True).all())
        counts = df.loc[df.status=='delivered','result'].value_counts()
        self.assertEqual((counts['Above expected'],counts['Below expected']),(260,39))

    def test_tableau_every_month(self):
        with ZipFile(OUT/'CommerceGuard.twbx') as archive:
            cases = pd.read_csv(archive.open('Data/Cases.csv'))
        q = pd.read_csv(OUT/'Queue.csv')
        self.assertEqual(set(cases.Month),set(q.purchase_date.str[:7]))
        for month, group in cases.groupby('Month'):
            expected = q[q.purchase_date.str.startswith(month)]
            self.assertEqual(set(group.Order),set(expected.order_id))
            self.assertEqual(group.Cases.sum(),len(expected))
            self.assertEqual(group.Priority.sum(),expected.priority.sum())

    def test_overview(self):
        book = load_workbook(OUT/'CommerceGuard.xlsx', data_only=True)
        page = book.active
        self.assertEqual([page[cell].value for cell in ['A6','D6','G6','J6']],
                         [99441,96478,299,3420])
        self.assertEqual(len(page._charts),2)
        for address in ['A26','D26','G26','J26']:
            self.assertIn(page[address].hyperlink.location.split('!')[0],book.sheetnames)
        book.close()
