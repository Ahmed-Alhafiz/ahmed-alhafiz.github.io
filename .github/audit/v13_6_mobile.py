#!/usr/bin/env python3
"""Production smoke and representative slow-mobile measurements. Never accept analytics."""
import json,time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
BASE='https://ahmedalhafiz.com'
o=Options()
for a in ('--headless=new','--no-sandbox','--disable-dev-shm-usage','--window-size=390,844'):o.add_argument(a)
o.set_capability('goog:loggingPrefs',{'browser':'ALL','performance':'ALL'})
d=webdriver.Chrome(options=o)
d.set_page_load_timeout(50)
w=WebDriverWait(d,12,poll_frequency=.1)
results=[]
def js(s,*args):return d.execute_script(s,*args)
def reject():
    els=d.find_elements(By.CSS_SELECTOR,'#analytics-consent button[data-consent=denied]')
    if els:els[0].click()
def check(name,fn):
    try:
        v=fn();r={'case':name,'passed':True,'data':v}
    except Exception as e:r={'case':name,'passed':False,'error':type(e).__name__+': '+str(e).splitlines()[0][:150]}
    results.append(r);print('LIVE_BROWSER_CASE',json.dumps(r,ensure_ascii=False),flush=True)
def load(path):d.get(BASE+path);reject()
def mobile(path):
    d.execute_cdp_cmd('Network.clearBrowserCache',{})
    d.execute_cdp_cmd('Network.emulateNetworkConditions',{'offline':False,'latency':150,'downloadThroughput':200000,'uploadThroughput':93750})
    d.execute_cdp_cmd('Emulation.setCPUThrottlingRate',{'rate':4})
    t=time.monotonic();load(path)
    w.until(lambda _:js('return !!document.querySelector(".hero-teaser")'))
    assert js('return document.documentElement.scrollWidth<=innerWidth+2')
    assert not d.find_elements(By.CSS_SELECTOR,'[data-open=passage],dialog#passage')
    assert not d.find_elements(By.CSS_SELECTOR,'a[href*="medium.com/@AhmedAlhafiz"]')
    timing=js("""const n=performance.getEntriesByType('navigation')[0];return {dom_ms:Math.round(n.domContentLoadedEventEnd),load_ms:Math.round(n.loadEventEnd),response_ms:Math.round(n.responseStart),transfer_bytes:performance.getEntriesByType('resource').reduce((s,e)=>s+e.transferSize,0)+n.transferSize,viewport:innerWidth};""")
    timing['wall_ms']=round((time.monotonic()-t)*1000)
    assert js("return !!document.querySelector('meta[http-equiv=Content-Security-Policy]')")
    assert not js('return window.__livePolicyViolations||[]')
    js("""window.__inlineProbe=false;window.__dataProbe=false;
          const a=document.createElement('script');a.textContent='window.__inlineProbe=true';document.head.append(a);
          const b=document.createElement('script');b.src='data:text/javascript,window.__dataProbe=true';document.head.append(b);""")
    w.until(lambda _:js('return window.__livePolicyViolations.length>=2'))
    assert js('return window.__inlineProbe===false && window.__dataProbe===false')
    timing['blocked_unauthorized_scripts']=len(js('return window.__livePolicyViolations'))
    js('window.__livePolicyViolations=[]')
    return timing
def cover(path):
    load(path)
    b=d.find_element(By.CSS_SELECTOR,'button.displayCover')
    assert not b.text.strip() and not b.find_elements(By.CSS_SELECTOR,'.zoom-hint')
    img=b.find_element(By.CSS_SELECTOR,'img')
    js('arguments[0].scrollIntoView({block:"center"})',img)
    img.click();w.until(lambda _:js('return document.querySelector("#fullcover").open'))
    w.until(lambda _:js('const i=document.querySelector("#fullcover img");return i.complete&&i.naturalWidth>0'))
    assert js('const i=document.querySelector("#fullcover img"),r=i.getBoundingClientRect();return r.width>0&&r.height>0&&r.left>=-2&&r.right<=innerWidth+2')
    d.find_element(By.CSS_SELECTOR,'#fullcover [data-close]').click()
    w.until(lambda _:not js('return document.querySelector("#fullcover").open'))
    assert not d.find_elements(By.CSS_SELECTOR,'a[href*="medium.com/@AhmedAlhafiz"]')
    assert not js('return window.__livePolicyViolations||[]')
    return {'opened':True,'closed':True}
def consent_tabs(path):
    load(path)
    first=d.current_window_handle
    try:
        d.switch_to.new_window('tab')
        second=d.current_window_handle
        load(path)
        d.find_element(By.CSS_SELECTOR,'[data-analytics-consent-reset]').click()
        w.until(lambda _:bool(d.find_elements(By.ID,'analytics-consent')))
        d.switch_to.window(first)
        w.until(lambda _:bool(d.find_elements(By.ID,'analytics-consent')))
        reject()
        w.until(lambda _:not d.find_elements(By.ID,'analytics-consent'))
        d.switch_to.window(second)
        w.until(lambda _:not d.find_elements(By.ID,'analytics-consent'))
        assert not d.find_elements(By.CSS_SELECTOR,'script[src*="googletagmanager"]')
        assert not js('return window.__livePolicyViolations||[]')
    finally:
        if d.current_window_handle!=first:d.close()
        else:
            for h in d.window_handles:
                if h!=first:d.switch_to.window(h);d.close()
        d.switch_to.window(first)
    assert not d.find_elements(By.CSS_SELECTOR,'script[src*="googletagmanager"]')
    return {'reset_synchronized':True,'denial_synchronized':True,'analytics_not_loaded':True}
try:
    d.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument',{'source':"window.__livePolicyViolations=[];addEventListener('securitypolicyviolation',e=>window.__livePolicyViolations.push({directive:e.violatedDirective,blocked:e.blockedURI}));"})
    d.execute_cdp_cmd('Network.enable',{})
    d.execute_cdp_cmd('Network.setBlockedURLs',{'urls':['*googletagmanager.com/*','*google-analytics.com/*','*analytics.google.com/*','*doubleclick.net/*']})
    d.execute_cdp_cmd('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':2,'mobile':True})
    for path in ('/','/en/','/de/','/id/'):check('slow-mobile '+path,lambda path=path:mobile(path))
    d.execute_cdp_cmd('Network.emulateNetworkConditions',{'offline':False,'latency':0,'downloadThroughput':-1,'uploadThroughput':-1})
    d.execute_cdp_cmd('Emulation.setCPUThrottlingRate',{'rate':1})
    for pre in ('','/en','/de'):
        for slug in ('umm-abbas','sirou-fi-alard','kitab-al-kutub','juhayman'):
            p=f'{pre}/books/{slug}/';check('cover '+p,lambda p=p:cover(p))
    for p in ('/privacy/','/id/privacy/'):
        check('consent tabs '+p,lambda p=p:consent_tabs(p))
finally:d.quit()
print('LIVE_BROWSER_SUMMARY',json.dumps({'total':len(results),'passed':sum(x['passed'] for x in results),'failed':sum(not x['passed'] for x in results)}),flush=True)
Path('/tmp/alhafiz-live-browser.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
