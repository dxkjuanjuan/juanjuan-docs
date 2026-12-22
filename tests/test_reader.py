import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from lxml import html

ROOT = Path(__file__).resolve().parents[1]
SK = ROOT if (ROOT / 'SKILL.md').exists() else ROOT / 'skills/juanjuan-docs'


class ReaderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.row = dict(title='下一跳', text='对端在其他网段。', definition='本次转发交给的相邻节点。',
                        source='教学演算', question='改成直连呢？', answer='重新判断是否在本地链路。')

    def build(self, **fields):
        data = dict(title='网络', sections=[dict(self.row, **fields), self.row])
        (self.folder/'i.json').write_text(json.dumps(data), encoding='utf8')
        res = self.run_tool('compose', 'i.json', 'o.html')
        self.assertEqual(res.returncode, 0, res.stdout)
        return html.fromstring((self.folder/'o.html').read_text(encoding='utf8'))

    def run_tool(self, name, *args):
        return subprocess.run([sys.executable, '-B', str(SK/'scripts'/(name+'.py')), *args],
                              cwd=self.folder, text=True, capture_output=True)

    def test_sidebar(self):
        d = self.build()
        self.assertEqual(d.xpath('//aside//nav/a/@href'), ['#s1', '#s2'])
        self.assertEqual(d.xpath('//main/section/@id'), ['s1','s2'])
        self.assertTrue(d.xpath('//aside//summary'))

    def test_figure(self):
        from PIL import Image
        Image.new('RGB',(40,30)).save(self.folder/'p.png')
        d = self.build(image='p.png', caption='图 1 去程', focus='从主机 A 沿蓝线读到网关')
        self.assertIn('沿蓝线',d.xpath('//figcaption')[0].text_content())
        self.assertTrue(d.xpath('//figure/following-sibling::p'))

    def test_explanation(self):
        d = self.build(plain='这一站交给谁', event='小林的电脑能打开校内网页，校外超时。')
        t = d.xpath('//main/section')[0].text_content()
        self.assertLess(t.index('相邻节点'),t.index('这一站'))
        self.assertLess(t.index('这一站'),t.index('小林'))

    def test_reasoning(self):
        d = self.build(steps=[['看源地址','定位发起者'],['看应答','检查回程']])
        self.assertEqual(len(d.xpath('//section[1]//ol/li')),2)
        self.assertIn('检查回程',d.xpath('//li')[1].text_content())
        self.assertTrue(d.xpath('//section[1]//details/summary'))

    def test_packaged_example(self):
        result = self.run_tool("compose", str(SK / "assets/example.json"), "demo.html")
        self.assertEqual(result.returncode, 0, result.stdout)
        audit = self.run_tool("inspect_doc", "demo.html", "--lesson")
        self.assertEqual(audit.returncode, 0, audit.stdout)
        self.assertIn("unseen_variant", json.loads(audit.stdout)["pending"])

    def test_audit(self):
        self.build()
        r = self.run_tool('inspect_doc','o.html','--lesson')
        self.assertEqual(r.returncode,2)
        self.assertIn('s1',json.loads(r.stdout)['metrics']['incomplete_lessons'])
        (self.folder/'o.html').unlink()
        self.build(plain='目标地址之外还需要下一跳',event='同学打开网页',steps=[['读地址','选出口'],['看回复','复查']])
        r = self.run_tool('inspect_doc','o.html','--lesson')
        self.assertEqual(list(json.loads(r.stdout)['metrics']['incomplete_lessons']),['s2'])
