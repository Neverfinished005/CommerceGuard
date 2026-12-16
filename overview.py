"""Presentation layer for the local Excel report."""
import pandas as pd


def add_overview(writer, folder):
    book = writer.book
    page = book.get_worksheet_by_name('Overview')
    page.activate()
    page.hide_gridlines(2)
    page.set_tab_color('#007969')
    page.set_column('A:L', 12)
    page.set_default_row(19)
    page.set_zoom(85)
    page.set_landscape()
    page.fit_to_pages(1, 1)
    page.print_area('A1:L29')
    page.set_margins(.25, .25, .25, .25)
    ink, green, paper = '#102F42', '#006C5E', '#EDF5F4'

    def style(background, color, size, **options):
        return book.add_format(dict(font_name='Calibri', font_size=size,
                                    bg_color=background, font_color=color, bold=True,
                                    align='center', valign='vcenter', **options))

    banner = style(ink, '#FFFFFF', 22)
    caption = style(ink, '#79E0CB', 11)
    metric = style(paper, ink, 22, num_format='#,##0')
    label = style(paper, green, 11)
    link = style(green, '#FFFFFF', 12, underline=True)
    page.merge_range('A1:L1', 'COMMERCEGUARD    /    OLIST BRAZIL', caption)
    page.merge_range('A2:L3', 'Payment reconciliation and delivery review', banner)
    summary = pd.read_csv(folder/'Summary.csv')
    queue = pd.read_csv(folder/'Queue.csv')
    cap = pd.read_csv(folder/'Capacity.csv').set_index('review_limit')
    metrics = [('A','C','All orders', '=SUM(Summary!B2:B7)', summary.orders.sum()),
               ('D','F','Delivered', '=SUM(Summary!C2:C7)', summary.delivered.sum()),
               ('G','I','Delivered gaps over R$0.01', '=Summary!G2', queue.gap_brl.abs().gt(.01).sum()),
               ('J','L','Cases to review', '=COUNT(Queue!A:A)', len(queue))]
    for left,right,title,formula,value in metrics:
        page.merge_range(f'{left}5:{right}5', title, label)
        page.merge_range(f'{left}6:{right}7', '', metric)
        page.write_formula(left+'6', formula, metric, int(value))
    first = cap.loc[100,'absolute_gap_brl']
    ratio = first/cap.loc[300,'absolute_gap_brl']
    page.merge_range('A9:L10', f'The first 100 reviews cover {ratio:.1%} of absolute payment gaps over one cent  •  R$ {first:,.2f}', style(ink,'white',14))
    for col, title, categories, values, color in [
        ('A12','Delivered orders by exception', '=Summary!$A$3:$A$7','=Summary!$C$3:$C$7', green),
        ('G12','Absolute gap by review limit (BRL)', '=Capacity!$A$2:$A$5','=Capacity!$D$2:$D$5','#396C94')]:
        chart = book.add_chart({'type':'bar'})
        chart.add_series({'categories':categories,'values':values,'fill':{'color':color},
                          'data_labels':{'value':True,'num_format':'#,##0.00' if col=='G12' else '#,##0'}})
        chart.set_title({'name':title,'name_font':{'size':13,'color':ink}})
        chart.set_legend({'none':True})
        chart.set_y_axis({'reverse':True})
        chart.set_x_axis({'visible':False,'major_gridlines':{'visible':False}})
        chart.set_chartarea({'border':{'none':True}})
        chart.set_size({'width':518,'height':270})
        page.insert_chart(col,chart)
    page.merge_range('A23:L24','Check receipts, instalment schedules and settlements before assigning a cause. Differences do not establish losses.',label)
    for start,end,sheet,title in [('A','C','Queue','Review cases'),('D','F','Delivery','Delivery trends'),
                                  ('G','I','Service','Customer ratings'),('J','L','Audit','Load history')]:
        page.merge_range(f'{start}26:{end}27','',link)
        page.write_url(start+'26',f'internal:{sheet}!A1',link,title)
    page.merge_range('A29:L29','UCI cancellations are separate GBP records. SimulatedRefunds contains fictional cases only.',caption)
