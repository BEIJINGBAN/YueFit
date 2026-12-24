import urllib.request as u,urllib.error, json,tempfile,subprocess,time,pathlib,http.cookiejar
url='http://127.0.0.1:18787'
client=u.build_opener(u.ProxyHandler({}),u.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def api(path,data=None,status=200,verb=None):
 req=u.Request(url+path,json.dumps(data).encode() if data is not None else None, {'X-YueFit':'1','Content-Type':'application/json'},method=verb)
 try:res=client.open(req,timeout=4)
 except urllib.error.HTTPError as e:res=e
 body=res.read()
 assert res.code==status,(path,res.code,body[:100])
 return json.loads(body) if path.startswith('/api') and status==200 else body
def start():
 p=subprocess.Popen([str(pathlib.Path('yuefit').resolve()),'-listen',url[7:]],cwd=folder)
 for i in range(40):
  time.sleep(.1)
  if p.poll()!=None: raise Exception('startup')
  try:api('/');return p
  except urllib.error.URLError:pass
 raise Exception('timeout')
with tempfile.TemporaryDirectory() as folder:
 p=start()
 try:
  html=api('/')
  assert b'admin123' not in html and b'YueFit04' not in html
  for path in ['/manifest.webmanifest','/icon-180.png','/icon-192.png','/icon-512.png','/sw.js']:api(path)
  api('/data/auth.json',status=404)
  path='/api/plan'
  a=api(path);assert sum(len(t['rows']) for t in a['plans'])==26
  api(path,a,401,'PUT')
  api('/api/admin/login',dict(user='admin',password='invalid'),401)
  api('/api/admin/login',dict(user='admin',password='admin123'))
  api(path,dict(a,kind=6),400,'PUT')
  b=api(path,dict(a,kind=2),200,'PUT')
  assert b['version']==2 and b['kind']==2
  api(path,a,409,'PUT')
  api('/api/admin/logout',{})
  api(path,b,401,'PUT')
  p.terminate();p.wait();p=start()
  assert api(path)==b
  print('OK',len(html),len(api('/sw.js')))
 finally:p.terminate();p.wait()
