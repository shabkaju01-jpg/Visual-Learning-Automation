#!/usr/bin/env python3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from datetime import datetime
import json,re,html,subprocess,shutil

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"output"
def slug(s): return re.sub(r"[^a-zA-Z0-9]+","-",str(s)).strip("-").lower()[:70] or "topic"
def e(s): return html.escape(str(s or ""))
def make_html(p,folder):
 c=p["content"]
 cards="".join('<article><h3>'+e(x.get("title"))+'</h3><p>'+e(x.get("explanation"))+'</p><small>Example: '+e(x.get("example"))+'</small></article>' for x in c["key_concepts"])
 steps="".join('<div class="step"><b>'+str(i+1)+'. '+e(x.get("title"))+'</b><p>'+e(x.get("description"))+'</p></div>' for i,x in enumerate(c["workflow_steps"]))
 takes="".join("<li>"+e(x)+"</li>" for x in c["takeaways"])
 qs="".join("<li>"+e(x)+"</li>" for x in c["interview_questions"])
 imgs="".join('<article><h3>Image prompt '+str(i+1)+'</h3><p>'+e(x)+'</p></article>' for i,x in enumerate(c["illustration_prompts"]))
 diagram='<img class="diagram" src="architecture.svg">' if (folder/"architecture.svg").exists() else '<pre>'+e(c["mermaid_diagram"])+'</pre>'
 return """<!doctype html><html><head><meta charset="utf-8"><title>"""+e(c["title"])+"""</title><style>
@page{size:16in 9in;margin:0}*{box-sizing:border-box}body{margin:0;font-family:Arial,sans-serif;color:#172033;background:#f4f7fb}
.sheet{width:1600px;min-height:900px;padding:34px 44px;margin:auto;background:linear-gradient(135deg,#f8fbff,#eef2ff)}
header{display:flex;justify-content:space-between;border-bottom:3px solid #d9e3f3;padding-bottom:16px}h1{font-size:44px;margin:0 0 7px;color:#172554}.subtitle{font-size:20px;color:#475569;margin:0}
.pill{background:#dbeafe;color:#1d4ed8;padding:9px 15px;border-radius:20px;height:max-content;font-weight:bold}
.objective{margin:15px 0;padding:13px 17px;background:#e0f2fe;border-left:6px solid #0284c7;border-radius:9px;font-size:17px}.intro{font-size:15px;line-height:1.4}
h2{color:#1e3a8a;font-size:22px;margin:14px 0 9px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}
article{background:white;border:1px solid #dbe3ef;border-radius:10px;padding:12px}article h3{margin:0 0 6px;color:#1d4ed8;font-size:16px}article p{font-size:12px;line-height:1.35;margin:0 0 5px}small{font-size:10px;color:#475569}
.diagram-wrap{background:white;border:1px solid #dbe3ef;border-radius:10px;padding:9px;text-align:center}.diagram{max-width:100%;max-height:270px;object-fit:contain}pre{font-size:11px;text-align:left;white-space:pre-wrap}
.steps{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}.step{background:#eff6ff;border-radius:8px;padding:10px;font-size:12px}.step p{margin:5px 0 0;line-height:1.3}
.bottom{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:11px}.bottom section{background:white;border:1px solid #dbe3ef;border-radius:9px;padding:9px 14px}li{font-size:12px;margin:4px 0}
.example{margin-top:10px;padding:10px 13px;background:#ecfdf5;border-left:5px solid #10b981;border-radius:8px;font-size:13px}.footer{text-align:right;color:#64748b;font-size:10px;margin-top:10px}
</style></head><body><main class="sheet"><header><div><h1>"""+e(c["title"])+"""</h1><p class="subtitle">"""+e(c["subtitle"])+"""</p></div><span class="pill">"""+e(p.get("level","Beginner–Intermediate"))+"""</span></header>
<div class="objective"><b>Learning objective:</b> """+e(c["learning_objective"])+"""</div><p class="intro">"""+e(c["introduction"])+"""</p>
<h2>1. Main architecture</h2><div class="diagram-wrap">"""+diagram+"""</div>
<h2>2. Key concepts</h2><div class="grid">"""+cards+"""</div>
<h2>3. How it works</h2><div class="steps">"""+steps+"""</div>
<div class="example"><b>Real-world example:</b> """+e(c["real_world_example"])+"""</div>
<div class="bottom"><section><h2>Key takeaways</h2><ul>"""+takes+"""</ul></section><section><h2>Interview revision</h2><ol>"""+qs+"""</ol></section></div>
<h2>4. Illustration prompts</h2><div class="grid">"""+imgs+"""</div><div class="footer">Generated locally · Review technical accuracy before publication</div></main></body></html>"""
def build(p):
 if not isinstance(p,dict) or not p.get("topic") or not isinstance(p.get("content"),dict): raise ValueError("Request must include topic and content object")
 c=p["content"]; required=["title","subtitle","learning_objective","introduction","key_concepts","workflow_steps","real_world_example","takeaways","interview_questions","mermaid_diagram","illustration_prompts"]
 miss=[k for k in required if k not in c]
 if miss: raise ValueError("Missing fields: "+", ".join(miss))
 folder=OUT/(slug(p["topic"])+"-"+datetime.now().strftime("%Y%m%d-%H%M%S")); folder.mkdir(parents=True); (folder/"assets").mkdir()
 (folder/"learning_content.json").write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding="utf-8")
 (folder/"architecture.mmd").write_text(str(c["mermaid_diagram"]),encoding="utf-8")
 md="# "+str(c["title"])+"\n\n## Objective\n"+str(c["learning_objective"])+"\n\n## Introduction\n"+str(c["introduction"])+"\n\n## Key concepts\n"
 for x in c["key_concepts"]: md+="\n### "+str(x.get("title","Concept"))+"\n"+str(x.get("explanation",""))+"\n\nExample: "+str(x.get("example",""))+"\n"
 md+="\n## Workflow\n"+"\n".join(str(i+1)+". **"+str(x.get("title","Step"))+"** — "+str(x.get("description","")) for i,x in enumerate(c["workflow_steps"]))
 md+="\n\n## Real-world example\n"+str(c["real_world_example"])+"\n\n## Takeaways\n"+"\n".join("- "+str(x) for x in c["takeaways"])
 md+="\n\n## Interview questions\n"+"\n".join(str(i+1)+". "+str(x) for i,x in enumerate(c["interview_questions"]))
 (folder/"explanations.md").write_text(md,encoding="utf-8")
 (folder/"illustration_prompts.md").write_text("# Gemini illustration prompts\n\n"+"\n\n".join("## Prompt "+str(i+1)+"\n"+str(x) for i,x in enumerate(c["illustration_prompts"])),encoding="utf-8")
 r={"status":"completed","folder":str(folder),"files":["learning_content.json","explanations.md","architecture.mmd","illustration_prompts.md"],"rendered":{},"warnings":[]}
 m=shutil.which("mmdc")
 if not m:
  local_mmdc=ROOT/"node_modules"/".bin"/"mmdc.cmd"
  local_mmdc_nix=ROOT/"node_modules"/".bin"/"mmdc"
  if local_mmdc.exists() or local_mmdc_nix.exists(): m=str(local_mmdc) if local_mmdc.exists() else str(local_mmdc_nix)
  elif shutil.which("npx"): m=None; _use_npx=True
  else: _use_npx=False
 else: _use_npx=False
 if not m and locals().get("_use_npx"):
  try:
   x=subprocess.run(["npx","mmdc","-i",str(folder/"architecture.mmd"),"-o",str(folder/"architecture.svg"),"-b","white"],capture_output=True,text=True,timeout=120)
   r["rendered"]["architecture_svg"]=x.returncode==0
   if x.returncode==0:
    svg=folder/"architecture.svg"
    if svg.exists() and svg.stat().st_size>0 and b"<svg" in svg.read_bytes():r["files"].append("architecture.svg")
    else:r["rendered"]["architecture_svg"]=False;r["warnings"].append("SVG generation produced invalid output")
   else:r["warnings"].append("Mermaid error (npx): "+x.stderr[-350:])
  except Exception as ex:r["rendered"]["architecture_svg"]=False;r["warnings"].append("npx mmdc failed: "+str(ex))
 elif m:
  try:
   x=subprocess.run([m,"-i",str(folder/"architecture.mmd"),"-o",str(folder/"architecture.svg"),"-b","white"],capture_output=True,text=True,timeout=120)
   r["rendered"]["architecture_svg"]=x.returncode==0
   if x.returncode==0:
    svg=folder/"architecture.svg"
    if svg.exists() and svg.stat().st_size>0 and b"<svg" in svg.read_bytes():r["files"].append("architecture.svg")
    else:r["rendered"]["architecture_svg"]=False;r["warnings"].append("SVG generation produced invalid output")
   else:r["warnings"].append("Mermaid error: "+x.stderr[-350:])
  except Exception as ex:r["rendered"]["architecture_svg"]=False;r["warnings"].append("mmdc failed: "+str(ex))
 else:r["rendered"]["architecture_svg"]=False;r["warnings"].append("mmdc not installed; source .mmd saved")
 (folder/"index.html").write_text(make_html(p,folder),encoding="utf-8")
 if "index.html" not in r["files"]:r["files"].append("index.html")
 node=shutil.which("node")
 if node and (ROOT/"node_modules"/"playwright").exists():
  try:
   x=subprocess.run([node,str(ROOT/"render.js"),str(folder/"index.html"),str(folder/"infographic.png"),str(folder/"infographic.pdf")],capture_output=True,text=True,timeout=180)
   r["rendered"]["png_pdf"]=x.returncode==0
   if x.returncode==0:
    png,pdf=folder/"infographic.png",folder/"infographic.pdf"
    files_ok=png.exists() and png.stat().st_size>0 and pdf.exists() and pdf.stat().st_size>0
    if files_ok:r["files"]+=["infographic.png","infographic.pdf"]
    else:r["rendered"]["png_pdf"]=False;r["warnings"].append("Playwright produced invalid output")
   else:r["warnings"].append("Playwright error: "+x.stderr[-350:])
  except Exception as ex:r["rendered"]["png_pdf"]=False;r["warnings"].append("render.js failed: "+str(ex))
 else:r["rendered"]["png_pdf"]=False;r["warnings"].append("Playwright not installed; open HTML and print to PDF")
 if r["warnings"]:r["status"]="completed_with_warnings"
 return r
class H(BaseHTTPRequestHandler):
 def sendj(self,code,obj):
  b=json.dumps(obj,ensure_ascii=False).encode();self.send_response(code);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):
  self.sendj(200,{"status":"ok","service":"vlas-builder","output":str(OUT)}) if self.path=="/health" else self.sendj(404,{"error":"Not found"})
 def do_POST(self):
  if self.path=="/build":
   try:
    n=int(self.headers.get("Content-Length","0"))
    if n<1 or n>2000000:raise ValueError("Body must be 1 byte to 2 MB")
    self.sendj(200,build(json.loads(self.rfile.read(n).decode("utf-8"))))
   except Exception as ex:self.sendj(400,{"status":"error","error":str(ex)})
  elif self.path=="/review/collect":
   try:
    n=int(self.headers.get("Content-Length","0"))
    if n<1 or n>1000000:raise ValueError("Body must be 1 byte to 1 MB")
    body=json.loads(self.rfile.read(n).decode("utf-8"))
    phase_id=body.get("phase_id","")
    execution_id=body.get("execution_id","")
    if not phase_id or not execution_id:raise ValueError("phase_id and execution_id are required")
    scripts_dir=ROOT/"automation"/"scripts"
    r=subprocess.run([__import__("sys").executable,str(scripts_dir/"collect_artifacts.py"),"--phase",phase_id,"--execution-id",execution_id],capture_output=True,text=True,cwd=str(ROOT),timeout=120)
    if r.returncode!=0:raise RuntimeError(r.stderr[-500:] or "collect_artifacts failed")
    out=r.stdout.strip()
    # Find the JSON portion (last {...} block)
    import re as _re
    m=_re.search(r'\{.*\}',out,_re.DOTALL)
    self.sendj(200,json.loads(m.group(0)) if m else {"status":"completed","output":out})
   except Exception as ex:self.sendj(400,{"status":"error","error":str(ex)})
  elif self.path=="/review/analyze":
   try:
    n=int(self.headers.get("Content-Length","0"))
    if n<1 or n>1000000:raise ValueError("Body must be 1 byte to 1 MB")
    body=json.loads(self.rfile.read(n).decode("utf-8"))
    phase_id=body.get("phase_id","")
    execution_id=body.get("execution_id","")
    if not phase_id or not execution_id:raise ValueError("phase_id and execution_id are required")
    import os as _os
    live_mode=_os.environ.get("REVIEW_LIVE_MODE","0")=="1"
    scripts_dir=ROOT/"automation"/"scripts"
    # Run review client
    rc_args=[__import__("sys").executable,str(scripts_dir/"review_client.py"),"--execution-id",execution_id,"--phase",phase_id]
    if not live_mode:rc_args.append("--dry-run")
    r=subprocess.run(rc_args,capture_output=True,text=True,cwd=str(ROOT),timeout=300)
    if r.returncode!=0:raise RuntimeError(r.stderr[-500:] or "review_client failed")
    # Run review engine
    re_args=[__import__("sys").executable,str(scripts_dir/"review_engine.py"),"--execution-id",execution_id,"--phase",phase_id]
    r2=subprocess.run(re_args,capture_output=True,text=True,cwd=str(ROOT),timeout=60)
    if r2.returncode!=0:raise RuntimeError(r2.stderr[-500:] or "review_engine failed")
    out=r2.stdout.strip()
    import re as _re
    m=_re.search(r'\{.*\}',out,_re.DOTALL)
    self.sendj(200,json.loads(m.group(0)) if m else {"status":"completed","output":out})
   except Exception as ex:self.sendj(400,{"status":"error","error":str(ex)})
  else:self.sendj(404,{"error":"Not found"})
 def log_message(self,fmt,*args):print("[builder] "+(fmt%args))
if __name__=="__main__":
 OUT.mkdir(exist_ok=True);print("VLAS builder listening at http://127.0.0.1:8765");HTTPServer(("127.0.0.1",8765),H).serve_forever()
