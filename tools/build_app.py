"""Build the Android app's screens from the web map source.

python3 build_app.py SITE_DIR ASSETS_DIR REPO_DIR BUILD APK_CODE APK_NAME "notes"
 - ASSETS_DIR/app.html  : the map page for the app (also copied to REPO_DIR/app/app.html)
 - ASSETS_DIR/index.html: small loader. It runs a newer downloaded app.html if there is one, else the built-in one
 - ASSETS_DIR/data.js   : built-in data, manifest and APK version
 - REPO_DIR/app/app.json: what the app checks to find new screens and new APKs
"""
import sys, json, os
S, A, REPO, BUILD, CODE, NAME, NOTES = sys.argv[1:8]
BUILD, CODE = int(BUILD), int(CODE)
RAW = 'https://raw.githubusercontent.com/vadoiski/votemap-data/main/app/'
h = open(os.path.join(S, 'index.html')).read()
for a, b in [('https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js', 'd3.min.js'),
             ('https://cdn.jsdelivr.net/npm/topojson-client@3.1.0/dist/topojson-client.min.js', 'topojson-client.min.js'),
             ('const APP_BUILD=1;//BUILD', 'const APP_BUILD=%d;//BUILD' % BUILD)]:
    assert h.count(a) == 1, a; h = h.replace(a, b)
i = h.index('<script src="d3.min.js"'); h = h[:i] + '<script src="data.js"></script>' + h[i:]
open(os.path.join(A, 'app.html'), 'w').write(h)
open(os.path.join(REPO, 'app', 'app.html'), 'w').write(h)
loader = '''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><script>
(function(){var B=%d,h=null;try{var s=localStorage,c=s.getItem('apphtml'),b=+s.getItem('appbuild')||0;
if(c&&b>B){if(s.getItem('appboot')==='pending'){s.setItem('appbad',String(b));s.removeItem('apphtml');s.removeItem('appbuild');s.removeItem('appboot')}else{s.setItem('appboot','pending');h=c}}}catch(e){}
if(!h){try{var x=new XMLHttpRequest();x.open('GET','app.html',false);x.send();h=x.responseText}catch(e){}}
if(h)document.write(h);else location.href='app.html'})()</script>
''' % BUILD
open(os.path.join(A, 'index.html'), 'w').write(loader)
D = {}
for n in ['counties-albers-10m.json', 'reg.json', 'cities.json', 'pres.json', 'race.json', 'hunt.json', 'nfa.json', 'nics.json', 'ov.json', 'life.json']:
    D[n] = json.load(open(os.path.join(S, n)))
D['zips.txt'] = open(os.path.join(S, 'zips.txt')).read()
man = json.load(open(os.path.join(S, 'manifest.json')))
open(os.path.join(A, 'data.js'), 'w').write('window.__APP=true;window.__APK=%d;window.__APKNAME=%s;window.__DATAMAN=%s;window.__DATA=%s;' % (
    CODE, json.dumps(NAME), json.dumps(man, separators=(',', ':')), json.dumps(D, separators=(',', ':'))))
info = {'build': BUILD, 'notes': NOTES, 'minApk': 23,
        'apk': {'code': CODE, 'name': NAME, 'url': RAW + 'VoterMap.apk', 'notes': NOTES}}
json.dump(info, open(os.path.join(REPO, 'app', 'app.json'), 'w'), indent=1)
print('built screens', BUILD, 'apk', CODE, NAME)
