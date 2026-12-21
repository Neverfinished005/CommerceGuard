from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import unittest

from tableauhyperapi import Connection, HyperProcess, Telemetry
from executive import EXTRACT, SELLERS, TIERS, inputs
from pipeline import OUT


def setUpModule():
    if not (OUT / 'Queue.csv').exists():
        raise unittest.SkipTest('needs generated reports: run pipeline.py first')


class ExecutiveTest(unittest.TestCase):
    def test_totals(self):
        queue, rates = inputs(OUT)
        self.assertEqual(queue.Result.value_counts().to_dict(),
                         {'1 High':26,'2 Medium':274,'3 Standard':3120})
        self.assertEqual(queue.Gap.gt(0).sum(),299)
        self.assertAlmostEqual(queue.Gap.sum(),3230.30)
        self.assertEqual(queue.Month.eq('2018-03').sum(),676)
        self.assertTrue(rates.Delivered.ge(50).all())
        self.assertTrue(rates.Rate.is_monotonic_decreasing)
        self.assertEqual(rates.Rate.iloc[0],30.14)

    def test_contents(self):
        with ZipFile(OUT/'CommerceGuard-Executive.twbx') as archive:
            root=ET.fromstring(archive.read('CommerceGuard-Executive.twb'))
            sheets={s.get('name') for s in root.findall('worksheets/worksheet')}
            self.assertEqual(len(sheets),5)
            self.assertEqual(sheets,{z.get('name') for z in root.findall('.//zone[@name]')})
            self.assertEqual(root.find(".//param[@name='exclude']").get('value'),
                             'Monthly cases,Seller delays')
            self.assertEqual({x.get('dbname') for x in root.findall(".//connection[@class='hyper']")},
                             {EXTRACT,SELLERS})
            with TemporaryDirectory() as tmp, HyperProcess(
                    Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU,parameters={'log_config':''}) as server:
                for member, expected in zip((EXTRACT,SELLERS),inputs(OUT)):
                    path=archive.extract(member,tmp)
                    with Connection(server.endpoint,path) as db:
                        rows=db.execute_list_query('SELECT * FROM "Extract"."Extract"')
                        self.assertEqual(sorted(map(tuple,rows)),
                                         sorted(expected.itertuples(index=False,name=None)))

    def test_priority_palette_and_spacing(self):
        with ZipFile(OUT/'CommerceGuard-Executive.twbx') as archive:
            root=ET.fromstring(archive.read('CommerceGuard-Executive.twb'))
        source=root.find("datasources/datasource[@name='queue']")
        palette=source.find("style/style-rule/encoding[@attr='color']")
        self.assertEqual(palette.get('field'),'[none:Result:nk]')
        self.assertEqual({m.findtext('bucket').strip('"'):m.get('to')
                          for m in palette.findall('map')},TIERS)
        for name in ['Risk bands','Payment gaps','Seller delays']:
            sheet=root.find(f"worksheets/worksheet[@name='{name}']")
            axis=sheet.find("table/style/style-rule[@element='axis']/format")
            self.assertEqual(axis.get('field'),sheet.findtext('table/cols'))
            self.assertEqual(axis.get('value'),'false')
            self.assertIsNone(sheet.find("table/style/style-rule[@element='label']/format[@value='false']"))
