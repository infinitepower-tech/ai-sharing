# -*- coding: utf-8 -*-
"""把本文件夹同步到 GitHub（infinitepower-tech/ai-sharing），走 api.github.com，不依赖 git push。"""
import os, sys, json, base64, hashlib, subprocess, urllib.request, urllib.error, datetime
REPO = 'infinitepower-tech/ai-sharing'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
TOKEN = subprocess.run(['gh', 'auth', 'token'], capture_output=True, text=True).stdout.strip()
if not TOKEN: sys.exit('请先在终端运行：gh auth login')
API = f'https://api.github.com/repos/{REPO}'

def call(method, path, body=None, ok404=False):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'Authorization': f'Bearer {TOKEN}', 'Accept': 'application/vnd.github+json', 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r: return json.loads(r.read() or b'null')
    except urllib.error.HTTPError as e:
        if ok404 and e.code in (404, 409): return None
        sys.exit(f'GitHub 返回错误 {e.code}: {e.read()[:300]}')

if not os.path.isdir('.git'):  # 用 ghsync pull 取下来的文件夹没有 .git：建一个只用来读 .gitignore
    subprocess.run(['git', 'init', '-q'])
def _ls(*a):
    return set(subprocess.run(['git', 'ls-files', '-z'] + list(a), capture_output=True).stdout.decode().split('\0'))
# 已跟踪 + 未跟踪，再去掉 .gitignore 里的（即使这个文件夹克隆自私有仓库、私有文件被 git 跟踪，也不会发到公开网页）
files = _ls('-co', '--exclude-standard') - _ls('-ci', '--exclude-standard')
files = sorted(f for f in files if f and os.path.isfile(f))

ref = call('GET', '/git/ref/heads/main', ok404=True)
if not ref:  # empty repository: create a first commit so the git data API works
    call('PUT', '/contents/.nojekyll', {'message': 'init', 'content': ''})
    ref = call('GET', '/git/ref/heads/main')
head = ref['object']['sha']
base = call('GET', f'/git/commits/{head}')['tree']['sha']
remote = {t['path']: t['sha'] for t in call('GET', f'/git/trees/{base}?recursive=1')['tree'] if t['type'] == 'blob'}

tree, changed = [], []
for f in files:
    data = open(f, 'rb').read()
    sha = hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()
    if remote.get(f) != sha:
        sha = call('POST', '/git/blobs', {'content': base64.b64encode(data).decode(), 'encoding': 'base64'})['sha']
        changed.append(f)
    mode = '100755' if os.access(f, os.X_OK) and f.endswith(('.command', '.sh')) else '100644'
    tree.append({'path': f, 'mode': mode, 'type': 'blob', 'sha': sha})
removed = sorted(set(remote) - set(files))
if not changed and not removed:
    print('没有改动，网上已经是最新版。'); sys.exit(0)
new_tree = call('POST', '/git/trees', {'tree': tree})['sha']
msg = '更新 ' + datetime.datetime.now().strftime('%Y-%m-%d %H:%M') + '\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'
commit = call('POST', '/git/commits', {'message': msg, 'tree': new_tree, 'parents': [head]})['sha']
call('PATCH', '/git/refs/heads/main', {'sha': commit})
print(f'✅ 已上传：改动 {len(changed)} 个文件，删除 {len(removed)} 个文件')
for f in changed[:20]: print('   ·', f)
print('约 1 分钟后刷新 https://infinitepower-tech.github.io/ai-sharing/ 即可看到新版')
