"""Build GitHub site (root shelf + q1..q4) and admin bundle from build/otN."""
import json, os, shutil, sys
W=os.path.expanduser('~/work')
tpl=open(f'{W}/tools/app-template.html').read()
STARTS={}  # 날짜 표시 안 함(목사님 결정). 넣으면 요일 탭 날짜·오늘의 공부 안내가 생김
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
SETS=[('구약편','ot','q'),('신약편','nt','nt'),('왕국편','kg','kg'),('비유편','pb','pb')]  # (그룹, bookid 접두, 폴더 접두)
out=sys.argv[1]; adm=sys.argv[2]
root=[];admb=[]
for grp,bp,fp in SETS:
    for n in range(1,5):
        i=f'{bp}{n}'; folder=f'{fp}{n}'
        if not os.path.exists(f'{W}/build/{i}/{i}.json'): continue
        d=f'{out}/{folder}'; copybook(i,d)
        bk=dict(id=i,file=f'{i}.json',base='',start='',up='../',short=f'{grp[:2]} {n}분기',**meta(i))
        open(f'{d}/index.html','w').write(page([bk],title=f'말씀 먼저 · {grp} {n}분기'))
        root.append(dict(id=i,file=f'{i}.json',base=f'{folder}/',start='',url=f'{folder}/',group=grp,no=n,**meta(i)))
        copybook(i,f'{adm}/{folder}')
        admb.append(dict(id=i,file=f'{i}.json',base=f'{folder}/',start='',up='#',group=grp,no=n,short=f'{grp[:2]} {n}분기',**meta(i)))
open(f'{out}/index.html','w').write(page(root))
open(f'{adm}/index.html','w').write(page(admb,admin=True,title='말씀 먼저 · 관리자용'))
print('ok',len(root))
