"""docx(말씀 먼저 분기 책자) -> book.json + images"""
import sys, json, re, os, html
import docx
from docx.table import Table
from docx.text.paragraph import Paragraph
from PIL import Image
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
A='{http://schemas.openxmlformats.org/drawingml/2006/main}'

src, outdir, bookid = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(os.path.join(outdir,'img'), exist_ok=True)
d=docx.Document(src)
rels={k:v for k,v in d.part.rels.items()}

def esc(s): return html.escape(s, quote=False)
def runs_html(p):
    out=[]
    for r in p.runs:
        t=r.text
        if not t: continue
        t=esc(t)
        out.append(f'<b>{t}</b>' if r.bold else t)
    s=''.join(out).replace('</b><b>','')
    return s.strip()
def size(p):
    for r in p.runs:
        if r.text.strip() and r.font.size: return r.font.size.pt
    return None
def bold(p):
    rs=[r for r in p.runs if r.text.strip()]
    return bool(rs) and all(r.bold for r in rs)

imgcount=[0]
def image(p):
    blips=p._p.findall('.//'+A+'blip')
    res=[]
    for b in blips:
        rid=b.get(R+'embed'); part=rels[rid].target_part
        imgcount[0]+=1
        name=f'{bookid}-{imgcount[0]:02d}.webp'
        from io import BytesIO
        im=Image.open(BytesIO(part.blob)).convert('RGB')
        if im.width>1400: im=im.resize((1400,round(im.height*1400/im.width)), Image.LANCZOS)
        im.save(os.path.join(outdir,'img',name),'WEBP',quality=82)
        res.append(name)
    return res

DAYS={'일요일':'일','월요일':'월','화요일':'화','수요일':'수','목요일':'목','금요일':'금','안식일':'안식일'}
QTAG=re.compile(r'^\[(관찰|해석|적용|묵상|나눔|토의|기도)\]\s*')

class Ctx:
    def __init__(s,prefix): s.prefix=prefix; s.n=0
    def id(s): s.n+=1; return f'{s.prefix}-{s.n}'

def cell_lines(cell):
    return [p for p in cell.paragraphs]

def conv_box(t, ctx):
    cell=t.rows[0].cells[0]
    ps=[p for p in cell.paragraphs if p.text.strip()]
    if not ps: return None
    first=ps[0].text.strip()
    if first.startswith('기억절'):
        ref=first.replace('기억절','',1).strip()
        return {'t':'mem','ref':ref,'x':' '.join(p.text.strip() for p in ps[1:])}
    if first.startswith('☐'):
        return {'t':'verse','id':ctx.id(),'ref':first.lstrip('☐ ').strip(),'x':'<br>'.join(runs_html(p) for p in ps[1:])}
    lines=[]
    for p in ps[1:]:
        tx=p.text.strip()
        if tx.startswith('☐'):
            lines.append({'chk':ctx.id(),'x':esc(tx.lstrip('☐ ').strip())})
        elif re.search(r'_{4,}',tx):
            lines.append({'fill':fill_parts(tx,ctx)})
        else:
            lines.append({'x':runs_html(p)})
    if len(ps)==1 and first.startswith('오늘의 통독') and '☐' in first:
        return {'t':'read','id':ctx.id(),'x':esc(first.split('☐',1)[-1].strip())}
    if len(ps)==1:
        return {'t':'box','title':'','lines':[{'x':runs_html(ps[0])}]}
    return {'t':'box','title':esc(first),'lines':lines}

def fill_parts(tx, ctx):
    parts=re.split(r'_{3,}',tx)
    out=[]
    for i,seg in enumerate(parts):
        if seg.strip(): out.append({'x':esc(seg.strip())})
        if i<len(parts)-1: out.append({'inp':ctx.id()})
    return out

def conv_table(t, ctx):
    rows=[]
    for r in t.rows:
        row=[];seen=set()
        for c in r.cells:
            if id(c._tc) in seen: continue
            seen.add(id(c._tc))
            tx=c.text.strip()
            if not tx or re.fullmatch(r'[\s/]+',c.text):
                row.append({'inp':ctx.id()})
            elif tx.startswith('☐'):
                row.append({'chk':ctx.id(),'x':esc(tx.lstrip('☐ '))})
            else:
                row.append({'x':'<br>'.join(runs_html(p) for p in c.paragraphs if p.text.strip())})
        rows.append(row)
    return {'t':'table','rows':rows}

def blocks_from(elems, ctx):
    out=[]; blanks=0
    def flush_blank():
        nonlocal blanks
        if blanks>=2 and out and out[-1]['t'] in ('p','opt') :
            out.append({'t':'write','id':ctx.id()})
        blanks=0
    for kind,el in elems:
        if kind=='p':
            p=el; tx=p.text.strip()
            if 'graphic' in p._p.xml and not tx:
                flush_blank()
                for n in image(p): out.append({'t':'img','src':'img/'+n})
                continue
            if not tx: blanks+=1; continue
            flush_blank()
            sz=size(p) or 10; b=bold(p)
            m=QTAG.match(tx)
            if tx.startswith('오늘의 통독') and '☐' in tx:
                out.append({'t':'read','id':ctx.id(),'x':esc(tx.split('☐',1)[-1].strip())})
            elif m:
                out.append({'t':'q','id':ctx.id(),'tag':m.group(1),'x':esc(QTAG.sub('',tx))})
            elif tx.startswith('☐'):
                out.append({'t':'opt','id':ctx.id(),'x':esc(tx.lstrip('☐ ').strip())})
            elif re.search(r'_{4,}',tx):
                out.append({'t':'fill','parts':fill_parts(tx,ctx)})
            elif b and sz>=14:
                out.append({'t':'h','l':2,'x':esc(tx)})
            elif b and sz>=10.5:
                out.append({'t':'h','l':3,'x':esc(tx)})
            elif p.style.name.startswith('List'):
                out.append({'t':'li','x':runs_html(p)})
            else:
                out.append({'t':'p','x':runs_html(p),'small':sz<9})
        else:
            flush_blank()
            t=el
            if len(t.rows)==1 and len(t.columns)==1:
                b=conv_box(t,ctx)
                if b: out.append(b)
            else:
                out.append(conv_table(t,ctx))
    flush_blank()
    return out

body=list(d.element.body.iterchildren())
items=[]
for el in body:
    tag=el.tag.split('}')[1]
    if tag=='p': items.append(('p',Paragraph(el,d)))
    elif tag=='tbl': items.append(('t',Table(el,d)))

def ptext(it): return it[1].text.strip() if it[0]=='p' else None
# find lesson starts: '말씀 먼저' sz>=20 followed within 3 by '제N과'
starts=[]
for i,it in enumerate(items):
    if it[0]=='p' and ptext(it)=='말씀 먼저' and (size(it[1]) or 0)>=20:
        for j in range(i+1,i+5):
            m=re.fullmatch(r'제\s*(\d+)\s*과',ptext(items[j]) or '')
            if m: starts.append((i,j,int(m.group(1)))); break

# book meta from cover
if items[1][0]=='t':
    cover=items[1][1].rows[0].cells[0].text.split('\n')
    after=[ptext(it) for it in items[2:12] if it[0]=='p' and ptext(it)]
    book={'id':bookid,'series':'말씀 먼저','kicker':cover[0].strip(),'title':cover[2].strip() if len(cover)>2 else '','range':after[0],
      'motto':{'x':after[1],'ref':after[2]}}
else:  # 신약편 표지: 문단형
    cp=[ptext(it) for it in items[:12] if it[0]=='p' and ptext(it)]
    # ['말씀 먼저','신약편 · …','MY BIBLE FIRST …','1분기','오심 — …','제1과 ~ 제13과','민락교회 소그룹']
    book={'id':bookid,'series':'말씀 먼저 · '+cp[1].split('·')[0].strip(),'kicker':cp[2],'title':f'{cp[3]}  {cp[4]}','range':cp[5]+'  ·  '+cp[1],'motto':None}

# intro: from '들어가며' to '차례'
def find(txt, start=0):
    for k in range(start,len(items)):
        if ptext(items[k])==txt: return k
    return None
a=find('들어가며');a=a if a is not None else find('이 책을 사용하는 법'); b=find('차례')
lens_i=next(k for k in range(len(items)) if re.match(r'^(\d분기 )?(대쟁투|비유) 렌즈( —|$)',ptext(items[k]) or '') and (size(items[k][1]) or 0)>=14)
ictx=Ctx(f'{bookid}-intro')
intro=[x for x in blocks_from(items[a:b],ictx)+blocks_from(items[lens_i:starts[0][0]],ictx) if x['t']!='write']
book['intro']=intro

lessons=[]
for k,(i,j,n) in enumerate(starts):
    end=starts[k+1][0] if k+1<len(starts) else len(items)
    seg=items[j+1:end]
    title=ptext(seg[0]); seg=seg[1:]
    sub=None
    if seg and seg[0][0]=='p' and ptext(seg[0]) and not bold(seg[0][1]) and (size(seg[0][1]) or 0)>=10.5 and len(ptext(seg[0]))<40 and not ptext(seg[0]).startswith('모임일'):
        sub=ptext(seg[0]); seg=seg[1:]
    ctx=Ctx(f'{bookid}-L{n}')
    # split by day tables
    parts=[('개요',None,[])]
    for it in seg:
        if it[0]=='t' and len(it[1].rows)==1 and len(it[1].columns)==3:
            cells=[c.text.strip() for c in it[1].rows[0].cells]
            if cells[0] in DAYS:
                parts.append((cells[0],cells,[])); continue
        parts[-1][2].append(it)
    L={'n':n,'title':title,'sub':sub,'days':[]}
    for name,cells,its in parts:
        bl=blocks_from(its,ctx)
        if name=='개요':
            mem=next((x for x in bl if x['t']=='mem'),None)
            L['mem']=mem
            bl=[x for x in bl if x['t']!='mem']
            L['days'].append({'key':'개요','label':'한눈에','theme':'이번 주 한눈에','kind':'','blocks':bl})
        else:
            L['days'].append({'key':DAYS[name],'label':name,'theme':cells[1],'kind':cells[2],'blocks':bl})
    lessons.append(L)
book['lessons']=lessons
json.dump(book,open(os.path.join(outdir,f'{bookid}.json'),'w'),ensure_ascii=False,separators=(',',':'))
print('lessons',len(lessons),[ (L['n'],L['title'],len(L['days'])) for L in lessons])
from collections import Counter
c=Counter(b['t'] for L in lessons for dd in L['days'] for b in dd['blocks']); print(c)
