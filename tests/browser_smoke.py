"""Optional actual Chromium end-to-end local UI smoke, no external access."""
import os, subprocess, tempfile, socket, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    proc=subprocess.Popen([sys.executable,str(root/'app.py'),'--db',str(Path(tmp)/'test.sqlite3'),'--port','0'],stdout=subprocess.PIPE,text=True)
    try:
        url=proc.stdout.readline().strip();assert url.startswith('http://127.0.0.1:')
        exe=os.environ.get('CHROMIUM_PATH');browser=pw.chromium.launch(**({'executable_path':exe} if exe else {}),args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':390,'height':844},accept_downloads=True)
        errors=[];external=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('**/*',lambda route: route.continue_() if route.request.url.startswith(url+'/') else (external.append(route.request.url),route.abort()))
        page.goto(url)
        page.locator('#orders').set_input_files(root/'data/orders.csv');page.locator('#ledger').set_input_files(root/'data/ledger.csv')
        page.get_by_role('button',name='執行對帳匯入').click()
        page.wait_for_function("document.querySelector('#total').textContent==='9'")
        assert page.locator('#matched').inner_text()=='2';assert page.locator('#issues').inner_text()=='7';assert page.locator('#sql').inner_text()=='一致'
        page.locator('#flag').select_option('DUPLICATE_PAYMENT');page.wait_for_function("document.querySelector('#results').textContent==='顯示 1 筆'")
        assert 'O-002' in page.locator('#rows').inner_text()
        with page.expect_download() as info:page.locator('#export').click()
        csv=info.value.path().read_text(encoding='utf-8-sig');assert 'O-002' in csv and 'O-003' not in csv
        page.get_by_role('button',name='執行對帳匯入').click();page.wait_for_function("document.querySelector('#message').textContent.includes('帳本新增 0／略過 13')")
        page.locator('#flag').select_option('all');page.locator('#q').fill('O-004');page.wait_for_function("document.querySelector('#rows').textContent.includes('O-004') && document.querySelectorAll('#rows tr').length===1")
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert not errors and not external,(errors,external);browser.close()
    finally:proc.terminate();proc.wait(timeout=10)
print('Browser UI, upload, SQL parity, filter, CSV download, replay and mobile width: passed')
