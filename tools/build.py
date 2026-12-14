"""Build GitHub site (root shelf + q1..q4) and admin bundle from build/otN."""
import json, os, shutil, sys
W=os.path.expanduser('~/work')
tpl=open(f'{W}/tools/app-template.html').read()
STARTS={'ot1':'','ot2':'','ot3':'','ot4':''}  # 날짜 표시 안 함(목사님 결정). 넣으면 요일 탭 날짜·오늘의 공부 안내가 생김
def meta(i):
    b=json.load(open(f'{W}/build/{i}/{i}.json'))
    return {'title':' '.join(b['title'].split()), 'range':' '.join(b['range'].split())}
def page(books, admin=False, title='말씀 먼저 · 온라인 교재'):
    cfg='/*CONFIG*/const BOOKS='+json.dumps(books,ensure_ascii=False)+';/*END*/'
    s=tpl
    a=s.index('/*CONFIG*/'); b=s.index('/*END*/')+len('/*END*/')
    s=s[:a]+cfg+s[b:]
    s=s.replace('const ADMIN=false;','const ADMIN=%s;'%('true' if admin else 'false'),1)
    s=s.replace('<title>말씀 먼저 · 온라인 교재</title>',f'<title>{title}</title>',1)
    return s
def copybook(i,dst):
    os.makedirs(dst,exist_ok=True)
    shutil.copy(f'{W}/build/{i}/{i}.json',dst)
    shutil.copytree(f'{W}/build/{i}/img',f'{dst}/img',dirs_exist_ok=True)
ids=['ot1','ot2','ot3','ot4']
out=sys.argv[1]; adm=sys.argv[2]
# github
for n,i in enumerate(ids,1):
    d=f'{out}/q{n}'; copybook(i,d)
    bk=dict(id=i,file=f'{i}.json',base='',start=STARTS[i],up='../',**meta(i))
    open(f'{d}/index.html','w').write(page([bk],title=f'말씀 먼저 · {n}분기'))
root=[dict(id=i,file=f'{i}.json',base=f'q{n}/',start=STARTS[i],url=f'q{n}/',**meta(i)) for n,i in enumerate(ids,1)]
open(f'{out}/index.html','w').write(page(root))
# admin: all books in-app
for n,i in enumerate(ids,1): copybook(i,f'{adm}/q{n}')
admb=[dict(id=i,file=f'{i}.json',base=f'q{n}/',start=STARTS[i],up='#',**meta(i)) for n,i in enumerate(ids,1)]
open(f'{adm}/index.html','w').write(page(admb,admin=True,title='말씀 먼저 · 관리자용'))
print('ok')
