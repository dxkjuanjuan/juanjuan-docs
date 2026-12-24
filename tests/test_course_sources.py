"""Round-trip the exact frames and note paragraphs. No prerecorded assets."""
import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
SK = ROOT if (ROOT / 'SKILL.md').exists() else ROOT / 'skills/juanjuan-docs'
sys.path.insert(0, str(SK / 'scripts'))
import course


class NoteTests(unittest.TestCase):
    def test_word_math_does_not_disappear_or_flatten_exponents(self):
        from docx.oxml import parse_xml
        from inspect_doc import inspect_file
        with TemporaryDirectory() as tmp:
            src=Path(tmp)/'math.docx'
            doc=Document()
            p=doc.add_paragraph('刻度')
            p._p.append(parse_xml('''<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
              <m:sSup><m:e><m:r><m:t>2</m:t></m:r></m:e><m:sup><m:r><m:t>12</m:t></m:r></m:sup></m:sSup>
              <m:r><m:t>=4096</m:t></m:r></m:oMath>'''))
            doc.add_paragraph()._p.append(parse_xml('''<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
              <m:f><m:num><m:r><m:t>1</m:t></m:r></m:num><m:den><m:r><m:t>2</m:t></m:r></m:den></m:f>
              <m:sSub><m:e><m:r><m:t>x</m:t></m:r></m:e><m:sub><m:r><m:t>3</m:t></m:r></m:sub></m:sSub>
              </m:oMath>'''))
            doc.add_paragraph()._p.append(parse_xml('''<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
                <m:nary><m:e><m:r><m:t>n</m:t></m:r></m:e></m:nary></m:oMath>'''))
            doc.save(src)
            export=Path(tmp)/'text.txt'
            report=inspect_file(src,extract=export)
            self.assertEqual(course.paragraphs(src),['刻度2^(12)=4096','(1)/(2)x_(3)','〔公式需核对原件〕'])
            self.assertIn('2^(12)=4096',export.read_text('utf8'))
            self.assertEqual(report['metrics']['equations'],3)
            self.assertIn('formula_fidelity',report['pending'])

    def test_run_superscripts_and_split_fields(self):
        from inspect_doc import inspect_file
        from docx.oxml import parse_xml
        from docx.oxml.ns import nsdecls
        def field(p, *parts):
            p._p.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))
            for bit in parts:
                p._p.append(parse_xml(f'<w:instrText {nsdecls("w")}>{bit}</w:instrText>'))
            p._p.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))
        with TemporaryDirectory() as tmp:
            src=Path(tmp)/'runs.docx'
            doc=Document()
            p=doc.add_paragraph('212 与 2')
            p.add_run('12').font.superscript=True
            p.add_run(' 以及 x')
            p.add_run('3').font.subscript=True
            field(p,'INCLUDE')
            field(p,'TEXT')
            doc.save(src)
            self.assertNotIn('field_links',inspect_file(src)['pending'])
            h=doc.sections[0].header.paragraphs[0]
            field(h,'INCLUDE','TEXT "example.txt"')
            doc.save(src)
            report=inspect_file(src)
            self.assertIn('field_links',report['pending'])
            self.assertIn('formula_fidelity',report['pending'])
            self.assertEqual(course.paragraphs(src),['212 与 2^(12) 以及 x_(3)'])
            field(p,'INCLUDE','PICTURE "image.jpg"')
            h.clear()
            doc.save(src)
            self.assertIn('field_links',inspect_file(src)['pending'])

    def test_nested_table_and_unsafe_locator(self):
        with TemporaryDirectory() as tmp:
            doc=Document()
            doc.add_paragraph('实验说明')
            doc.add_table(1,1).cell(0,0).text='滤液的颜色'
            p=Path(tmp)/'a.docx'
            doc.save(p)
            self.assertEqual(course.paragraphs(p),['实验说明','滤液的颜色'])
            with self.assertRaises(ValueError):
                course.local(Path(tmp),'https://example.org/class.mp4')
            with self.assertRaises(ValueError):
                course.local(Path(tmp),'//fileserver/share/film.mp4')


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires local FFmpeg')
class FilmTests(unittest.TestCase):
    def setUp(self):
        holder=TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root=Path(holder.name)
        self.origin=self.root/'course.json'
        self.out=self.root/'references'
        self.page=self.root/'handout.html'
        self.plan=self.root/'plan.json'
        doc=Document()
        doc.add_paragraph('提出一种猜测。')
        doc.add_paragraph('所有颜色都一样。')
        doc.save(self.root/'课堂笔记.docx')
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc2=size=180x120:rate=5:duration=2',
                        '-c:v','mpeg4','-threads','1',str(self.root/'实验.mp4')],check=True)
        self.spec={'units':[dict(target='water',terms=['溶液'],video='实验.mp4',seconds=[0,1],
                       notes=[dict(doc='课堂笔记.docx',paragraph=2,quote='所有颜色都一样。',
                                   verdict='补充条件',reason='只在本次光照条件下观察到了同色。',basis='溶液')])]}
        self.write_spec()
        self.plan.write_text(json.dumps(dict(mode='course',units=[
            dict(target='water',concepts=[dict(term='溶液')])])),encoding='utf8')

    def write_spec(self):
        self.origin.write_text(json.dumps(self.spec),encoding='utf8')

    def render(self):
        index=course.prepare(self.origin,self.out)
        node=index['units'][0]
        plan=json.loads(self.plan.read_text('utf8'))
        plan['units'][0]['material']=node
        plan['units'][0]['figures']=[dict(caption='图'+str(i),frameIds=[f['id']]) for i,f in enumerate(node['frames'],1)]
        self.plan.write_text(json.dumps(plan),encoding='utf8')
        frames=node['frames']
        self.assertEqual([f['stamp'] for f in frames],['00:00:00','00:00:01'])
        self.assertNotIn(str(self.root),json.dumps(index,ensure_ascii=False))
        dst='<article data-course id="water"><div data-core="溶液"></div>'
        for i,f in enumerate(frames,1):
            data=base64.b64encode((self.out/f['file']).read_bytes()).decode()
            dst+=f'<figure><img data-frame="{f["id"]}" src="data:image/jpeg;base64,{data}"><figcaption>图{i}　{f["stamp"]}</figcaption></figure>'
        for q in node['notes']:
            dst+=f'<div data-note="{q["id"]}" data-basis="溶液">AI 总结　第2段　{q["quote"]}　{q["verdict"]}　{q["reason"]}</div>'
        return dst+'</article>'

    def verify(self,body,**opts):
        self.page.write_text(body,encoding='utf8')
        return course.verify(self.origin,self.out,self.page,self.plan,**opts)

    def test_bind_and_detect_tampering(self):
        body=self.render()
        rep=self.verify(body)
        self.assertEqual((rep['units'],rep['frames'],rep['notes']),(1,2,1))
        self.assertEqual(rep['status'],'reader_required')
        with self.assertRaises(FileExistsError):
            course.prepare(self.origin,self.out)
        for needle,new in [('00:00:01','00:00:11'),('在本次','在另外'),('所有颜色','其他颜色'),
                           ('data-core="溶液"','data-core="沉淀"'),('data-basis="溶液"','data-basis="猜想"'),
                           ('data-frame=','data-other='),('data:image/jpeg;base64,','data:image/jpeg;base64,QQ'),
                           ('第2段','第3段'),('data-note=','data-copy=')]:
            with self.subTest(needle=needle), self.assertRaises(ValueError):
                self.verify(body.replace(needle,new,1))
        self.plan.write_text('{"mode":"course","units":[]}',encoding='utf8')
        with self.assertRaises(ValueError):
            self.verify(body)

    def test_frame_ids_caption_and_exact_time_are_one_observation(self):
        import re
        body=self.render()
        figures=re.findall('<figure>.*?</figure>', body)
        switched=body.replace(''.join(figures),figures[1]+figures[0])
        for bad in [switched, switched.replace('图2','临时').replace('图1','图2').replace('临时','图1'),
                    body.replace('00:00:01','00:00:01.900'),body.replace('图1','另一个图')]:
            with self.assertRaises(ValueError):
                self.verify(bad)

    def test_paired_times_follow_their_own_image(self):
        body=self.render().replace('<figcaption>图1　00:00:00</figcaption></figure><figure>', '')
        body=body.replace('图2　00:00:01','图1　左 00:00:00　右 00:00:01')
        plan=json.loads(self.plan.read_text('utf8'))
        a,b=plan['units'][0]['figures']
        a['frameIds'].extend(b['frameIds'])
        plan['units'][0]['figures']=[a]
        self.plan.write_text(json.dumps(plan),encoding='utf8')
        self.assertEqual(self.verify(body)['frames'],2)
        for caption in ('左 00:00:01 右 00:00:00','左 00:00:00 右 00:00:01 00:00:00','左 00:00:00'):
            with self.subTest(caption=caption), self.assertRaisesRegex(ValueError,'time'):
                self.verify(body.replace('左 00:00:00　右 00:00:01',caption))

    def test_changes_during_inspection_are_not_certified(self):
        from unittest.mock import patch
        body=self.render()
        original=course.match_html
        for file in [self.plan,self.page]:
            def racing_save(*args,**kw):
                result=original(*args,**kw)
                with file.open('ab') as out:
                    out.write(b' ')
                return result
            with self.subTest(file=file.name),patch('course.match_html',side_effect=racing_save):
                with self.assertRaisesRegex(ValueError,'changed'):
                    self.verify(body)

    def test_notes_can_remain_in_private_plan(self):
        self.spec['units'][0]['notes'][0]['display']='integrated'
        self.write_spec()
        body=self.render().replace('AI 总结　第2段　所有颜色都一样。　补充条件　','')
        self.assertEqual(self.verify(body)['notes'],1)
        with self.assertRaises(ValueError):
            self.verify(body.replace('只在本次光照条件下观察到了同色。',''))

    def test_display_plan_must_be_bound_to_verified_map(self):
        body=self.render()
        plan=json.loads(self.plan.read_text('utf8'))
        plan['units'][0]['material']['notes'][0]['reason']='伪造的解释'
        self.plan.write_text(json.dumps(plan),encoding='utf8')
        with self.assertRaisesRegex(ValueError,'material'):
            self.verify(body)

    def test_recheck_original_bytes_not_a_stale_hash(self):
        body=self.render()
        with (self.root/'实验.mp4').open('ab') as stream:
            stream.write(b'changed')
        with self.assertRaisesRegex(ValueError,'source|changed|原件'):
            self.verify(body)

    def test_wrong_paragraph_fails_before_export(self):
        self.spec['units'][0]['notes'][0]['paragraph']=1
        self.write_spec()
        with self.assertRaisesRegex(ValueError,'quote|paragraph|段落'):
            course.prepare(self.origin,self.out)
        self.assertFalse(self.out.exists())

    def test_missing_ai_is_allowed_and_no_false_notes(self):
        self.spec['units'][0].pop('notes')
        self.write_spec()
        body=self.render()
        self.assertEqual(self.verify(body)['notes'],0)
        with self.assertRaises(ValueError):
            self.verify(body+'<div data-note="ghost">AI总结</div>')

    def test_bad_manifests(self):
        row=self.spec['units'][0]
        for change in [dict(target='../out'),dict(seconds=[-1]),dict(seconds=[True]),
                       dict(seconds=[2]),dict(seconds=[]),dict(seconds=[1,1]),dict(terms=[]),
                       dict(notes=[dict(row['notes'][0],basis='未教学的词')]),
                       dict(notes=[dict(row['notes'][0],verdict='照搬')])]:
            self.spec['units']=[dict(row,**change)]
            self.write_spec()
            with self.subTest(change=change),self.assertRaises(ValueError):
                course.prepare(self.origin,self.out)
            self.assertFalse(self.out.exists())
        self.spec['units']=[row,row]
        self.write_spec()
        with self.assertRaises(ValueError):
            course.prepare(self.origin,self.out)
