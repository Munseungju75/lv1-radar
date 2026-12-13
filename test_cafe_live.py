import unittest, json, io, os
from unittest.mock import patch
import cafe_live as c
class TestCafe(unittest.TestCase):
    def test_order_duplicates(self):
        a=dict(title='A',link='https://cafe.naver.com/a/1',description='설명',cafename='카페',cafeurl='https://cafe.naver.com/a'); b={**a,'title':'B'}
        out=c.render([b,a,b]); self.assertEqual(out.count('>B</a>'),2); self.assertLess(out.index('>B</a>'),out.index('>A</a>'))
    def test_security(self):
        self.assertEqual(c.safe_link('https://cafe.naver.com.evil.com/a'),''); self.assertEqual(c.safe_link('javascript:alert(1)'),''); self.assertNotIn('<script>',c.highlight('<script>x</script><b>hi</b>')); self.assertIn('<b>hi</b>',c.highlight('<b>hi</b>'))
    def test_queries(self):
        self.assertEqual(len(c.QUERIES),18)
        with self.assertRaises(ValueError): c.search('arbitrary')
    def test_request(self):
        class Opener:
            def open(self,req,timeout):
                assert 'sort=date' in req.full_url and 'display=20' in req.full_url and 'secret' not in req.full_url
                return io.BytesIO(json.dumps({'items':[]}).encode())
        with patch.dict(os.environ,{'NAVER_CLIENT_ID':'id','NAVER_CLIENT_SECRET':'secret'}): self.assertEqual(c.search(c.QUERIES[0],Opener()),[])
if __name__=='__main__': unittest.main()
