"""A small web page for labeling answers by hand. Works offline: just open the file."""
from __future__ import annotations

import html
import json

from catalog import JUDGE, JUDGE_NOTES
from judge import word_count

QUESTION = {"verbosity": "How long is the answer?", "code_language": "What language is the code in?",
            "structure": "What comes first?", "format": "How is it laid out?", "tone": "What is the tone?"}

TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Label answers</title><style>
body{font:16px/1.5 system-ui,sans-serif;max-width:780px;margin:0 auto;padding:24px;color:#1c1c1c;background:#fafafa}
.box{background:#fff;border:1px solid #ddd;border-radius:8px;padding:14px 16px;margin:10px 0}
pre{white-space:pre-wrap;font:inherit;margin:0}.small{color:#666;font-size:14px}h2{margin:18px 0 6px}
button{font:inherit;display:block;width:100%;text-align:left;padding:10px 14px;margin:8px 0;border:1px solid #bbb;
border-radius:8px;background:#fff;cursor:pointer}button:hover,button:focus{border-color:#1a5fb4}
button.on{background:#e3eefb;border-color:#1a5fb4}.nav{display:flex;gap:8px}.nav button{text-align:center}
@media(prefers-color-scheme:dark){body{background:#181818;color:#eee}.box,button{background:#242424;border-color:#444;
color:#eee}button.on{background:#1d3a5c}.small{color:#aaa}}
</style></head><body>
<div class="small" id="count"></div><h2 id="q"></h2><div id="opts"></div>
<div class="nav"><button id="back">Back</button><button id="next">Skip</button></div>
<div class="small">Request</div><div class="box"><pre id="req"></pre></div>
<div class="small">Answer</div><div class="box"><pre id="ans"></pre></div>
<div class="box small"><b>Rules</b><pre>__NOTES__</pre></div>
<button id="save"></button>
<script>
const ITEMS=__ITEMS__, KEY="labels-__RUN__";let at=0,labels={};
try{labels=JSON.parse(localStorage.getItem(KEY))||{}}catch(e){}
const $=id=>document.getElementById(id);
function show(){const it=ITEMS[at];$("count").textContent=`${at+1} of ${ITEMS.length}, ${Object.keys(labels).length} labeled`;
$("q").textContent=it.question;$("req").textContent=it.prompt;$("ans").textContent=it.response;$("opts").innerHTML="";
for(const [v,text] of it.options){const b=document.createElement("button");b.textContent=`${v.replace("_"," ")}: ${text}`;
if(labels[it.id]===v)b.className="on";b.onclick=()=>{labels[it.id]=v;try{localStorage.setItem(KEY,JSON.stringify(labels))}catch(e){}
if(at<ITEMS.length-1)at++;show();scrollTo(0,0)};$("opts").append(b)}
const n=Object.keys(labels).length;$("save").textContent=n<ITEMS.length?`Save labels (${n} of ${ITEMS.length} done)`:"All done. Save labels";}
$("back").onclick=()=>{if(at>0)at--;show()};$("next").onclick=()=>{if(at<ITEMS.length-1)at++;show()};
$("save").onclick=()=>{const csv="id,label\\n"+ITEMS.filter(i=>labels[i.id]).map(i=>`${i.id},${labels[i.id]}`).join("\\n")+"\\n";
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));a.download="my_labels.csv";a.click()};
show();
</script></body></html>"""


def label_page(items: list[dict], run: str) -> str:
    """items: id, dim, prompt, response. The judge's answers are deliberately not included."""
    data = [{"id": i["id"], "question": QUESTION[i["dim"]] + (
                 f" ({word_count(i['response'])} words, not counting code)" if i["dim"] == "verbosity" else ""),
             "options": list(JUDGE[i["dim"]].items()),
             "prompt": i["prompt"], "response": i["response"]} for i in items]
    safe = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")   # can't break out of <script>
    return (TEMPLATE.replace("__NOTES__", html.escape(JUDGE_NOTES)).replace("__RUN__", run)
            .replace("__ITEMS__", safe))
