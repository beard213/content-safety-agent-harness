import unittest
from io import StringIO
import json
from audit import load_csv, audit, feedback
from prompt_eval import evaluate, batched
from review import review

class OpsTest(unittest.TestCase):
    def test_overlap(self):
        for text in ['1,博物馆全年免费,博物馆全年免费开放,0,x',
                     '1,t,b,0,x\n2,t,b,1,y', '1,t,b,2,x']:
            with self.assertRaises(ValueError):
                list(load_csv(StringIO('id,title,body,label,group\n'+text)))

    def test_triage(self):
        rows = [dict(id='a',title='十趟',body='两趟',decision='不支持'),
                dict(id='b',decision='待核')]
        result = audit(feedback(rows))
        self.assertEqual(result['n'],1)
        self.assertEqual(result['errors'][0]['cluster'],'数量')
        self.assertEqual(result['all']['guard']['tp'],1)
        self.assertNotIn('十趟',str(result))

    def test_prompt_compare(self):
        def fake(messages):
            data=json.loads(messages[1]['content'])
            self.assertEqual(set(data)-{'规则'},{'标题','正文'})
            if len(messages)==2:
                return 'broken'
            return json.dumps(dict(title_quote='十趟',body_quote='两趟',reason='不同',verdict='不支持'))
        stats=evaluate(fake,[('test','a','十趟','两趟',1)])
        self.assertEqual(stats['repair']['correct'],1)
        self.assertEqual(stats['repair']['first_valid'],0)
        self.assertEqual(stats['zero']['valid'],0)
        batches = []
        def batch(messages):
            batches.append(len(messages))
            return [fake(m) for m in messages]
        self.assertEqual(batched(batch,[('test','a','十趟','两趟',1)]),stats)
        self.assertEqual(batches,[3,1])

    def test_unavailable(self):
        def fail(_):
            raise TimeoutError('private')
        out=review('十趟','两趟',[0]*6,.9,fail)
        self.assertEqual(out['route'],'人工复核')
        self.assertNotIn('private',str(out))
