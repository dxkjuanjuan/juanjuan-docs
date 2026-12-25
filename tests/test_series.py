"""Exercise the reader, recall and practice artifacts, not only their JSON input."""
from hashlib import sha256
from zipfile import ZipFile
from lxml.html import fromstring
from pathlib import Path
import json
import os
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT if (ROOT / "SKILL.md").exists() else ROOT / "skills/juanjuan-docs"
sys.path.insert(0, str(BASE / "scripts"))

import series


def sample():
    return json.loads((BASE / "assets/series.json").read_text(encoding="utf8"))


class Series(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.job, self.out = Path(temp.name) / "课.json", Path(temp.name) / "书"
        self.spec = sample()
        self.first, self.last = self.spec["units"]

    def render(self, **opts):
        self.job.write_text(json.dumps(self.spec, ensure_ascii=False), encoding="utf8")
        return series.build(self.job, self.out, **opts)

    def test_real_books(self):
        meta = self.render()
        self.assertEqual(meta, series.verify(self.out))
        names = ["01-learn.html", "02-recall.html", "03-practice.html"]
        with ZipFile(self.out / "books.zip") as z:
            self.assertEqual(sorted(z.namelist()), names)
            for name in names:
                self.assertEqual((self.out / name).read_bytes(), z.read(name))
        lesson, recall, bench = [fromstring((self.out / k).read_text("utf8")) for k in names]
        plan = json.loads((self.out / "reading.json").read_text("utf8"))
        self.assertEqual(len(plan["units"]), 2)
        self.assertIn("depends", plan["units"][1])
        self.assertEqual(len(lesson.xpath('//*[@data-core]')), 2)
        self.assertTrue(lesson.xpath('//*[@data-jj-figure]'))
        self.assertEqual(len(recall.xpath('//details[@data-recall]')), 2)
        self.assertGreaterEqual(len(bench.xpath('//*[@data-step]')), 4)
        for u in self.spec["units"]:
            for doc in (lesson, recall):
                self.assertTrue(doc.xpath('//a[@href=$s]', s='03-practice.html#op-'+u['jump']))
            for step in u["work"]["steps"]:
                actual = bench.get_element_by_id('op-'+step['id'])
                self.assertIn(step['note'],actual.text_content())
                if 'code' in step:
                    self.assertEqual(actual.xpath('.//code')[0].text_content(),step['code'])
        with self.assertRaises(FileExistsError):
            self.render()

    def test_verification_binds_chapter_destinations_and_original_plan(self):
        self.render()
        path=self.out/"manifest.json"
        old=path.read_bytes()
        data=json.loads(old)
        data["units"][0]["destinations"][1]="02-recall.html#unit-moment"
        path.write_text(json.dumps(data),encoding="utf8")
        with self.assertRaises(ValueError):
            series.verify(self.out)
        path.write_bytes(old)
        self.assertEqual(series.verify(self.out,plan=self.job)["source"],sha256(self.job.read_bytes()).hexdigest())
        self.job.write_bytes(self.job.read_bytes()+b" ")
        with self.assertRaises(ValueError):
            series.verify(self.out,plan=self.job)

    def test_standalone_recall_keeps_definitions_and_locators_after_question(self):
        self.render()
        page=fromstring((self.out/"02-recall.html").read_text("utf8"))
        for unit in self.spec["units"]:
            text=page.get_element_by_id("unit-"+unit["id"]).text_content()
            for c in unit["concepts"]:
                self.assertLess(text.index(unit["question"]),text.index(c["definition"]))
                for k in ("authority","locator","form"):
                    self.assertIn(c[k],text)

    def test_prerequisite_chain_reaches_balance_without_an_open_sheet(self):
        self.render()
        page=fromstring((self.out/"03-practice.html").read_text("utf8"))
        for tip,previous in [("test","solve"),("solve","balance")]:
            self.assertIn("#op-"+previous,page.get_element_by_id("op-"+tip).xpath(".//*[@data-required]//a/@href"))

    @unittest.skipUnless(os.getenv("TEACHING_BROWSER"),"Playwright + browser required")
    def test_walkthrough_reads_only_visible_operation_lines(self):
        from walkthrough import inspect
        self.render()
        unit=self.first
        f=self.out/"03-practice.html"
        old=f.read_text("utf8")
        op=unit["work"]["steps"][0]
        checks=[["start","在空白电子表格的第 1 行填数"],["act",op["code"]],
                ["read","C1 显示 15"],["judge","如果显示 45"],["limit","若只显示公式"],["check","再重新输入"]]
        plan=self.out/"walk.json"
        plan.write_text(json.dumps(dict(inventory=["arm"],tasks=[dict(
            id="arm",heading=unit["title"],kind="operate",steps=checks)])),encoding="utf8")
        report=inspect(f,plan)
        self.assertEqual(report["issues"],[])
        self.assertEqual(len(report["checks"]),4)
        for replacement in ("", "<code hidden>=ABS(B1-A1)</code>", "<code>=B1-A1</code>"):
            with self.subTest(replacement=replacement):
                f.write_text(old.replace("<code>=ABS(B1-A1)</code>",replacement),encoding="utf8")
                self.assertEqual([x["role"] for x in inspect(f,plan)["issues"]],["act"]*4)

    def test_reject_broken_teaching_and_operation_links(self):
        for field, v in [('jump',self.last["work"]["steps"][0]["id"]),('concepts',[]),
                         ('answer',self.first['question']),('contrast',[]),('bridge',{})]:
            self.spec = sample()
            self.spec['units'][0][field] = v
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.render()
            self.assertFalse(self.out.exists())
        for field, v in [('at','UNKNOWN'),('note',''),('expect','?'),('ifWrong','待补'),
                         ('id','a#fake'),('copy','auto'),('code','a\nb'),('code','a\u202eb')]:
            self.spec = sample()
            self.spec['units'][0]['work']['steps'][0][field] = v
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.render()
            self.assertFalse(self.out.exists())

    def test_no_guessing_wrong_owners_or_citations(self):
        for defect in ['owner','route','terms','source','backward','op_id','screenshot','model']:
            self.spec=sample()
            a,b=self.spec['units']
            if defect=='owner':
                a['work']['records'][1][0]=a['work']['records'][0][0]
            if defect=='route':
                a['work']['links'][0][2]='遗漏项'
            if defect=='terms':
                b['concepts']=a['concepts']
            if defect=='source':
                a['concepts'][0]['authority']='AI 总结'
            if defect=='backward':
                a['prior']={'id':b['id'],'recall':'倒序'}
            if defect=='op_id':
                b['work']['steps'][0]['id']=a['work']['steps'][0]['id']
            if defect=='screenshot':
                a['image']={'key':'some-path'}
            if defect=='model':
                b['model']['spec']['kind']='unknown'
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                self.render()
            self.assertFalse(self.out.exists())

    def test_plain_text_only_tamper_and_genuine_manual_steps(self):
        text = "SELECT '<b>' AS demo, x FROM t WHERE x >= 3 AND x < 7;"
        op=self.first['work']['steps'][0]
        self.first.pop('assembly', None)
        op.update(code=text,copy="click")
        self.first['title']='</style><script>alert(1)</script>'
        another=self.last['work']['steps'][-1]
        another.pop('code',None)
        another['copy']='off'
        self.render()
        path=self.out / "03-practice.html"
        html=path.read_text(encoding="utf8")
        self.assertNotIn('<script>alert(1)',html)
        self.assertIn(text,[el.text_content() for el in fromstring(html).xpath('//code')])
        self.assertFalse(fromstring(html).get_element_by_id('op-'+another['id']).xpath('.//button[@data-copy]'))
        path.write_bytes(path.read_bytes()+b'x')
        with self.assertRaises(ValueError):
            series.verify(self.out)

    def test_source_image_requires_explicit_file_and_digest(self):
        from PIL import Image
        file=self.job.with_suffix('.png')
        Image.new('RGB',(400,200),'white').save(file)
        self.last["image"]={"key":"photo","alt":"刻度窗","title":"完整读数","box":[0,0,360,180],
             "question":"看哪个刻度？","explanation":"看支点处的标记。","source":"自制测试图",
             "sha256":sha256(file.read_bytes()).hexdigest()}
        with self.assertRaises(ValueError):
            self.render()
        self.render(images={"photo":file})
        self.assertIn('data:image/png;base64,',(self.out/'01-learn.html').read_text('utf8'))

    def test_construct_the_final_operation_from_taught_pieces(self):
        self.render()
        page=fromstring((self.out/"01-learn.html").read_text("utf8"))
        built=page.xpath('//*[@data-assembly="measure"]//code')
        self.assertEqual([n.text_content() for n in built],["B1-A1","=ABS(B1-A1)"])
        self.assertEqual(built[-1].xpath(".//mark")[0].text_content(),"B1-A1")

    def test_assembly_target_must_be_exact_and_local(self):
        for bad in ["=ABS(B1-A1)","=ABS({{prev}}) + 0","=ABS({{prev}}{{prev}})"]:
            self.spec=sample()
            self.spec["units"][0]["assembly"]["parts"][-1]["frame"]=bad
            with self.assertRaises(ValueError):
                self.render()
            self.assertFalse(self.out.exists())

    def test_a_deep_link_gives_a_route_to_the_required_setup(self):
        self.last["work"]["steps"][1]["requires"]=["measure","balance"]
        self.last["work"]["steps"][1]["whyFirst"]="先熟悉单元格公式，再把两侧受力放进同一张表。"
        self.render()
        html=fromstring((self.out/"03-practice.html").read_text("utf8"))
        step=html.get_element_by_id('op-solve')
        self.assertEqual(step.xpath('.//*[@data-required]//a/@href'),["#op-measure","#op-balance"])
        self.assertIn("先熟悉单元格",step.text_content())

    def test_cycles_and_unexplained_dependencies_block_output(self):
        for prereq in [["measure"],["test"],["make-missing"],["balance","balance"]]:
            s=self.last["work"]["steps"][1]
            s["requires"]=prereq
            s.pop("whyFirst",None)
            if prereq!=["measure"]:
                s["whyFirst"]="先做准备活动。"
            with self.assertRaises(ValueError):
                self.render()
            self.assertFalse(self.out.exists())

    def test_multiple_paths_can_reach_different_operations(self):
        self.last["variants"]=[{"title":"试一试倒推", "step":"solve", "parts":[
           {"frame":"A3*B3","why":"先算左侧力矩。"},{"frame":"={{prev}}/C3","why":"再除以右力。"}]}]
        self.render()
        page=fromstring((self.out/"01-learn.html").read_text("utf8"))
        self.assertTrue(page.xpath('//*[@data-assembly="solve"]'))
        self.assertTrue(page.xpath('//*[@data-assembly="balance"]'))

    def heading(self,book):
        number,label={"learn":(1,"详细讲解"), "recall":(2,"知识归纳"), "practice":(3,"动手验证")}[book]
        return f"卷 {number} / 共 3 册 "+self.spec["title"]+" 01 / "+label+" "+self.first["title"]+" "

    def setup_text(self):
        work=self.first["work"]
        return self.heading("practice")+work["setting"]+" "+" ".join(work["columns"])+ " "+" ".join(
            v for row in work["records"] for v in row)+" "

    def test_reading_groups_are_located_in_the_printed_book(self):
        from series_paper import audit
        u=self.first
        prompt=self.heading("recall")+u["question"]
        solution=" ".join(u[k] for k in ["answer","why","verify"])
        edited={**self.spec,"units":[u]}
        found=audit(edited,'recall',[prompt,solution])
        self.assertIn("split",[q["issue"] for q in found["issues"]])
        missing=audit(edited,'recall',[prompt])
        self.assertIn("missing",[q["issue"] for q in missing["issues"]])
        reference=" ".join(x for row in u["contrast"] for x in row)+" "+u["takeaway"]+" "+ " ".join(
            u["concepts"][0][k] for k in ("term","definition","form","authority","locator"))
        self.assertEqual(audit(edited,'recall',[prompt+" "+solution])["status"],"revise")
        together=audit(edited,'recall',[prompt+" "+solution,reference])
        self.assertEqual(together["status"],"read_pages")

    def test_same_actions_cannot_share_one_printed_step(self):
        from series_paper import audit
        u=self.first
        del u["work"]["steps"][2:]
        one,two=u["work"]["steps"]
        two.clear()
        two.update(one,id="repeat",at="B1")
        plan={**self.spec,"units":[u]}
        block=" ".join(one[k] for k in ("action","code","note","expect","ifWrong"))
        first=self.setup_text()+" 01 C1 "+block
        second="02 B1 "+block
        for pages in ([first],[first,second.replace("02 B1","02 C1")],
                      [first.replace(one["note"],""),second]):
            with self.subTest(pages=pages):
                self.assertEqual(audit(plan,"practice",pages)["status"],"revise")
        report=audit(plan,"practice",[first,second])
        self.assertEqual(report["issues"],[])
        self.assertEqual([b["page"] for b in report["located"]],[1,2])

    def test_the_printed_volume_and_explanation_are_not_interchangeable(self):
        from series_paper import audit
        u=self.first
        u.pop("model")
        u.pop("assembly")
        plan={**self.spec,"units":[u]}
        c=u["concepts"][0]
        reference=" ".join(c[k] for k in ("term","definition","form","authority","locator"))
        title=self.spec["title"]
        other="卷 2 / 共 3 册 "+title+" 01 / 知识归纳 "+u["title"]+" "+reference
        self.assertEqual(audit(plan,"learn",[other])["status"],"revise")
        body="卷 1 / 共 3 册 "+title+" 01 / 详细讲解 "+u["title"]+" "+u["lead"]+" "+reference
        b=u["bridge"]
        explanation=" ".join([c["plain"],c["event"],b["need"],*b["basics"],b["use"],b["result"],u["takeaway"],u["question"]])
        self.assertEqual(audit(plan,"learn",[body,explanation])["status"],"read_pages")
        for lost in [c["plain"],c["event"],b["use"],b["basics"][0]]:
            self.assertEqual(audit(plan,"learn",[body,explanation.replace(lost,"")])["status"],"revise")

    def test_same_action_labels_are_distinct_in_required_links(self):
        for unit in self.spec["units"]:
            unit["work"]["steps"][0]["action"]="输入公式"
        self.last["work"]["steps"][1]["requires"]=["measure","balance"]
        self.render()
        page=fromstring((self.out/"03-practice.html").read_text("utf8"))
        links=page.get_element_by_id("op-solve").xpath(".//*[@data-required]//a")
        self.assertEqual([a.get("href") for a in links],["#op-measure","#op-balance"])
        self.assertEqual(len({a.text_content() for a in links}),2)
        for a,key in zip(links,["C1","E3"]):
            self.assertIn(key,a.text_content())
            self.assertIn("输入公式",a.text_content())

    def test_application_only_unit_links_to_definition_in_both_books(self):
        second=self.last
        second.pop("concepts")
        second["applies"]=["力臂"]
        self.render()
        data=json.loads((self.out/"reading.json").read_text("utf8"))["units"][1]
        self.assertNotIn("concepts",data)
        self.assertEqual(data["applies"],["力臂"])
        for name in ("01-learn.html","02-recall.html"):
            book=fromstring((self.out/name).read_text("utf8"))
            self.assertEqual(len(book.xpath('//*[@data-core]')),1)
            back=book.xpath('//*[@id="unit-moment"]//*[@data-applies]//a')[0]
            self.assertIn("力臂",back.text_content())
            self.assertEqual(book.get_element_by_id(back.get("href")[1:]).get("data-core"),"力臂")

    def test_do_not_invent_or_reference_future_or_duplicate_concepts(self):
        for value in (["力矩"],["力臂","力臂"],[],["未知"]):
            self.last["applies"]=value
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.render()
            self.assertFalse(self.out.exists())

    def test_physics_recall_states_exact_constraints_and_variable_input(self):
        for q,keys in [(self.first['question'],["水平","向右","竖直"]),
                       (self.last['question'],["水平","竖直","固定","不再限"])]:
            for key in keys:
                self.assertIn(key,q)
        examples=" ".join(s["note"]+s["expect"] for s in self.first["work"]["steps"])
        self.assertTrue(all(k in examples for k in ("20","32","10","12")))

    def test_missing_prerequisite_in_print_needs_revision(self):
        from series_paper import audit
        del self.first["work"]["steps"][2:]
        one,two=self.first["work"]["steps"]
        def block(n,op):
            return f"{n:02d} "+op["at"]+" "+" ".join(op[k] for k in ("action","code","note","expect","ifWrong") if k in op)
        plan={**self.spec,"units":[self.first]}
        first=self.setup_text()+block(1,one)
        bad=block(2,two)
        good=bad.replace(two["note"],two["whyFirst"]+" 先看 01 节 · 01 步 · C1 · "+one["action"]+" "+two["note"])
        self.assertEqual(audit(plan,"practice",[first+bad])["status"],"revise")
        self.assertEqual(audit(plan,"practice",[first+good])["status"],"read_pages")
        for changed in ("=ABS(B1-A1)+1","-=ABS(B1-A1)","=ABS(B1-A1) × 10"):
            bad=first.replace(one["code"],changed)
            with self.subTest(changed=changed):
                result=audit(plan,"practice",[bad+good])
                self.assertTrue(any(item["group"]=="arm/measure" for item in result["issues"]))
        self.assertEqual(audit(plan,"practice",[first+good.replace("01 步 · C1","02 步 · B1")])["status"],"revise")
        self.assertEqual(audit(plan,"practice",[first.replace(self.first["work"]["setting"],""),good])["status"],"revise")
        self.assertEqual(audit(plan,"practice",[first+good[:15],good[15:]])["status"],"revise")

    def test_picture_must_stay_with_its_reading_instruction_and_conclusion(self):
        from series_paper import audit
        u=self.first
        m=u["model"]
        center=" ".join(m["spec"][k] for k in ("title","question","limit"))
        split=audit(self.spec,'learn',[self.heading("learn")+m["before"]+" "+center,m["after"]])
        self.assertIn({"group":"arm/model","issue":"split"},split["issues"])
        joined=audit(self.spec,'learn',[self.heading("learn")+m["before"]+" "+center+" "+m["after"]])
        self.assertFalse(any(q["group"]=="arm/model" for q in joined["issues"]))

    def test_before_after_reads_rows_and_rejects_broken_tables(self):
        from series_paper import audit
        stages=[{"title":"同一站的两次记录","columns":["站点","时刻","雨量（mm）"],"records":[["甲","08","0"],["甲","09","3"]],"read":"两行都是甲，时刻不同。"},{"title":"合并成一行","columns":["站点","合计（mm）"],"records":[["甲","3"]],"read":"合计是 3 毫米，零也参加了相加。"}]
        first,last=stages
        for invalid in [[first], [first, first], [first, dict(last, read="")],
                        [first, dict(last, records=[["甲"]])],
                        [first, dict(last, columns=["站点","站点"])]]:
            self.first["stages"]=invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.render()
        self.first["stages"]=stages
        self.render()
        page=fromstring((self.out/"01-learn.html").read_text("utf8"))
        self.assertEqual(page.xpath("//*[@data-stage]//caption/text()"),[s["title"] for s in stages])
        self.assertEqual(page.xpath("//*[@data-stage]//tbody/tr/th/text()"),["甲","甲","甲"])
        text=page.get_element_by_id("unit-arm").text_content()
        b=self.first["bridge"]
        self.assertLess(text.index(b["basics"][-1]),text.index(first["title"]))
        self.assertLess(text.index(last["read"]),text.index(b["use"]))
        def check(block):
            doc=[self.heading("learn")+block, last["read"]]
            return [k for k in audit(self.spec,"learn",doc)["issues"] if k["group"].startswith("arm/stage-")]
        block=" ".join(s["title"]+" "+" ".join(s["columns"])+" "+" ".join(
            cell for row in s["records"] for cell in row)+" "+s["read"] for s in stages)
        self.assertEqual(check(block),[])
        self.assertTrue(check(block.replace("09 3","09 33")))
        for altered in ("0 93","093","09  33"):
            with self.subTest(altered=altered):
                self.assertTrue(check(block.replace("09 3",altered)))
        self.assertEqual(check(block.replace("09 3","09   3")),[])
        self.assertIn({"group":"arm/stage-2","issue":"split"},check(block.removesuffix(last["read"])))

    def test_single_column_snapshot_keeps_the_only_real_field(self):
        self.first["stages"]=[
            dict(title="参加测量的人",columns=["编号"],records=[["甲"],["乙"]],read="名册里只有编号。"),
            dict(title="收到的读数",columns=["编号","长度（厘米）"],records=[["甲","5"]],read="还差乙的读数。")]
        self.render()
        doc=fromstring((self.out/"01-learn.html").read_text("utf8"))
        self.assertEqual(doc.xpath('//*[@data-stage="1"]//thead//th/text()'),["编号"])
        self.assertEqual(doc.xpath('//*[@data-stage="1"]//tbody//th/text()'),["甲","乙"])

    def test_moving_one_digit_between_cells_changes_the_printed_table(self):
        from series_paper import audit
        self.first["work"]["records"][0][1:]=["09","3"]
        plan={**self.spec,"units":[self.first]}
        def check(text):
            return [i for i in audit(plan,"practice",[text])["issues"] if i["group"]=="arm/setup"]
        text=self.setup_text()
        self.assertEqual(check(text),[])
        self.assertTrue(check(text.replace("09 3","0 93")))
        self.assertTrue(check(text.rstrip()+"0 "))
        self.first["contrast"][0][1:]=["09","3"]
        body=self.heading("recall")+" ".join(v for r in self.first["contrast"] for v in r)
        def recall(text):
            return [i for i in audit(plan,"recall",[text])["issues"] if i["group"]=="arm/contrast"]
        self.assertEqual(recall(body),[])
        self.assertTrue(recall(body.replace("09 3","093")))
        self.assertTrue(recall(body+"0"))

    def test_duplicates_rejected(self):
        self.job.write_text('{"title":"甲","title":"乙"}', encoding='utf8')
        with self.assertRaisesRegex(ValueError,'duplicate'):
            series.build(self.job,self.out)
