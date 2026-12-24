"""Examples where smoother prose used to lose meaning."""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import unittest
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
SK = ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs"
sys.path.insert(0, str(SK / "scripts"))
import revision


class RevisionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def compare(self, a, b, ext='.txt', **options):
        files = [self.root / ('original' + ext), self.root / ('edit' + ext)]
        for path, body in zip(files,[a,b]):
            if ext == '.docx':
                d = Document()
                for line in body.splitlines():
                    d.add_paragraph(line)
                d.save(path)
            else:
                path.write_text(body, encoding='utf8')
        raw = [x.read_bytes() for x in files]
        result = revision.compare(*files, **options)
        self.assertEqual(raw, [x.read_bytes() for x in files])
        return result

    def test_high_risk_changes(self):
        for source, edit, key in [
            ('他说“再测一次”。','他说“再测三次”。','quote'),
            ('记录「断开」。','记录「断开了」。','quote'),
            ('该装置有望降低误差。','该装置已降低误差。','status'),
            ('不支持多选。','支持多选。','status'),
            ('本次尚未执行。','本次执行。','status'),
            ('有相关性。','有因果关系。','status'),
            ('温度为 -5 ℃。','温度为 5 ℃。','number'),
            ('提高 5 个百分点。','提高 5%。','number'),
            ('允许时间 ≤ 5 秒。','允许时间 ≥ 5 秒。','number'),
            ('额定值 1 V。','额定值 1 kV。','number'),
            ('速度 5 m/s。','速度 5 m/min。','number'),
            ('误差 5 毫米。','误差 5 毫克。','number'),
            ('总计 10 ms。','总计 10 s。','number'),
            ('甲 9 件，乙 18 件。','甲 18 件，乙 9 件。','number'),
            ('输入 `read A`。','输入 `read B`。','literal')]:
            with self.subTest(key=key, source=source):
                result=self.compare(source, edit)
                self.assertEqual(result['status'], 'check_changes')
                self.assertIn(key, [f['kind'] for f in result['flags']])

    def test_unchanged_facts_are_not_proof_of_good_style(self):
        a='在室内，仪表可能误差 2 mm。'
        b='室内读数可能相差 2 mm。'
        result=self.compare(a,b)
        self.assertEqual(result['status'],'reader_required')
        self.assertIn('meaning',result['pending'])
        self.assertNotEqual(result['source'],result['revision'])
        self.assertGreater(result['changes'][0]['after'][0],0)
        result=self.compare(a,b,protect=['在室内'])
        self.assertEqual(result['flags'][0]['kind'],'protected')
        with self.assertRaisesRegex(ValueError,'protected'):
            self.compare(a,b,protect=['原文也没有'])
        with self.assertRaises(ValueError):
            self.compare('','')

    def test_native_unit_changes_in_every_output(self):
        from compose import compose
        for ext in ('.html','.md','.docx','.pptx'):
            docs=[]
            for i,label in enumerate(('电压（V）','电压（kV）','测量电压（V）')):
                doc=self.root/(str(i)+ext)
                draft=self.root/'table.json'
                row=dict(title='读数',text='两批样品的读数。',caption='表 1　测量',source='自拟',
                         table=dict(headers=['批号',label],rows=[['甲','5'],['乙','2']]),
                         lead_in='核对表头的单位。')
                draft.write_text(json.dumps(dict(title='记录',sections=[row])),encoding='utf8')
                compose(draft,doc)
                docs.append(doc)
            with self.subTest(ext=ext):
                self.assertIn('unit',[a['kind'] for a in revision.compare(docs[0],docs[1])['flags']])
                self.assertEqual(revision.compare(docs[0],docs[2])['flags'],[])

    def test_units_after_chinese_header_slash(self):
        for suffix in ('/V', '／V', ' / V'):
            a='电压'+suffix
            with self.subTest(a=a):
                self.assertIn('unit',[f['kind'] for f in self.compare(a,a.replace('V','kV'))['flags']])
                self.assertFalse(self.compare(a,'测量'+a)['flags'])

    def test_word_and_web_content(self):
        result=self.compare('第 1 次未测。\n第 2 次已测。','第 1 次已测。\n第 2 次未测。','.docx')
        self.assertIn('status',[f['kind'] for f in result['flags']])
        a='<html><script>let x=100</script><blockquote>“校准”</blockquote><p>结论待定。</p></html>'
        self.assertFalse(self.compare(a,a.replace('100','200'),'.html')['flags'])
        self.assertTrue(self.compare(a,a.replace('校准','测试'),'.html')['flags'])

    def test_same_values_different_assignment(self):
        a='甲 10 件。\n乙 30 件。'
        b='乙 10 件。\n甲 30 件。'
        self.assertTrue(self.compare(a,b,protect=['甲 10 件','乙 30 件'])['flags'])

    def test_generic_phrases_are_signals_not_verdicts(self):
        result=self.compare('温度相差 2 ℃。','综上所述，温度相差 2 ℃，具有重要意义。')
        self.assertEqual(result['status'],'reader_required')
        self.assertIn('style',result)
        self.assertTrue(result['style'])
        self.assertNotIn('ai_score',result)
        self.assertNotIn('综上所述，温度相差',json.dumps(result,ensure_ascii=False))
