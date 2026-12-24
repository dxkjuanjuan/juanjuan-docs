"""Print a static HTML draft in an isolated, offline Chromium context."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from lxml import html

PRINT = """
const {chromium}=require('playwright');
(async()=>{
  const browser=await chromium.launch({executablePath:process.argv[1] || undefined,
    headless:true,chromiumSandbox:true});
  try {
    const context=await browser.newContext({offline:true,javaScriptEnabled:false,
      serviceWorkers:'block'});
    await context.route('**/*',route=>route.abort());
    const page=await context.newPage();
    const source=require('node:fs').readFileSync(0, 'utf8');
    await page.setContent(source);
    await page.emulateMedia({media:'print'});
    if(!await page.locator("img").evaluateAll(imgs=>imgs.every(i=>i.complete&&i.naturalWidth>0)))
      throw Error('Unreadable image');
    process.stdout.write(await page.pdf({format:'A4',printBackground:true,preferCSSPageSize:true}));
  } finally { await browser.close(); }
})().catch(e=>{console.error(e.message);process.exitCode=1});
"""


def render(src, dest, browser, notes):
    if dest.suffix.lower() != ".pdf" or src.suffix.lower() not in (".html", ".htm"):
        raise ValueError("use input.html output.pdf")
    if dest.exists():
        raise ValueError("destination already exists")
    doc = html.document_fromstring(src.read_text(encoding="utf-8-sig"),
                                   parser=html.HTMLParser(no_network=True))
    # Only the packaged viewer is dispensable. Never execute scripts to print.
    template = Path(__file__).resolve().parents[1] / "assets/lesson.html"
    if template.is_file() and doc.xpath("//script"):
        base = html.document_fromstring(template.read_text(encoding="utf-8"))
        for tag in ("script", "dialog"):
            actual, fixed = doc.xpath("//" + tag), base.xpath("//" + tag)
            if len(actual) == len(fixed) == 1 and (
                    html.tostring(actual[0], with_tail=False) == html.tostring(fixed[0], with_tail=False)):
                actual[0].drop_tree()
    if doc.xpath("//script|//iframe|//object|//embed|//link|//base|//meta[@http-equiv]|//form"):
        raise ValueError("static HTML only, use a separate browser review for interactive material")
    if any(not u.startswith("data:image/") for u in doc.xpath("//@src")):
        raise ValueError("embedded images only")
    for item in doc.xpath("//details"):
        item.set("open", "")
    policy = """<meta charset="utf-8"><meta http-equiv="Content-Security-Policy"
              content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">"""
    if notes:
        policy += "<style>section::after{content:'';display:block;height:35mm;border-bottom:1px dotted #789}</style>"
    data = ("<!doctype html>" + policy + html.tostring(doc, encoding="unicode")).encode()
    node = shutil.which("node")
    if node is None:
        raise ValueError("Node.js not available")
    # Run only this module's fixed print program. The input stays on stdin.
    run = subprocess.run([node, "-e", PRINT, browser or ""], cwd=Path(__file__).resolve().parent,
                         input=data, capture_output=True, timeout=120)
    if run.returncode or not run.stdout.startswith(b"%PDF"):
        raise ValueError(run.stderr.decode("utf-8", errors="replace")[:400] or "PDF export failed")
    with dest.open("xb") as f:
        f.write(run.stdout)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("src", type=Path)
    cli.add_argument("dest", type=Path)
    cli.add_argument("--browser", help="trusted Chromium executable")
    cli.add_argument("--notes", action="store_true", help="leave room for handwriting")
    try:
        render(**vars(cli.parse_args()))
        print(json.dumps({"pending": ["page_review", "source_coverage"]}))
    except Exception as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(2)
