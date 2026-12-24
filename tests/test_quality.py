import unittest,json
from quality import samples,train,experiment,inspect
from review import review
class Quality(unittest.TestCase):
    def test_split(self):
        rows=list(samples())
        self.assertEqual(len({k[:-1] for _,k,*_ in rows}),16)
        self.assertEqual(len({(s,k[:-1]) for s,k,*_ in rows}),16)
        self.assertEqual(train(rows),train([r for r in rows if r[0]=='train']))
    def test_metrics(self):
        e=experiment()
        self.assertEqual((e['baseline']['fp'],e['model']['fp'],e['model']['fn']),(4,0,1))
        self.assertNotIn('y',inspect('题','文',e['weights']))
    def test_repair(self):
        a=dict(verdict='不支持',title_quote='十趟',body_quote='两趟',reason='数量不同')
        seq=iter([json.dumps(dict(a,body_quote='三趟')),json.dumps(a)])
        r=review('十趟','两趟',[0]*6,.9,lambda _:next(seq))
        self.assertEqual(r['suggestion'],a)
        self.assertEqual(len(r['trace']),4)
    def test_stop(self):
        r=review('十趟','两趟',[0]*6,.9,lambda _:'bad')
        self.assertEqual(len(r['trace']),4)
        self.assertNotIn('suggestion',r)
        self.assertEqual(r['route'],'人工复核')
    def test_skip(self):
        self.assertEqual(review('标题','正文',[0]*6,.9,lambda _:self.fail())['route'],'未命中')
        self.assertEqual(review('','正文',[0]*6,.9)['route'],'人工补充材料')
