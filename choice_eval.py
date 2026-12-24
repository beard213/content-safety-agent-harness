"""Forced A/B diagnostic. Keep both orders to measure position bias."""
import sys, json
from quality import samples, metrics

def score(path):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    torch.set_num_threads(4)
    tok = AutoTokenizer.from_pretrained(path,local_files_only=True,padding_side='left')
    model = AutoModelForCausalLM.from_pretrained(path,local_files_only=True,
                                                use_safetensors=True).eval()
    choices = [tok.encode(x,add_special_tokens=False) for x in ('A','B')]
    assert all(len(x)==1 for x in choices)
    data = [r for r in samples() if r[0]=='test']
    def predict(option):
        prompts = []
        for _,_,t,b,_ in data:
            msg = '判断正文是否支持标题。若标题夸大或省略关键限制则不支持。只回答 A 或 B。\n'+option+'\n标题：'+t+'\n正文：'+b
            prompts.append(tok.apply_chat_template([dict(role='user',content=msg)],
                                                  add_generation_prompt=True,tokenize=False))
        gaps = []
        with torch.inference_mode():
            for i in range(0,len(prompts),5):
                inputs = tok(prompts[i:i+5],return_tensors='pt',padding=True,add_special_tokens=False)
                logits = model(**inputs,logits_to_keep=1).logits[:,-1,:]
                gaps.extend((logits[:,choices[1][0]]-logits[:,choices[0][0]]).tolist())
        return gaps
    normal = predict('A. 支持\nB. 不支持')
    reverse = predict('A. 不支持\nB. 支持')
    rows = []
    for (_,key,t,b,y),a,r in zip(data,normal,reverse):
        rows.append(dict(id=key,y=y,title_quote=t,body_quote=b,normal=a>0,reverse=r<0,
                         combined=a>r,margin=round((a-r)/2,5)))
    return dict(scores={k:metrics(rows,lambda x:x[k]) for k in ('normal','reverse','combined')},
                disagreements=sum(x['normal']!=x['reverse'] for x in rows),results=rows)

if __name__=='__main__':
    print(json.dumps(score(sys.argv[1]),ensure_ascii=False,indent=2))
