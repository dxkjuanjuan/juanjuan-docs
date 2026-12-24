"""Video notes are leads. A teaching definition needs an independent source."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from lxml import html

ROOT = Path(__file__).resolve().parents[1]
SK = ROOT if (ROOT / 'SKILL.md').exists() else ROOT / 'skills/juanjuan-docs'
sys.path.insert(0, str(SK / 'scripts'))
from compose import compose
from inspect_doc import lesson_audit


class SourceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / 'draft.json'
        self.row = dict(title='称重', text='读完秤的示数后，先确认它显示的单位。',
                        term='质量', definition='质量是表征物体惯性的物理量。',
                        authority='基础物理测试教材（试样）', locator='第12页', form='中文释义',
                        plain='同样推一下，装满书的车更难改变速度。',
                        event='小陈先推空车，再用同样的力推装书的车，后一辆加速更慢。',
                        steps=[['看刻度', '每一小格是半千克。']], question='三小格呢？',
                        answer='从零开始数，三格是 1.5 千克。')

    def write(self, rows, **opts):
        self.src.write_text(json.dumps({'title':'讲义','sections':rows,**opts}),encoding='utf8')

    def test_notes_cannot_certify_themselves(self):
        for i,fields in enumerate([{'authority':'夸克 AI 总结.docx'}, {'authority':'AI生成摘要'},
                       {'locator':'截图见附件'}, {'locator':'小节 待核实'}, {'locator':'Table of contents'},
                       {'locator':'Chapter overview'}, {'authority':'参考资料 1'}]):
            with self.subTest(fields=fields):
                self.write([{**self.row, **fields}])
                target = self.root / f'weak{i}.html'
                with self.assertRaises(ValueError):
                    compose(self.src,target)
                self.assertFalse(target.exists())

    def test_mixed_report_preserves_non_teaching_sections(self):
        self.write([{'title':'范围','text':'本月只观察一组样品。'},self.row],kind='report')
        out=self.root/'mixed.html'
        compose(self.src,out)
        self.assertEqual(html.fromstring(out.read_text('utf8')).xpath('//*[@data-core]/@data-core'), ['质量'])
        self.write([{'title':'范围','text':'缺漏单独一节。'},self.row],kind='lesson')
        with self.assertRaises(ValueError):
            compose(self.src,self.root/'incomplete.html')

    def test_link_and_reading_order_survive_rendering(self):
        url = 'https://example.org/book?part=1&v=2#six'
        self.write([{**self.row, 'url':url}])
        for ext in ['html','docx','md','pptx']:
            compose(self.src,self.root/('guide.'+ext))
        doc=html.fromstring((self.root/'guide.html').read_text('utf8'))
        self.assertEqual(doc.xpath('//*[@data-part="source"]//a/@href'),[url])
        self.assertIn(url,(self.root/'guide.md').read_text('utf8'))
        with ZipFile(self.root/'guide.docx') as z:
            from lxml import etree
            rels=etree.fromstring(z.read('word/_rels/document.xml.rels'))
            self.assertIn(url,rels.xpath('//*[@TargetMode="External"]/@Target'))
            xml=etree.fromstring(z.read('word/document.xml'))
            self.assertIn('第12页',''.join(xml.xpath('//*[local-name()="hyperlink"]//*[local-name()="t"]/text()')))
        with ZipFile(self.root/'guide.pptx') as z:
            rels=etree.fromstring(z.read('ppt/slides/_rels/slide2.xml.rels'))
            self.assertIn(url,rels.xpath('//*[@TargetMode="External"]/@Target'))
        for url in ['javascript:alert(1)','file:///a','https://','https://host/ bad','https://user:secret@host/path']:
            with self.subTest(url=url):
                self.write([{**self.row,'url':url}])
                with self.assertRaises(ValueError):
                    compose(self.src,self.root/'block.docx')

    def test_figure_appears_between_the_prompt_and_reading(self):
        from PIL import Image
        from docx import Document
        Image.new('RGB',(300,200),'white').save(self.root/'a.png')
        self.write([{**self.row, 'image':'a.png','caption':'图 1 刻度','source':'自制练习',
                     'lead_in':'先在左下角找到零点。','focus':'找到粗线与细线。'}])
        for fmt in ('html','docx','md'):
            p=self.root/f'fig.{fmt}'
            compose(self.src,p)
            if fmt=='docx':
                text=''.join(r.text for r in Document(p).paragraphs)
            elif fmt=='html':
                page=html.fromstring(p.read_text('utf8'))
                self.assertTrue(page.xpath('//figure/preceding-sibling::p[@class="lead-in"]'))
                self.assertTrue(page.xpath('//dialog'))
                text=page.xpath('//section')[0].text_content()
            else:
                text=p.read_text('utf8')
            self.assertLess(text.index('左下角'),text.index('图 1 刻度'))
            self.assertLess(text.index('图 1 刻度'),text.index('读完秤'))

    def test_long_reading_deck_splits_without_losing_content(self):
        from pptx import Presentation
        rows=['第%d步，读出原始示数，核对单位，说明它为什么可以支持判断。'%i for i in range(1,27)]
        self.write([{**self.row,'text':'\n'.join(rows)}])
        p=self.root/'read.pptx'
        compose(self.src,p)
        deck=Presentation(p)
        self.assertGreater(len(deck.slides),3)
        text=''.join(sh.text for slide in deck.slides for sh in slide.shapes if sh.has_text_frame)
        for row in rows:
            self.assertEqual(text.count(row),1)
        self.assertLess(text.index(self.row['plain']),text.index(self.row['event']))
        self.assertLess(text.index(self.row['question']),text.index(self.row['answer']))

    def test_talk_mode_keeps_the_evidence_in_editable_notes(self):
        from pptx import Presentation
        self.write([{'title':'复测温差为三度','text':'教学数据，四次采样，未在现场实测。','point':'同一温度计从 20 ℃ 升到 23 ℃。','source':'教学算例'}],slide_mode='talk')
        p=self.root/'talk.pptx'
        compose(self.src,p)
        slide=Presentation(p).slides[1]
        body=''.join(sh.text for sh in slide.shapes if sh.has_text_frame)
        self.assertIn('23 ℃',body)
        self.assertNotIn('四次采样',body)
        self.assertIn('四次采样',slide.notes_slide.notes_text_frame.text)
        self.write([{'title':'缺少要点','text':'不能自动截掉后半句。'}],slide_mode='talk')
        with self.assertRaises(ValueError):
            compose(self.src,self.root/'empty.pptx')

    def test_print_uses_body_not_the_interactive_viewer(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from print_pdf import render
        self.write([self.row])
        page=self.root/'demo.html'
        compose(self.src,page)
        with patch('print_pdf.shutil.which',return_value='node'), patch('print_pdf.subprocess.run') as run:
            run.return_value=SimpleNamespace(returncode=0,stdout=b'%PDF',stderr=b'')
            render(page,self.root/'print.pdf',None,False)
            content=run.call_args.kwargs['input'].decode()
            self.assertIn('三小格', content)
            self.assertNotIn('<script',content)
            self.assertNotIn('<form',content)
            self.assertNotIn('<dialog',content)
            page.write_text(page.read_text('utf8').replace('<script>', '<script>document.write(1);'),encoding='utf8')
            with self.assertRaises(ValueError):
                render(page,self.root/'unsafe.pdf',None,False)
            self.assertEqual(run.call_count,1)

    def test_multiline_definition_does_not_steal_ppt_citation(self):
        from pptx import Presentation
        for i,sep in enumerate(('\n','\n\n')):
            self.write([{**self.row,'definition':self.row['definition']+sep+'第二行。',
                         'url':'https://example.org/units'}])
            path=self.root/f'lines{i}.pptx'
            compose(self.src,path)
            deck=Presentation(path)
            linked=[run.text for slide in deck.slides for sh in slide.shapes if sh.has_text_frame
                    for p in sh.text_frame.paragraphs for run in p.runs if run.hyperlink.address]
            self.assertEqual(len(linked),1)
            self.assertIn('第12页',linked[0])

    def test_course_articles_are_recognized_in_general_inspection(self):
        self.write([self.row])
        page=self.root/'read.html'
        compose(self.src,page)
        doc=html.fromstring(page.read_text('utf8'))
        chapter=doc.xpath('//main/section')[0]
        chapter.tag='article'
        chapter.set('data-course','')
        metrics,issues={},[]
        lesson_audit(doc,metrics,issues,[])
        self.assertEqual(metrics['lesson_units'],1)
        self.assertFalse(issues)
        chapter.xpath('.//ol')[0].drop_tree()
        lesson_audit(doc,metrics,issues,[])
        self.assertIn('steps',metrics['incomplete_lessons']['s1'])

    def test_native_evidence_tables_have_a_specific_question(self):
        from docx import Document
        from pptx import Presentation
        from docx.oxml.ns import qn
        table={'headers':['组别','次数','读数'], 'rows':[['甲','1','2 kg'],['乙','2','4 kg']]}
        row={**self.row,'table':table,'caption':'表 1 原始示数','source':'自拟数据',
             'lead_in':'找到乙组的第二次读数。'}
        self.write([row])
        for ext in ('md','html','docx','pptx'):
            compose(self.src,self.root/f'table.{ext}')
        src=(self.root/'table.md').read_text('utf8')
        self.assertIn('| 乙 | 2 | 4 kg |',src)
        page=html.fromstring((self.root/'table.html').read_text('utf8'))
        self.assertEqual(page.xpath('//table/thead/tr/th/@scope'),['col']*3)
        self.assertEqual(page.xpath('//table/tbody/tr[2]/td[last()]/text()'),['4 kg'])
        d=Document(self.root/'table.docx')
        self.assertEqual(d.tables[0].cell(2,2).text,'4 kg')
        self.assertIsNotNone(d.tables[0].rows[0]._tr.find('.//'+qn('w:tblHeader')))
        slides=Presentation(self.root/'table.pptx').slides
        tables=[s.table for slide in slides for s in slide.shapes if s.has_table]
        self.assertEqual(tables[0].cell(2,2).text,'4 kg')
        for bad in [dict(row,lead_in=''),dict(row,source=''),dict(row,table=dict(table,rows=[['bad']])),
                    dict(row,table=dict(table,rows=[['1',2,'4 kg']]))]:
            self.write([bad])
            with self.assertRaises(ValueError):
                compose(self.src,self.root/'bad.html')

    def test_continued_deck_labels_table_and_new_question(self):
        from pptx import Presentation
        p=self.root/'route.pptx'
        compose(SK/'assets/example.json',p)
        pages=list(Presentation(p).slides)[1:]
        headings=[s.shapes[0].text for s in pages]
        self.assertEqual(len(headings),len(set(headings)))
        self.assertEqual(headings[-1], '换成 10.2.0.9，为什么不能直接挑斜线后数字最大的那一行？')
        self.assertTrue(any(s.shapes[0].text == '表 1　两个出口各自要求核对多少位'
                            for s in pages if any(sh.has_table for sh in s.shapes)))
        self.assertIn('选甲。',''.join(s.text for s in pages[-1].shapes if s.has_text_frame))

    def test_weak_reference_found_in_finished_document(self):
        self.write([self.row])
        out=self.root/'a.html'
        compose(self.src,out)
        doc=html.fromstring(out.read_text('utf8'))
        src=doc.xpath('//*[@data-part="source"]')[0]
        src.clear()
        src.set('data-part','source')
        src.text='综合释义　AI总结　第三章'
        issues,metrics=[],{}
        lesson_audit(doc,metrics,issues,[])
        self.assertIn('core_fields',metrics['incomplete_lessons']['s1'])
