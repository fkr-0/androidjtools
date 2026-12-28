import hashlib,json,os,subprocess,sys,xml.etree.ElementTree as ET,zipfile
from pathlib import Path
root=Path.cwd(); evidence=root/'.rel3-evidence'; sdk=Path('/opt/android-sdk'); analyzer=sdk/'cmdline-tools/latest/bin/apkanalyzer'; build_tools=sdk/'build-tools/34.0.0'; signer=build_tools/'apksigner'; aapt=build_tools/'aapt'; align=build_tools/'zipalign'
os.environ.update(JAVA_HOME='/usr/lib/jvm/java-17-openjdk',ANDROID_HOME=str(sdk),ANDROID_SDK_ROOT=str(sdk)); os.environ['PATH']=os.environ['JAVA_HOME']+'/bin:'+str(build_tools)+':'+os.environ['PATH']; os.environ.pop('ANDROID_RELEASE_CERT_SHA256',None)
A='{http://schemas.android.com/apk/res/android}'
abi_expected={'arm64-v8a','armeabi-v7a','x86','x86_64'}
receipt=evidence/'apk-evidence.json'
results=json.loads(receipt.read_text()) if receipt.is_file() else {}
variants=sys.argv[1:] or ['debug','release']
def run(args, logfile):
 p=subprocess.run([str(x) for x in args],capture_output=True,text=True); (evidence/logfile).write_text(p.stdout+p.stderr); p.check_returncode(); return p.stdout
for variant in variants:
 try:
  apk=root/f'app/build/outputs/apk/{variant}/app-{variant}.apk'; assert apk.is_file(),apk
  xml=run([analyzer,'manifest','print',apk],f'{variant}-manifest.xml'); m=ET.fromstring(xml); app=m.find('application'); sdk_node=m.find('uses-sdk'); assert app is not None and sdk_node is not None
  debuggable=run([analyzer,'manifest','debuggable',apk],f'{variant}-debuggable.log').strip()
  actual={'package':m.get('package'),'version_code':m.get(A+'versionCode'),'version_name':m.get(A+'versionName'),'min_sdk':sdk_node.get(A+'minSdkVersion'),'target_sdk':sdk_node.get(A+'targetSdkVersion'),'debuggable':debuggable}
  expected={'package':'dev.androidjtools'+('.debug' if variant=='debug' else ''),'version_code':'7','version_name':'0.2.0-rc.3'+('-debug' if variant=='debug' else ''),'min_sdk':'28','target_sdk':'35','debuggable':str(variant=='debug').lower()}
  assert actual==expected,(actual,expected)
  activities=app.findall('activity'); launchers=[]
  for activity in activities:
   for f in activity.findall('intent-filter'):
    if 'android.intent.action.MAIN' in {x.get(A+'name') for x in f.findall('action')} and 'android.intent.category.LAUNCHER' in {x.get(A+'name') for x in f.findall('category')}: launchers.append(activity.get(A+'name'))
  assert launchers==['dev.androidjtools.shell.AndroidDjToolsActivity'],launchers
  if variant=='release':
   assert 'dev.androidjtools.debug.DebugHarnessActivity' not in {x.get(A+'name') for x in activities}
   run([sys.executable,'scripts/check_manifest_hardening.py',evidence/'release-manifest.xml'],'release-hardening.log')
  with zipfile.ZipFile(apk) as z:
   assert z.testzip() is None,'ZIP CRC failure'; libs=sorted(n for n in z.namelist() if n.startswith('lib/') and n.endswith('.so')); abis={n.split('/')[1] for n in libs}; assert abis==abi_expected,abis
  run([aapt,'dump','badging',apk],f'{variant}-badging.log')
  run([align,'-c','-p','4',apk],f'{variant}-zipalign.log')
  run([signer,'verify','--print-certs','-v',apk],f'{variant}-apksigner.log')
  signature=json.loads(run([sys.executable,'scripts/verify_release_signature.py',apk,'--allow-debug'],f'{variant}-signature.json')); assert signature['debug'] is True,signature
  with apk.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
  results[variant]={'status':'pass','path':str(apk),'bytes':apk.stat().st_size,'sha256':digest,**actual,'abis':sorted(abis),'native_libraries':libs,'launcher':launchers[0],'zip_crc':'pass','zipalign':'pass','signature':signature,'official':False}
 except Exception as exc:
  results[variant]={'status':'fail','error':repr(exc)}
(evidence/'apk-evidence.json').write_text(json.dumps(results,indent=2)+'\n');print(json.dumps(results,indent=2));sys.exit(0 if all(x['status']=='pass' for x in results.values()) else 1)
