"""Feedback triage and private, grouped regression testing. No raw texts in output."""
import argparse, csv, json, re
from collections import Counter
from policy import reasons
from quality import experiment, inspect, metrics, samples, BROAD, LIMIT

def normalize(x):
    return re.sub(r'\s+', '', x).casefold()

def load_csv(f):
    seen = {(normalize(t), normalize(b)) for _,_,t,b,_ in samples()}
    ids = set()
    for i, row in enumerate(csv.DictReader(f), 2):
        if not all((row.get(k) or '').strip() for k in ('id','title','body','label','group')):
            raise ValueError(f'row {i}: missing fields')
        pair = normalize(row['title']),normalize(row['body'])
        if pair in seen or row['id'] in ids:
            raise ValueError(f'row {i}: duplicate or demo overlap')
        if row['label'] not in ('0','1'):
            raise ValueError(f'row {i}: label must be 0 or 1')
        ids.add(row['id'])
        seen.add(pair)
        yield (row['group'],row['title'],row['body'],int(row['label']))

def feedback(records):
    seen = set()
    for r in records:
        if r['id'] in seen or r['decision'] not in ('支持','不支持','待核'):
            raise ValueError('duplicate or unknown decision')
        seen.add(r['id'])
        if r['decision']!='待核':
            yield ('模拟复核',r['title'],r['body'],int(r['decision']=='不支持'))

SUGGEST = {
    '数量':'补充同单位数量对照，同时抽查日期和范围表达造成的误报。',
    '范围':'增加限制条件与完整公告的同标题对照样本。',
    '其他':'人工归纳新模式，双人仲裁后新增回归用例。'}

def audit(rows):
    e = experiment()
    counts = Counter()
    cases = []
    for group,t,b,y in rows:
        r = inspect(t,b,e['weights'])
        hit = r['p']>=e['cut']
        cases.append(dict(group=group,y=y,hit=hit,guard=bool(hit or r['num']),
                          candidate=bool(hit or reasons(t,b))))
        if hit != y:
            reason = '数量' if r['num'] else '范围' if re.search(BROAD,t) or re.search(LIMIT,b) else '其他'
            counts[('漏报' if y else '误报', reason)] += 1
    if not cases:
        raise ValueError('no adjudicated rows')
    def score(group):
        return {k:metrics(group, lambda r:r[k]) for k in ('hit','guard','candidate')}
    return dict(n=len(cases),all=score(cases),
                groups={g:score([r for r in cases if r['group']==g]) for g in sorted({r['group'] for r in cases})},
                errors=[dict(kind=k,cluster=c,count=n,proposal=SUGGEST[c]) for (k,c),n in counts.most_common()])

if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('file',nargs='?')
    args = parser.parse_args()
    if args.file:
        with open(args.file, encoding='utf-8-sig',newline='') as f:
            result = audit(feedback(json.load(f)) if args.file.endswith('.json') else load_csv(f))
    else:
        result = audit(('demo',t,b,y) for s,_,t,b,y in samples() if s=='test')
    print(json.dumps(result,ensure_ascii=False,indent=2))
