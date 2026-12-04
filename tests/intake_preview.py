"""No live network requests: test generated pages on localhost, stub transport when needed."""
import contextlib, http.server, threading, json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT/'dist'),**kwargs)
    def log_message(self,*args): pass

def common(form):
    for k,v in dict(company_name='Synthetic Co',company_country='Korea',contact_name='Test Contact',contact_email='test@example.invalid').items():
        form.locator('[name='+k+']').fill(v)
    form.locator('[name=privacy_consent]').check()

def main():
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base='http://127.0.0.1:'+str(server.server_port)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            for width in (1280,390):
                for lang in ('en','ko','ru'):
                    page=browser.new_page(viewport={'width':width,'height':850})
                    page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base) else route.abort())
                    errors=[]; page.on('pageerror',lambda error:errors.append(str(error)))
                    page.goto(base+'/'+lang+'/projects/kcap-kg-001/')
                    page.locator('a[href="#project-interest"]').click()
                    form=page.locator('[data-intake=project_interest]')
                    expect(form).to_have_count(1)
                    assert form.locator('[name=project_id]').input_value()=='KCAP-KG-001'
                    assert form.locator('[name=project_title]').input_value()
                    button=form.locator('button[type=submit]'); expect(button).to_be_enabled()
                    button.click(); expect(form.locator('[role=status]')).to_have_attribute('data-state','error')
                    common(form); form.locator('[name=message]').fill('Synthetic test interest')
                    button.click(); expect(form.locator('[role=status]')).to_have_attribute('data-state','preview')
                    button.click(); expect(form.locator('[role=status]')).to_have_attribute('data-state','preview')
                    assert form.locator('[name=message]').input_value()=='Synthetic test interest'
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
                    page.goto(base+'/'+lang+'/contact/?project=KCAP-KG-001')
                    expect(page.locator('[data-intake=project_interest]')).to_have_count(1)
                    page.goto(base+'/'+lang+'/contact/')
                    expect(page.locator('#enquiry')).to_have_count(1)
                    assert page.locator('#enquiry').get_attribute('data-endpoint') is None
                    page.goto(base+'/'+lang+'/showroom/')
                    cards=page.locator('[data-demo-listing]'); expect(cards).to_have_count(4)
                    expect(page.locator('[data-demo-notice]')).to_be_visible()
                    expect(page.locator('[data-demo-badge]')).to_have_count(4)
                    page.locator('[data-showroom-type=service]').click()
                    expect(page.locator('[data-demo-listing]:visible')).to_have_count(1)
                    page.locator('[data-showroom-type=all]').click()
                    page.locator('[data-showroom-category]').select_option('industry')
                    expect(page.locator('[data-demo-listing]:visible')).to_have_count(2)
                    page.locator('[data-showroom-category]').select_option('all')
                    page.locator('[data-showroom-search]').fill('no-match-xyz')
                    expect(page.locator('[data-showroom-empty]')).to_be_visible()
                    page.locator('[data-showroom-search]').fill('')
                    expect(page.locator('[data-demo-listing]:visible')).to_have_count(4)
                    cards.first.locator('a').click()
                    expect(page.locator('[data-demo-detail]')).to_be_visible()
                    expect(page.locator('[data-demo-badge]')).to_be_visible()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
                    page.goto(base+'/'+lang+'/showroom/')
                    page.locator('a[href="#showroom-offer"]').click()
                    form=page.locator('[data-intake=showroom_offer]'); expect(form).to_have_count(1); common(form)
                    form.locator('[name=offer_type]').select_option('technology')
                    form.locator('[name=category]').select_option('industry')
                    form.locator('[name=offer_name]').fill('Synthetic product')
                    form.locator('[name=offer_description]').fill('Synthetic description')
                    form.locator('[name=offer_url]').fill('ftp://example.invalid')
                    button=form.locator('button[type=submit]'); button.click()
                    expect(form.locator('[role=status]')).to_have_attribute('data-state','error')
                    form.locator('[name=offer_url]').fill('https://example.invalid')
                    form.locator('[name=buyer_email]').fill('buyer@example.invalid')
                    button.click(); expect(form.locator('[role=status]')).to_have_attribute('data-state','error')
                    form.locator('[name=buyer_contact_publication_consent]').check()
                    button.click(); expect(form.locator('[role=status]')).to_have_attribute('data-state','preview')
                    assert form.locator('input[type=file]').count()==0
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
                    page.goto(base+'/'+lang+'/business-landing/')
                    expect(page.locator('[data-landing-service]')).to_have_count(6)
                    expect(page.locator('[data-landing-format]')).to_have_count(2)
                    page.locator('a[href="#business-landing"]').click()
                    form=page.locator('[data-intake=business_landing]'); expect(form).to_have_count(1); common(form)
                    form.locator('[name=service_mode]').select_option('one_off')
                    form.locator('[name=message]').fill('Synthetic support request')
                    form.locator('button[type=submit]').click()
                    expect(form.locator('[role=status]')).to_have_attribute('data-state','preview')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
                    assert not errors,errors
                    page.close()
                    print('PASS',width,lang,'projects, showroom catalogue/search/filters/detail, landing services/formats, legacy contact, validation, repeat, overflow')
            page=browser.new_page()
            page.goto(base+'/en/projects/kcap-kg-001/')
            form=page.locator('[data-intake=project_interest]'); common(form)
            form.locator('[name=message]').fill('Synthetic test')
            # Simulate future enablement only inside this test page; intercept all outbound traffic.
            form.evaluate("(f)=>{f.dataset.endpoint='https://forms.koreacentralasia.com/intake.php';f.dataset.consentVersion='test-only'}")
            calls=[]
            def mock(route):
                if route.request.method=='OPTIONS':
                    route.fulfill(status=204,headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Methods':'POST, OPTIONS','Access-Control-Allow-Headers':'Content-Type'})
                    return
                d=route.request.post_data_json; calls.append(d)
                n=len(calls)
                headers={'Access-Control-Allow-Origin':'*','Content-Type':'application/json'}
                if n==1: route.abort()
                elif n==2: route.fulfill(status=202,headers=headers,json={'ok':True,'code':'queued'})
                else: route.fulfill(status=202,headers=headers,json={'ok':True,'schema_version':'0.1','status':'accepted','request_id':'KCAP-R-2026-0001','idempotency_key':d['idempotency_key']})
            page.route('https://forms.koreacentralasia.com/**',mock)
            button=form.locator('button[type=submit]')
            button.evaluate("(b)=>{b.click();b.click()}")
            expect(form.locator('[role=status]')).to_have_attribute('data-state','error')
            assert len(calls)==1
            button.click(); expect(form.locator('[role=status]')).to_have_attribute('data-state','error')
            button.click(); expect(form.locator('[role=status]')).to_have_attribute('data-state','accepted')
            assert len(calls)==3 and len({d['idempotency_key'] for d in calls})==1
            assert all(d['project_id']=='KCAP-KG-001' and d['request_type']=='project_interest' for d in calls)
            expect(button).to_be_disabled()
            print('PASS intercepted backend: double click, network failure, legacy response rejected, retry key, valid ID')
            browser.close()
    finally: server.shutdown(); server.server_close()

if __name__=='__main__': main()
