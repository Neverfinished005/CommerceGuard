"""Capture the real local dashboard in Chrome and encode a captioned walkthrough."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
from playwright.sync_api import sync_playwright
from imageio_ffmpeg import get_ffmpeg_exe

root=Path(__file__).resolve().parents[1]
out=root/'reports'
with TemporaryDirectory() as tmp, sync_playwright() as client:
    browser=client.chromium.launch(channel='chrome',headless=True)
    p=browser.new_page(viewport={'width':1440,'height':900})
    p.goto((out/'Review.html').as_uri())
    p.add_style_tag(content='body{zoom:.88} #caption{position:fixed;bottom:0;left:0;right:0;background:#102f42;color:white;padding:22px 4%;font:22px system-ui;border-top:5px solid #41d8bb}')
    p.evaluate("document.body.append(Object.assign(document.createElement('footer'),{id:'caption'}))")
    frames=[]
    def capture(caption):
        p.locator('#caption').evaluate('(element,t)=>element.textContent=t',caption)
        path=Path(tmp)/f'{len(frames):02}.png'
        p.screenshot(path=path)
        frames.append(path)
    capture('01   /   Start with 3,420 delivered orders flagged for payment or delivery review.')
    p.locator('#bars button').nth(2).click()
    assert p.locator('#rows tr').count()==25
    capture('02   /   Select Extreme gap. These 25 orders account for R$1,303.44 in absolute differences.')
    p.locator('#rows tr').first.click()
    assert '70 review points' in p.locator('#reason').inner_text()
    p.locator('#reason').evaluate("e=>e.textContent+=' • Inspect the six-instalment receipt before drawing conclusions.'")
    capture('03   /   Inspect the evidence behind the priority score.')
    p.locator('dialog button').click()
    p.locator('#tabs button').nth(1).click()
    capture('04   /   Compare sellers with at least 50 dated deliveries. Shared orders can appear more than once.')
    p.locator('#tabs button').nth(2).click()
    capture('05   /   Check delivery cohorts. 36,427 orders crossed a calendar month before delivery.')
    p.locator('#tabs button').nth(3).click()
    capture('06   /   Switch to UCI. These GBP cancellation lines cannot confirm physical returns.')
    p.locator('#tabs button').nth(4).click()
    capture('07   /   Test five fictional refund scenarios. Keep these figures out of operating totals.')
    browser.close()
    subprocess.run([get_ffmpeg_exe(),'-loglevel','error','-y','-framerate','1/6','-i',tmp+'/%02d.png',
                    '-r','24','-pix_fmt','yuv420p','-c:v','libx264','-movflags','+faststart',
                    str(out/'Walkthrough.mp4')],check=True)
