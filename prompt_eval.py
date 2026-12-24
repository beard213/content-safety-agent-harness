"""Greedy local evaluation on synthetic pairs. Never sends data over the network."""
import json, sys
from quality import samples, inspect, PROMPTS
from review import check

def evaluate(generate, rows):
    variants = {}
    for mode in ['zero','few','rag','repair']:
        valid = correct = calls = first = 0
        results = []
        for split, key, title, body, label in rows:
            if split != 'test':
                continue
            prompt = PROMPTS[1]
            if mode == 'zero':
                prompt = prompt[:prompt.index('例：')] + '\n' + prompt[prompt.index('只输出'):]
            data = dict(标题=title,正文=body)
            if mode in ('rag','repair'):
                data['规则'] = inspect(title,body,[0]*6)['rules']
            messages = [dict(role='system',content=prompt),
                        dict(role='user',content=json.dumps(data,ensure_ascii=False))]
            answer = None
            for attempt in range(2 if mode=='repair' else 1):
                raw = generate(messages)
                calls += 1
                try:
                    obj = json.loads(raw)
                    error = check(obj,title,body)
                except ValueError:
                    error = '非 JSON'
                if not error:
                    answer = obj['verdict']
                    first += int(attempt==0)
                    valid += 1
                    break
                messages.extend([dict(role='assistant',content=raw),
                                 dict(role='user',content=error+'。请修正并只返回完整 JSON。')])
            correct += int(answer == ('支持','不支持')[label])
            results.append(dict(id=key,answer=answer,error=error))
        variants[mode] = dict(n=len(results),calls=calls,first_valid=first,valid=valid,
                              correct=correct,results=results)
    return variants

def local(path):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    torch.set_num_threads(4)
    tok = AutoTokenizer.from_pretrained(path,local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(path,local_files_only=True,
                                                use_safetensors=True).eval()
    tok.padding_side = 'left'
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    def generate_batch(batch):
        texts = [tok.apply_chat_template(m,add_generation_prompt=True,tokenize=False) for m in batch]
        inputs = tok(texts, padding=True, return_tensors='pt', add_special_tokens=False)
        with torch.inference_mode():
            out = model.generate(**inputs,max_new_tokens=128,do_sample=False,
                                 top_k=None,top_p=None,temperature=None)
        return tok.batch_decode(out[:,inputs.input_ids.size(1):],skip_special_tokens=True)
    return generate_batch

def batched(generate_batch, rows):
    # Evaluate all first turns together, then only failed repairs. Identical RAG
    # first turns share a response so the repair comparison is paired.
    cache = {}
    for turn in (2,4):
        pending = {}
        def replay(messages):
            key = json.dumps(messages,ensure_ascii=False)
            if key not in cache and len(messages)==turn:
                pending[key] = messages.copy()
            return cache.get(key,'')
        evaluate(replay,rows)
        keys = list(pending)
        for i in range(0,len(keys),5):
            group = keys[i:i+5]
            outputs = generate_batch([pending[k] for k in group])
            cache.update(zip(group,outputs,strict=True))
    return evaluate(lambda m:cache[json.dumps(m,ensure_ascii=False)], rows)

if __name__=='__main__':
    print(json.dumps(batched(local(sys.argv[1]),list(samples())),indent=2))
