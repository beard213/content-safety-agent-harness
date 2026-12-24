"""Run a bounded, read-only review on one title/body pair."""
import argparse, os, json, urllib.request
from policy import reasons
from quality import PROMPTS, inspect, experiment

def check(a,t,b):
    if not isinstance(a,dict) or a.get('verdict') not in ('支持','不支持','待核'):
        return 'verdict 缺失或无效'
    for key,src in [('title_quote',t),('body_quote',b),('reason',None)]:
        v=a.get(key)
        if not isinstance(v,str) or not v.strip() or (src is not None and v not in src):
            return key+' 缺失或未逐字引用'
    return ''

def complete(messages):
    url=os.environ['QUALITY_CHAT_URL']
    if not url.startswith('https://'):
        raise ValueError('HTTPS required')
    req=urllib.request.Request(url,data=json.dumps(dict(model=os.environ['QUALITY_MODEL'],
        messages=messages,temperature=0,max_tokens=400)).encode(),
        headers={'Content-Type':'application/json','Authorization':'Bearer '+os.environ['QUALITY_KEY']})
    with urllib.request.urlopen(req,timeout=20) as f:
        return json.load(f)['choices'][0]['message']['content']

def review(t,b,w,cut,call=None,version=2,candidate=False):
    if not t.strip() or not b.strip():
        return dict(route='人工补充材料')
    r=inspect(t,b,w)
    messages=[dict(role='system',content=PROMPTS[version-1]),
              dict(role='user',content=json.dumps(dict(标题=t,正文=b,参考规则=r['rules']),ensure_ascii=False))]
    out=dict(features=r,trace=['检索规则','模型打分'],route='未命中')
    flags = reasons(t,b) if candidate else (['数量冲突'] if r['num'] else [])
    out['flags'] = flags
    if not flags and r['p']<cut:
        return out
    out.update(route='人工复核',messages=messages)
    if call is None:
        return out
    for i in range(2):
        try:
            raw=call(messages)
        except (OSError,KeyError,ValueError,TypeError,IndexError) as e:
            out['trace'].append('调用失败 '+type(e).__name__)
            break
        try:
            a=json.loads(raw)
            error=check(a,t,b)
        except (ValueError,TypeError):
            error='非 JSON'
        out['trace'].append(error or '引用校验通过')
        if not error:
            out['suggestion']=a
            break
        if not i:
            messages.append(dict(role='user',content=error+'。重新输出完整 JSON，引用必须来自对应原文。'))
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('title')
    p.add_argument('body')
    p.add_argument('--online',action='store_true')
    p.add_argument('--candidate',action='store_true')
    p.add_argument('--version',type=int,choices=[1,2],default=2)
    args=p.parse_args()
    e=experiment()
    print(json.dumps(review(args.title,args.body,e['weights'],e['cut'],
        complete if args.online else None,args.version,args.candidate),ensure_ascii=False,indent=2))
