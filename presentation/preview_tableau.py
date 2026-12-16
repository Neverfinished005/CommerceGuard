"""Generate an identifier-free Tableau view for the repository screenshot."""
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
from executive import inputs, workbook, make_extract, EXTRACT, SELLERS


def preview(out):
    queue, rates = inputs(out)
    queue['Order'] = 'Rank ' + queue.Order.str[:4]
    rates['Identifier'] = ['Seller %02d' % i for i in range(1,len(rates)+1)]
    rates['Seller'] = rates.Identifier+' ('+rates.Delivered.astype(str)+')'
    with ZipFile(out/'CommerceGuard-Direct.twbx') as z:
        root = ET.fromstring(z.read('CommerceGuard-Direct.twb'))
    workbook(root,queue)
    for run in root.findall('.//run'):
        if 'Order labels' in (run.text or ''):
            run.text='  Full-period seller rates (50+ deliveries).    Identifiers hidden for this preview.    Payment gaps require verification.'
    with TemporaryDirectory() as tmp, ZipFile(out/'CommerceGuard-Preview.twbx','w',ZIP_DEFLATED) as archive:
        archive.writestr('Preview.twb',ET.tostring(root,encoding='utf-8',xml_declaration=True))
        for frame,member in [(queue,EXTRACT),(rates,SELLERS)]:
            local=Path(tmp)/Path(member).name
            make_extract(frame,local)
            archive.write(local,member)


if __name__=='__main__':
    preview(Path(__file__).resolve().parents[1]/'reports')
