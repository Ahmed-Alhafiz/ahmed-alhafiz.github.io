#!/usr/bin/env python3
from pathlib import Path
import sys,re,html,json,subprocess
from bs4 import BeautifulSoup
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'tools'))
BASE="7d8e19b127a7ee381ce7bfa7f3f777ade8dface3"
def get(p):return (ROOT/p).read_text(encoding='utf-8')
def put(p,t):(ROOT/p).write_text(t,encoding='utf-8')
def once(s,a,b,p):
    assert s.count(a)==1,(str(p),'unexpected source',a[:100])
    return s.replace(a,b,1)
def patch(p,a,b):put(p,once(get(p),a,b,p))
from document_security_integrity import POLICY,REFERRER,pages,inspect_page,verify
rows=pages()
for p,url in rows:
    inspect_page(p,url,False)
    raw=p.read_text(encoding='utf-8')
    match=list(re.finditer(r'<meta\s+charset=["\']?utf-8["\']?\s*/?>',raw,re.I))
    assert len(match)==1,(str(p),'charset count')
    m=match[0]
    added='<meta http-equiv="Content-Security-Policy" content="'+html.escape(POLICY,quote=True)+'"><meta name="referrer" content="'+REFERRER+'">'
    changed=raw[:m.end()]+added+raw[m.end():]
    assert changed.replace(added,'',1)==raw
    p.write_text(changed,encoding='utf-8')
# Apply the current stored consent to already-open tabs, with no tracking before
# a grant and no new events after a withdrawal. The existing ga-disable and
# consent-update behavior remains the same.
sync=r'''
  function syncConsentFromStorage(event) {
    if (event.key !== consentKey && event.key !== null) return;
    try {
      if (event.storageArea !== window.localStorage) return;
    } catch (_) { return; }
    const value = readConsent();
    if (value === 'granted') {
      if (!analyticsEnabled) enableAnalytics();
      document.getElementById('analytics-consent')?.remove();
    } else {
      disableAnalytics();
      if (value === 'denied') document.getElementById('analytics-consent')?.remove();
      else showBanner();
    }
  }

  window.addEventListener('storage', syncConsentFromStorage);
'''
for p in ('assets/analytics-ga4-28.js','assets/analytics-indonesia-pilot.js'):
    patch(p,'  function boot() {',sync+'\n  function boot() {')
    subprocess.run(['node','--check',p],check=True)
patch('tools/analytics_event_integrity.js','const window = { location, localStorage };','const window = { location, localStorage, addEventListener() {} };')
patch('tools/indonesian_analytics_integrity.cjs','const window = { location: new URL(page), localStorage };','const window = { location: new URL(page), localStorage, addEventListener() {} };')
# Invalidate the consent-loader cache without changing any page content.
for p,url in rows:
    raw=p.read_text(encoding='utf-8');new=raw
    for name in ('analytics-ga4-28.js','analytics-indonesia-pilot.js'):
        new=re.sub(r'(/assets/'+re.escape(name)+r')(?:\?[^"\']*)?(?=["\'])',r'\1?v=13.6',new)
    if new!=raw:p.write_text(new,encoding='utf-8')
# Real browser check: record policy violations in every page before its own JS.
p='.github/visual-review/verify_rc2.py'
patch(p,"driver.set_page_load_timeout(25)","driver.set_page_load_timeout(25)\ndriver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument',{'source':\"window.__documentPolicyViolations=[];addEventListener('securitypolicyviolation',e=>window.__documentPolicyViolations.push({directive:e.violatedDirective,blocked:e.blockedURI}));\"})")
patch(p,"    assert not all_('script[src*=\"googletagmanager\"]'), 'Analytics loaded without consent'","    assert not all_('script[src*=\"googletagmanager\"]'), 'Analytics loaded without consent'\n    assert js(\"return !!document.querySelector('meta[http-equiv=Content-Security-Policy]')\"),route")
patch(p,"        fn();results.append({'name':name,'pass':True})","        fn()\n        violations=js('return window.__documentPolicyViolations||[]')\n        assert not violations,('unexpected CSP violation',violations[:4])\n        results.append({'name':name,'pass':True})")
new_cases=r'''
def policy_probe(route):
    open_page(route)
    assert js("""return document.querySelector('meta[http-equiv=Content-Security-Policy]').content.includes("object-src 'none'")""")
    js("""window.__inlineProbe=false;window.__dataProbe=false;
          let a=document.createElement('script');a.textContent='window.__inlineProbe=true';document.head.append(a);
          let b=document.createElement('script');b.src='data:text/javascript,window.__dataProbe=true';document.head.append(b);""")
    wait.until(lambda _:js('return window.__documentPolicyViolations.length>=2'))
    assert js('return window.__inlineProbe===false && window.__dataProbe===false'),route
    violations=js('return window.__documentPolicyViolations')
    assert all(v['directive'].startswith('script-src') for v in violations),violations
    js('window.__documentPolicyViolations=[]')
    print('CSP_BROWSER_BLOCK',route,json.dumps(violations),flush=True)

def consent_tabs(route):
    open_page(route)
    original=driver.current_window_handle
    try:
        driver.switch_to.new_window('tab')
        second=driver.current_window_handle
        open_page(route)
        click(find('[data-analytics-consent-reset]'))
        wait.until(lambda _:bool(all_('#analytics-consent')))
        driver.switch_to.window(original)
        wait.until(lambda _:bool(all_('#analytics-consent')))
        click(find('#analytics-consent button[data-consent=denied]'))
        wait.until(lambda _:not all_('#analytics-consent'))
        driver.switch_to.window(second)
        wait.until(lambda _:not all_('#analytics-consent'))
        assert not all_('script[src*="googletagmanager"]')
        assert not js('return window.__documentPolicyViolations||[]')
    finally:
        if driver.current_window_handle!=original:driver.close()
        else:
            for h in driver.window_handles:
                if h!=original:driver.switch_to.window(h);driver.close()
        driver.switch_to.window(original)
    assert not all_('script[src*="googletagmanager"]')
    print('CONSENT_BROWSER_TABS',route,'passed',flush=True)

'''
patch(p,'try:\n    routes=[',new_cases+'try:\n    routes=[')
patch(p,"    case('V13.3 no-worker fallback',fallback_lookup)\nfinally:","    case('V13.3 no-worker fallback',fallback_lookup)\n    for route in ('/','/en/','/de/','/id/'):\n        case('V13.6 policy '+route,lambda route=route:policy_probe(route))\n    for route in ('/privacy/','/id/privacy/'):\n        case('V13.6 consent tabs '+route,lambda route=route:consent_tabs(route))\nfinally:")
p='.github/workflows/site-integrity.yml'
patch(p,"      - name: Verify off-main-thread search and article-index parity","      - name: Verify privacy consent synchronization across open tabs\n        run: node tools/analytics_consent_sync_integrity.js\n\n      - name: Verify off-main-thread search and article-index parity")
patch(p,"      - name: Validate actual language dialog against hreflang alternates","      - name: Verify document-level security policy and safe resource origins\n        run: python tools/document_security_integrity.py\n\n      - name: Validate actual language dialog against hreflang alternates")
p='.github/workflows/redesign-parity-review.yml'
patch(p,"|| startsWith(github.head_ref, 'review/v13-5-')","|| startsWith(github.head_ref, 'review/v13-5-') || startsWith(github.head_ref, 'review/v13-6-')")
# The existing regression checks compare the unversioned script URL literally.
# Change only assertions that expect one of the two known analytics loaders.
for p in sorted((ROOT/'tools').rglob('*')):
    if not p.is_file() or p.suffix not in ('.py','.js','.cjs') or p.name in ('document_security_integrity.py','analytics_consent_sync_integrity.js','analytics_event_integrity.js','indonesian_analytics_integrity.cjs'):continue
    # Do not silently rewrite unrelated tests. Detect strict selector use in CI.
    raw=p.read_text(encoding='utf-8')
    for name in ('analytics-ga4-28.js','analytics-indonesia-pilot.js'):
        old='src="/assets/'+name+'"'
        if old in raw:
            print('VERSIONED_ANALYTICS_STRICT_SELECTOR',p.relative_to(ROOT),name,flush=True)
p='HANDOFF.md'
put(p,'# 2026-12-25 — V13.6 document security and cross-tab consent candidate\n\nV13.5 merge '+BASE+' deployed successfully (Pages 51806678689); all five post-merge runs succeeded. Independent audit 51806859441: 307/307 live public routes byte-equal, zero known excerpts or withdrawn Medium links; 16/16 live browser cases passed; all 10 previously probed internal URLs now HTTP 404. V13.6 candidate adds CSP and an explicit referrer policy early in all 307 canonical HTML pages and the custom 404, leaving all text, styles, images, canonical/hreflang and publication facts intact. No inline/eval scripts permitted; local resources and consent-gated GA4 non-ads endpoints explicitly allowed; inline styles remain necessary for existing UI. Ads are not activated and require a new policy review before integration. Sync privacy choices between open tabs using same-origin localStorage events. Add static tests, both consent-loader unit checks and browser negative CSP/cross-tab tests. No production analytics requests made in tests. Meta CSP is not a substitute for HSTS/frame-ancestors/nosniff or host headers. Public Git history remains public. Google reporting authorization and AdSense dashboard remain blocked. See PROJECT_STATE.json; candidate requires new gates.\n\n'+get(p))
p='PROJECT_STATE.json';j=json.loads(get(p));j.update(branch='main',head_sha=BASE,head_sha_semantics='Last independently verified production V13.5; V13.6 candidate is a separate review branch.',status='v13_5_live_verified_v13_6_security_candidate',updated_at='2026-12-25',current_task='Document CSP and consent synchronization; verify with protected release gates.',next_action='Inspect secret-scan summary and run all candidate gates before merge. Reauthorize Google privately and inspect authenticated AdSense reason.')
j['v13_5_checkpoint'].update(status='published_live_verified',merge_sha=BASE,pages_run=51806678689,postdeploy_audit_run=51806859441,public_routes_byte_equal=307,internal_probes_404=10,live_browser_passed=16)
j['last_verified']={'code_sha':BASE,'pr':310,'checks':{'premerge':'6/6 completed successfully','policy':{'status':'success','run':51806602879},'postmerge':{'status':'success','runs':[51806680001,51806679986,51806679989,51806680004,51806678689]},'live_audit':{'status':'success','run':51806859441,'routes':307,'http200':307,'byte_equal':307,'internal_probes_404':10,'browser_passed':16,'browser_total':16}},'evidence':{'browser_release_tests':702,'protected_reading_pages':264,'public_sitemap_urls':307,'public_artifact_files_byte_equal':830,'technical_warnings':22}}
j['v13_6_checkpoint']={'base':BASE,'status':'candidate_pending','scope':'Early CSP and explicit referrer policy on canonical pages plus 404; synchronize cross-tab consent; local and simulated browser tests; no edits to article bodies, original images, CSS, publisher links, SEO metadata, or GA4 configuration.','csp_limitations':['HTML meta policy cannot set frame-ancestors or HSTS, nosniff, Permissions-Policy response headers.','Inline CSS required; GA4 script/collection allowlist is based on non-advertising configuration. Revalidate before new ad integration.'],'secret_scan':'One-time read-only Gitleaks scan of current tree and reachable production history; results pending.'}
put(p,json.dumps(j,ensure_ascii=False,indent=2)+'\n')
verify()
for p in ('tools/analytics_event_integrity.js','tools/indonesian_analytics_integrity.cjs','tools/analytics_consent_sync_integrity.js'):
    subprocess.run(['node',p],check=True)
subprocess.run(['python','-m','py_compile','.github/visual-review/verify_rc2.py','tools/document_security_integrity.py'],check=True)
print('V13_6_GENERATED',json.dumps({'document_policies':len(rows),'analytics_loaders':2,'production_base':BASE}),flush=True)
