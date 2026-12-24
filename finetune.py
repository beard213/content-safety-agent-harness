"""Optional CPU training. Supply a trusted local UER model directory."""
import sys, json
import torch
from transformers import BertTokenizerFast, BertForSequenceClassification
from quality import samples, metrics

def run(path):
    torch.manual_seed(42)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    tokenizer = BertTokenizerFast.from_pretrained(path, local_files_only=True)
    model = BertForSequenceClassification.from_pretrained(path, local_files_only=True,
                                                          weights_only=True)
    rows = list(samples())

    def batch(split):
        group = [r for r in rows if r[0] == split]
        inputs = tokenizer([r[2] for r in group], [r[3] for r in group],
                           padding=True, truncation=True, max_length=96, return_tensors='pt')
        return inputs, torch.tensor([r[4] for r in group])

    train, labels = batch('train')
    dev, dev_y = batch('dev')
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.0002)
    best = float('inf')
    losses = []
    for epoch in range(20):
        model.train()
        for idx in torch.randperm(len(labels)).split(6):
            optimizer.zero_grad()
            loss = model(**{k:v[idx] for k,v in train.items()}, labels=labels[idx]).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.)
            optimizer.step()
        model.eval()
        with torch.no_grad():
            score = model(**dev, labels=dev_y).loss.item()
        losses.append(round(score, 5))
        if score < best:
            best, chosen = score, epoch+1
            state = {k:v.clone() for k,v in model.state_dict().items()}
    model.load_state_dict(state)
    with torch.no_grad():
        dev_scores = model(**dev).logits.softmax(1)[:,1].tolist()
    def cost(cut):
        errors = sum((3 if y else 1) for p,y in zip(dev_scores,dev_y.tolist())
                     if (p>=cut)!=bool(y))
        return errors,abs(cut-.5)
    threshold = min([i/20 for i in range(1,20)],key=cost)
    test, test_y = batch('test')
    with torch.no_grad():
        prob = model(**test).logits.softmax(1)[:,1].tolist()
    results = [dict(y=y,p=p) for y,p in zip(test_y.tolist(),prob)]
    print(json.dumps(dict(seed=42, best_epoch=chosen, dev_loss=losses,
                          threshold=0.5, test=metrics(results,lambda r:r['p']>=.5),
                          dev_threshold=threshold, dev_probabilities=dev_scores,
                          adjusted_test=metrics(results,lambda r:r['p']>=threshold),
                          probabilities=prob),indent=2))

if __name__=='__main__':
    run(sys.argv[1])
