import unittest
from decimal import Decimal
from openpyxl import load_workbook
from pipeline import OUT
import pandas as pd


class ExportTest(unittest.TestCase):
    """Regression checks for the two pinned source archives."""
    def test_delivered(self):
        orders = pd.read_csv(OUT/'Orders.csv')
        delivered = orders[orders.status=='delivered']
        gaps = delivered[delivered.gap_brl.abs()>.01]
        queue = pd.read_csv(OUT/'Queue.csv')
        self.assertTrue(orders.order_id.is_unique and queue.order_id.is_unique)
        self.assertEqual(set(gaps.order_id), set(queue[queue.gap_brl.abs()>.01].order_id))
        self.assertEqual(len(gaps),299)
        self.assertEqual(sum(abs(Decimal(str(x))) for x in gaps.gap_brl), Decimal('3230.30'))
        self.assertEqual(pd.read_csv(OUT/'Delivery.csv').orders.sum(),len(delivered))

    def test_workbook(self):
        workbook = load_workbook(OUT/'CommerceGuard.xlsx',read_only=True)
        try:
            self.assertEqual(workbook.active.title,'Overview')
            self.assertEqual(workbook.active['G6'].value,'=Summary!G2')
            for sheet in workbook:
                if sheet.title == 'Overview':
                    continue
                self.assertEqual(sheet.max_row-1,len(pd.read_csv(OUT/(sheet.title+'.csv'))))
            rows = list(workbook['Queue'].values)[1:]
            self.assertEqual(sum(r[12] is True for r in rows),25)
            self.assertTrue(all(r[0]=='SIMULATED ONLY' for r in list(workbook['SimulatedRefunds'].values)[1:]))
        finally:
            workbook.close()

    def test_service_and_capacity(self):
        service = pd.read_csv(OUT/'Service.csv')
        self.assertEqual(service.orders.sum(),96478)
        self.assertTrue((service.reviewed<=service.orders).all())
        self.assertEqual(pd.read_csv(OUT/'RetailControl.csv').source_lines.sum(),541909)
        q = pd.read_csv(OUT/'Queue.csv')
        for limit, reviewed, gaps, amount in pd.read_csv(OUT/'Capacity.csv').itertuples(index=False):
            section=q.head(limit).gap_brl.abs()
            self.assertEqual(reviewed,len(section))
            self.assertEqual(gaps,(section>.01).sum())
            self.assertAlmostEqual(amount,section[section>.01].sum())
        self.assertEqual(q.priority.tolist(),sorted(q.priority,reverse=True))

    def test_tableau_package(self):
        from zipfile import ZipFile
        import xml.etree.ElementTree as xml
        with ZipFile(OUT/'CommerceGuard.twbx') as z:
            self.assertIsNone(z.testzip())
            wb=xml.fromstring(z.read('CommerceGuard.twb'))
            sheets={s.get('name') for s in wb.findall('./worksheets/worksheet')}
            self.assertIn(wb.find('.//action/source').get('worksheet'),sheets)
            self.assertEqual(wb.find('.//action/command').get('command'),'tsc:tsl-filter')
            self.assertIn('[Month]',wb.find('.//action/link').get('expression'))
            self.assertEqual(wb.find('.//param[@name="target"]').get('value'),
                             wb.find('./dashboards/dashboard').get('name'))
            self.assertEqual(pd.read_csv(z.open('Data/Cases.csv')).Order.nunique(),3420)
