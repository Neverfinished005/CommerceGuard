"""Build a compact variant without changing the verified investigation workbook."""
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
import pandas as pd
from tableau import EXTRACT, make_extract


def compact(out):
    queue = pd.read_csv(out/'Queue.csv')
    with ZipFile(out/'CommerceGuard-Direct.twbx') as original:
        root = ET.fromstring(original.read('CommerceGuard-Direct.twb'))
    dashboard = root.find('dashboards/dashboard')
    dashboard.find('size').attrib.update(minwidth='990', maxwidth='990',
                                         minheight='720',maxheight='720')
    dashboard.find('.//run').text='CommerceGuard   /   Select a month to inspect ranked cases'
    dashboard.find('.//run').set('fontsize','15')
    # The source chart has one selectable mark per month, independent of result.
    monthly, detail = root.findall('worksheets/worksheet')
    for sheet, measure in [(monthly,'Cases'),(detail,'Priority')]:
        enc = sheet.find('.//encodings')
        enc.clear()
        ET.SubElement(enc,'text',column=f'[queue].[sum:{measure}:qk]')
    for window in root.findall("windows/window[@class='worksheet']"):
        cards=window.find('cards')
        cards.remove(cards.find("edge[@name='right']"))
    detail.find('table/rows').text='[queue].[none:Order:nk]'
    # Tableau orders discrete text alphabetically. Prefix with the unique review rank.
    labels=queue.position.astype(str).str.zfill(4)+' / '+queue.order_id.str[:8]
    view=pd.DataFrame(dict(Month=queue.purchase_date.str[:7],Order=labels,
                           Result=queue.result,Priority=queue.priority,Cases=1,
                           Gap=queue.gap_brl.abs()))
    if not labels.is_unique or not queue.priority.is_monotonic_decreasing:
        raise ValueError('Check queue ordering before creating the presentation')
    with TemporaryDirectory(dir=out) as folder:
        path=Path(folder)/'ReviewQueue.hyper'
        make_extract(view,path)
        bundle=path.with_suffix('.twbx')
        with ZipFile(bundle,'w',ZIP_DEFLATED) as archive:
            archive.writestr('CommerceGuard-Compact.twb', ET.tostring(root,encoding='utf-8',xml_declaration=True))
            archive.write(path,EXTRACT)
        bundle.replace(out/'CommerceGuard-Compact.twbx')


if __name__=='__main__':
    compact(Path(__file__).resolve().parent/'reports')
