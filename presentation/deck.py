"""Rebuild the case study for the pinned snapshot."""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pathlib import Path

deck=Presentation()
deck.slide_width=Inches(13.333)
deck.slide_height=Inches(7.5)
ink,teal,mint,white='102F42','007566','70E2C7','FFFFFF'


def box(x,y,w,h,color):
    shape=slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,*map(Inches,(x,y,w,h)))
    shape.fill.solid()
    shape.fill.fore_color.rgb=RGBColor.from_string(color)
    shape.line.fill.background()


def label(x,y,w,h,text,size,color=ink,bold=False):
    frame=slide.shapes.add_textbox(*map(Inches,(x,y,w,h))).text_frame
    frame.word_wrap=True
    p=frame.paragraphs[0]
    p.text=text
    p.font.name='Arial'
    p.font.size=Pt(size)
    p.font.bold=bold
    p.font.color.rgb=RGBColor.from_string(color)


def page(section,title):
    global slide
    slide=deck.slides.add_slide(deck.slide_layouts[6])
    box(0,0,13.333,7.5,'F5F8F8')
    label(.65,.38,12,.4,'COMMERCEGUARD     /     '+section.upper(),14,teal,True)
    label(.65,1,12,1.05,title,32,ink,True)
    label(.65,6.88,12,.4,f'Olist Brazil   /   UCI Online Retail                                      Operations review     •     {len(deck.slides):02}',12)


def cards(items,note):
    for i,(number,body) in enumerate(items):
        x=.7+4.07*i
        box(x,2.32,3.8,2.7,ink)
        label(x+.15,2.6,3.5,.7,number,27,mint,True)
        label(x+.15,3.5,3.45,1.4,body,17,white)
    label(.68,5.45,12,1.2,note,18)


page('Decision','Which orders should finance investigate first?')
cards([('99,441','Brazilian orders in the source snapshot'),('96,478','Orders recorded as delivered'),('299','Delivered orders with a gap above one cent')],'Start with the largest differences. Compare receipts, instalment terms and settlement records before drawing conclusions.')
page('Data design','Keep one row per order')
cards([('01   /   Extract','Check source hashes. Load CSV and Excel data with pandas.'),('02   /   Model','Sum items and payments separately in PostgreSQL before joining.'),('03   /   Verify','Compare counts and amounts to source totals, then publish the review queue.')],'A direct item-to-payment join would overstate recorded payments by R$4,461,854.54 on orders with both sides present.')
page('Reconciliation','Follow one delivery through the model')
cards([('R$466.28','Merchandise plus freight'),('R$504.37','Recorded card payment over six instalments'),('+R$38.09','Recorded payment above the expected total')],'The order arrived 14 days late. A payment gap, an extreme amount and a delay contribute 35 + 25 + 10 review points.')
page('Review capacity','How much of the absolute gap is in reach?')
for i,(n,amount) in enumerate([(25,1274.20),(50,1777.54),(100,2474.24),(300,3230.30)]):
    y=2.27+.73*i
    label(.7,y,2,.5,f'First {n}',17)
    box(2.65,y+.07,7.4,.32,'D8E7E5')
    box(2.65,y+.07,7.4*amount/3230.30,.32,teal)
    label(10.25,y,2.6,.5,f'R$ {amount:,.2f}',17,ink,True)
label(.7,5.45,12,1.1,'The first 100 reviews cover 76.6% of absolute differences above one cent. This measures queue coverage. Recovery remains unknown.',18)
page('Customer experience','Late deliveries deserve a separate review')
cards([('62.4%','Low scores among 6,381 reviewed late orders'),('9.2%','Low scores among 89,443 reviewed on-time orders'),('8','Delivered orders without delivery timestamps')],'Low means an average order rating of two or below. Compare routes and product mix before assigning responsibility.')
page('Control boundaries','Separate cancellation evidence from refund tests')
cards([('541,909','Independent UK retail source lines'),('9,288','Positive-price, negative-quantity cancellation lines'),('5 scenarios','Fictional refund checks isolated from operating results')],'UCI cancellation lines can include adjustments. Keep their GBP values separate from Olist BRL. Confirm physical returns with warehouse evidence.')
page('Recommendation','Pilot a review process with finance')
cards([('Finance','Check the first 100 cases against settlement records.'),('Operations','Investigate delays by seller, category and destination.'),('Analytics','Record case outcomes and review time before adjusting the score.')],'Track confirmed discrepancies per review hour. Sample lower-ranked cases to check what prioritization misses.')
target=Path(__file__).with_name('CommerceGuard.pptx')
deck.save(target)
assert len(Presentation(target).slides)==7
