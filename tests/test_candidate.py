import unittest
from quality import ROOT
from policy import reasons, number
from audit import audit, load_csv

class CandidateTest(unittest.TestCase):
    def test_quantities(self):
        self.assertEqual(number('两万'),20000)
        self.assertEqual(number('二十二'),22)
        self.assertFalse(reasons('30元','原50元现30元'))
        self.assertFalse(reasons('两人','二人'))
        self.assertFalse(reasons('十人','三元'))
        self.assertTrue(reasons('八次','两次'))

    def test_regression(self):
        with (ROOT/'data/challenge.csv').open(encoding='utf8') as f:
            out = audit(load_csv(f))
        self.assertEqual(out['all']['guard']['fp'],6)
        self.assertEqual(out['all']['candidate']['fn'],0)
        self.assertEqual(out['all']['candidate']['fp'],0)
