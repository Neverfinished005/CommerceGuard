"""Exercise the workbook generator without access to real order data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tableau import package


class TableauTest(unittest.TestCase):
    def test_desktop_window_contract(self):
        with TemporaryDirectory() as folder:
            out = Path(folder)
            (out/'Queue.csv').write_text(
                'purchase_date,order_id,result,priority,gap_brl\n'
                '2018-03-01,test1,Above expected,35,1.25\n')
            legacy = out/'CommerceGuard-Hyper.twbx'
            legacy.write_bytes(b'old version')
            package(out)
            current = (out/'CommerceGuard.twbx').read_bytes()
            self.assertEqual(current, legacy.read_bytes())
            self.assertEqual(current, (out/'CommerceGuard-Direct.twbx').read_bytes())
            with ZipFile(out/'CommerceGuard.twbx') as archive:
                root = ET.fromstring(archive.read('CommerceGuard-Direct.twb'))
                self.assertIsNone(root.find('.//extract'))
                self.assertIsNone(root.find(".//connection[@class='textscan']"))
                source = root.find("./datasources/datasource/connection[@class='federated']")
                named = source.find('named-connections/named-connection')
                extract = named.find("connection[@class='hyper']")
                relation = source.find('relation')
                self.assertEqual(relation.get('connection'), named.get('name'))
                self.assertEqual(relation.get('table'), '[Extract].[Extract]')
                self.assertEqual(len(source.findall('metadata-records/metadata-record')), 6)
                self.assertGreater(archive.getinfo(extract.get('dbname')).file_size, 0)

        self.assertRegex(root.get('source-build',''), r'^\d+\.\d+\.\d+ \([\d.]+\)$')
        names = {sheet.get('name') for sheet in root.findall('worksheets/worksheet')}
        windows = root.findall("windows/window[@class='worksheet']")
        self.assertEqual({win.get('name') for win in windows}, names)
        for win in windows:
            self.assertEqual(win[0].tag,'cards')
            cards = {c.get('type') for c in win.findall('cards/edge/strip/card')}
            self.assertTrue({'columns','rows','marks'}.issubset(cards))
        dashboard = root.find("windows/window[@class='dashboard']")
        self.assertEqual([e.tag for e in dashboard], ['viewpoints','active','device-preview'])
        self.assertEqual({v.get('name') for v in dashboard.findall('viewpoints/viewpoint')}, names)
        self.assertIsNotNone(dashboard.find('device-preview/device'))
