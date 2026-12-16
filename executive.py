"""Build an independent, locally packaged Tableau executive view."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd
from tableau import EXTRACT, make_extract

NAVY, TEAL, PALE = '#103349', '#087F78', '#E8F4F2'
TIERS = {'1 High': '#C64F3E', '2 Medium': '#CB8119', '3 Standard': TEAL}
SELLERS = 'Data/Extracts/SellerRates.hyper'
add = ET.SubElement


def inputs(out):
    q = pd.read_csv(out/'Queue.csv')
    tier = pd.cut(q.priority, [-1, 34, 59, float('inf')], labels=list(TIERS)[::-1])
    orders = q.position.astype(str).str.zfill(4)+' / '+q.order_id.str[:8]
    # Preserve the exact review rank while exposing payment direction in the label.
    indicator = q.gap_brl.map(lambda x: 'missing' if pd.isna(x) else
                              f'{x:+.2f}' if abs(x) > .01 else '—')
    queue = pd.DataFrame(dict(Month=q.purchase_date.str[:7], Order=orders+' / '+indicator,
                              Result=tier.astype(str), Priority=q.priority, Cases=1,
                              Gap=q.gap_brl.abs().where(q.gap_brl.abs()>.01, 0)))
    sellers = pd.read_csv(out/'Sellers.csv').sort_values(
        ['late_pct','delivered_orders','seller_id'], ascending=[False,False,True]).head(6)
    labels = [f'{n:02} / {r.seller_id[:6]}   ({r.delivered_orders})'
              for n,r in enumerate(sellers.itertuples(),1)]
    rates = pd.DataFrame(dict(Seller=labels, Identifier=sellers.seller_id, Scope='Full period',
                              Delivered=sellers.delivered_orders, Late=sellers.late_orders,
                              Rate=sellers.late_pct))
    if not queue.Order.is_unique or not q.priority.is_monotonic_decreasing:
        raise ValueError('Review queue must have unique ranked orders')
    return queue, rates


def layout(root, queue):
    dashboard = root.find('dashboards/dashboard')
    dashboard.find('size').attrib.update(minwidth='1020',maxwidth='1020',
                                         minheight='760',maxheight='760')
    dashboard.remove(dashboard.find('layout-options'))
    base = dashboard.find('zones/zone')
    for child in list(base):
        base.remove(child)

    def zone(idx,x,y,w,h,**attrs):
        return add(base,'zone',id=str(idx),x=str(x),y=str(y),w=str(w),h=str(h),**attrs)

    def background(z,color):
        style=add(z,'zone-style')
        for attr,value in [('margin','3'),('padding','5'),('background-color',color)]:
            add(style,'format',attr=attr,value=value)

    def text(idx,x,y,w,h,lines,bg):
        z=zone(idx,x,y,w,h,**{'type-v2':'text'})
        block=add(z,'formatted-text')
        for size,color,label in lines:
            add(block,'run',fontsize=str(size),fontcolor=color,bold='true').text=label
        background(z,bg)

    text(10,0,0,100000,7400,[(17,'#FFFFFF','  CommerceGuard     /     Operations review'),
                               (10,'#82E6D2','       OLIST BRAZIL    •    FULL PERIOD')],NAVY)
    cards=[('REVIEW CASES',f'{len(queue):,}'),
           ('HIGH PRIORITY',f'{(queue.Result=="1 High").sum():,}'),
           ('GAPS OVER R$0.01',f'{(queue.Gap>0).sum():,}'),
           ('ABSOLUTE GAP',f'R$ {queue.Gap.sum():,.2f}')]
    for i,(label,value) in enumerate(cards):
        text(11+i,i*25000,7400,25000,11400,
             [(9,TEAL,'  '+label+'\n'),(18,NAVY,' '+value)], PALE)
    text(15,0,18800,100000,5600,[(10,NAVY,'  Select a month to explore cases.    '),
         (10,TIERS['1 High'],'High 60+      '),(10,TIERS['2 Medium'],'Medium 35–59      '),
         (10,TEAL,'Standard 0–34')],'#F5F8FA')
    for idx,name,x,y,w,h in [
        (2,'Monthly cases',0,24400,31500,70600),
        (3,'Order priority',62500,24400,37500,70600),
        (4,'Risk bands',31500,24400,31000,20200),
        (5,'Payment gaps',31500,44600,31000,20200),
        (6,'Seller delays',31500,64800,31000,30200)]:
        background(zone(idx,x,y,w,h,name=name),'#FFFFFF')
    text(16,0,95000,100000,5000,[(9,'#FFFFFF',
         '  Seller rates cover the full period (50+ deliveries).    Order labels show rank / ID / signed BRL gap.    Gaps require verification.')],NAVY)


def workbook(root,queue):
    source=root.find('datasources/datasource')
    # Reuse the validated three-dimension, three-measure Hyper schema.
    seller_xml=ET.tostring(source,encoding='unicode').replace(EXTRACT,SELLERS)
    for old,new in [('Review queue','Seller performance'),('queue','sellers'),
                    ('Month','Seller'),('Order','Identifier'),('Result','Scope'),
                    ('Priority','Delivered'),('Cases','Late'),('Gap','Rate')]:
        seller_xml=seller_xml.replace(old,new)
    seller=ET.fromstring(seller_xml)
    root.find('datasources').append(seller)
    # Tableau resolves categorical palettes on the datasource's local field instance.
    instance = root.find(".//column-instance[@name='[none:Result:nk]']")
    source.append(deepcopy(instance))
    source.find("column[@name='[Gap]']").set('default-format','n#,##0.00')
    palette = add(add(add(source,'style'),'style-rule',element='mark'),
                  'encoding',attr='color',field=instance.get('name'),type='palette')
    for label,color in TIERS.items():
        add(add(palette,'map',to=color),'bucket').text=f'"{label}"'
    sheets=root.find('worksheets')
    template=deepcopy(sheets[0])
    sheets.clear()
    windows=root.find('windows')
    dashboard=windows.find("window[@class='dashboard']")
    viewpoints=dashboard.find('viewpoints')
    viewpoints.clear()
    win=deepcopy(windows.find("window[@class='worksheet']"))
    cards=win.find('cards')
    cards.remove(cards.find("edge[@name='right']"))
    for old in windows.findall("window[@class='worksheet']"):
        windows.remove(old)

    for name,title,dimension,measure,band in [
        ('Monthly cases','Cases by purchase month','Month','Cases',False),
        ('Risk bands','Cases by priority','Result','Cases',True),
        ('Payment gaps','Absolute gap by priority (BRL)','Result','Gap',True),
        ('Seller delays','Highest late rates (%)','Seller','Rate',False),
        ('Order priority','Ranked orders  /  review points','Order','Priority',True)]:
        sheet=deepcopy(template)
        sheet.set('name',name)
        options=ET.Element('layout-options')
        sheet.insert(0,options)
        add(add(add(options,'title'),'formatted-text'),'run',bold='true',fontsize='11',fontcolor=NAVY).text=title
        db='sellers' if name=='Seller delays' else 'queue'
        if db=='sellers':
            xml=ET.tostring(sheet,encoding='unicode').replace('Review queue','Seller performance').replace('queue','sellers')
            for old,new in [('Month','Seller'),('Order','Identifier'),('Result','Scope'),
                            ('Priority','Delivered'),('Cases','Late'),('Gap','Rate')]:
                xml=xml.replace(old,new)
            sheet=ET.fromstring(xml)
        table=sheet.find('table')
        table.find('rows').text=f'[{db}].[none:{dimension}:nk]'
        field=f'[{db}].[sum:{measure}:qk]'
        table.find('cols').text=field
        pane=table.find('panes/pane')
        enc=pane.find('encodings')
        enc.clear()
        if band:
            attr='[queue].[none:Result:nk]'
            add(enc,'color',column=attr)
        if name in ('Risk bands', 'Payment gaps', 'Seller delays'):
            # The marks carry the values. Reclaim the axis and field captions for rows.
            style=table.find('style')
            add(add(style,'style-rule',element='axis'),'format',
                {'attr':'display','class':'0','field':field,'scope':'cols','value':'false'})
            add(add(style,'style-rule',element='label'),'format',attr='display',
                field=f'[{db}].[none:{dimension}:nk]',value='false')
        add(enc,'text',column=field)
        rule=add(add(pane,'style'),'style-rule',element='mark')
        for attr,val in [('mark-labels-show','true'),('mark-labels-cull','false' if dimension=='Result' else 'true')]:
            add(rule,'format',attr=attr,value=val)
        if not band:
            add(rule,'format',attr='mark-color',value=NAVY if db=='sellers' else TEAL)
        sheets.append(sheet)
        window=deepcopy(win)
        window.set('name',name)
        windows.append(window)
        add(add(viewpoints,'viewpoint',name=name),'zoom',
            type='fit-width' if dimension=='Order' else 'entire-view')
    root.find(".//command/param[@name='exclude']").set('value','Monthly cases,Seller delays')
    layout(root,queue)


def executive(out):
    queue,rates=inputs(out)
    with ZipFile(out/'CommerceGuard-Direct.twbx') as z:
        root=ET.fromstring(z.read('CommerceGuard-Direct.twb'))
    workbook(root,queue)
    with TemporaryDirectory(dir=out) as folder:
        path=Path(folder)/'CommerceGuard-Executive.twbx'
        with ZipFile(path,'w',ZIP_DEFLATED) as z:
            z.writestr('CommerceGuard-Executive.twb',ET.tostring(root,encoding='utf-8',xml_declaration=True))
            for data,member in [(queue,EXTRACT),(rates,SELLERS)]:
                local=Path(folder)/Path(member).name
                make_extract(data,local)
                z.write(local,member)
        path.replace(out/path.name)


if __name__=='__main__':
    executive(Path(__file__).resolve().parent/'reports')
