from pathlib import Path
import subprocess
import tempfile

page=(Path(__file__).resolve().parents[1]/'reports/Review.html').read_text()
checks="""<script>
function verify(value){if(!value)throw Error('check failed')}
verify(el('rows').rows.length===40)
el('rows').rows[0].click();verify(el('reason').textContent.includes('70 review points'));el('detail').close()
el('next').click();verify(start===40)
el('signal').selectedIndex=3;el('signal').onchange();verify(el('rows').rows.length===25)
el('search').value='nothingfound';el('search').oninput();verify(!el('rows').rows.length)
for(const k of Object.keys(data)){openTab(k);verify(el('rows').rows.length>0)}
verify(el('rows').rows.length===5)
document.title='PASSED'
</script>"""
with tempfile.TemporaryDirectory() as tmp:
    test=Path(tmp)/'check.html'
    test.write_text(page.replace('</html>',checks+'</html>'))
    result=subprocess.run(['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','--headless',
        '--disable-background-networking','--no-first-run','--user-data-dir='+tmp+'/user',
        '--dump-dom',test.as_uri()],capture_output=True,text=True,timeout=40,check=True)
    assert '<title>PASSED</title>' in result.stdout, result.stderr[-400:]
    print('Chrome checks passed')
