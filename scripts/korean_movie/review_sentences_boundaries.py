
import csv
import io
import json
import re
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

BASE = Path(__file__).resolve().parent
SOURCE = BASE / "sentence_boundary_candidates.csv"
EDITS = BASE / "sentence_boundary_edits.jsonl"
PORT = 8765

if not SOURCE.exists():
    raise SystemExit(f"파일을 찾을 수 없습니다: {SOURCE}")

with SOURCE.open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

items = {}
order = []

for row in rows:
    rid = str(row["review_id"])
    if rid in items:
        raise ValueError(f"중복 review_id: {rid}")
    items[rid] = row
    order.append(rid)

saved = {}
if EDITS.exists():
    with EDITS.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                entry = json.loads(line)
                if entry["review_id"] in items:
                    saved[entry["review_id"]] = entry

lock = threading.Lock()

PAGE = r"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>문장 경계 통합 검토</title>
<style>
:root{font-family:system-ui,-apple-system,sans-serif;
color:#24272b;background:#f5f6f8}
*{box-sizing:border-box}
body{max-width:1050px;margin:24px auto;padding:0 16px}
h1{font-size:24px;margin:0 0 6px}
small,.muted{color:#68707b}
.panel{background:white;border:1px solid #e1e4e8;
border-radius:12px;padding:19px;margin:14px 0}
.controls{display:flex;gap:9px;flex-wrap:wrap;align-items:center}
button,select,input{font:inherit;padding:9px;border:1px solid #ccd2d9;
border-radius:7px;background:white}
button{cursor:pointer}
button:hover{background:#edf2f7}
.primary{background:#1769cc;color:white;border-color:#1769cc}
.primary:hover{background:#1057ac}
textarea{display:block;width:100%;font:15px/1.7 system-ui;
padding:12px;border:1px solid #ccd2d9;border-radius:8px;
resize:vertical;min-height:100px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;
font:15px/1.8 system-ui;margin:7px 0}
label{font-weight:600;display:block;margin:14px 0 7px}
.pill{background:#eaf2ff;padding:3px 8px;
border-radius:99px;font-size:12px}
.row{display:flex;justify-content:space-between;gap:12px;
align-items:center;flex-wrap:wrap}
.note{font-size:13px;color:#68707b;line-height:1.6}
#message{font-size:13px;color:#1769cc}
@media(max-width:600px){body{margin:12px auto}.panel{padding:13px}}
</style>
</head>
<body>
<h1>문장 경계 통합 검토</h1>
<p class="muted">마침표 보정 오류와 KSS 문장 분리 오류를 함께 검토합니다.</p>

<div class="panel">
 <div class="controls">
  <select id="reason"><option value="">모든 오류 유형</option></select>
  <select id="status">
   <option value="">전체</option>
   <option value="UNREVIEWED">미검토</option>
   <option value="KEEP">KEEP</option>
   <option value="FIX">FIX</option>
   <option value="UNCERTAIN">UNCERTAIN</option>
  </select>
  <button id="prev">이전</button>
  <button id="next">다음</button>
  <a href="/export" target="_blank"><button>결과 CSV 내보내기</button></a>
 </div>
 <p id="progress" class="note"></p>
</div>

<div class="panel">
 <div class="row">
  <strong id="rid"></strong>
  <span id="reasons" class="pill"></span>
 </div>
 <p id="meta" class="note"></p>

 <label>원본 리뷰 (읽기 전용)</label>
 <pre id="original"></pre>

 <label>현재 KSS 분리 결과 (읽기 전용)</label>
 <pre id="current"></pre>

 <label for="corrected_text">수정한 리뷰 텍스트</label>
 <textarea id="corrected_text" rows="4"></textarea>
 <p class="note">마침표가 잘못 들어간 경우 여기에서 수정하세요.</p>

 <label for="corrected_sentences">최종 문장 구성</label>
 <textarea id="corrected_sentences" rows="7"></textarea>
 <p class="note">한 줄에 문장 하나씩 입력하세요.
 FIX 판정 시 위의 수정 텍스트와 문자 구성이 일치해야 합니다
 (공백 차이는 허용).</p>

 <label for="review_note">검토 메모</label>
 <textarea id="review_note" rows="2"
 placeholder="예: 단어 중간 마침표 제거, KSS 분리 합침"></textarea>

 <div class="controls" style="margin-top:18px">
  <button id="keep">KEEP · 정상</button>
  <button id="fix" class="primary">FIX · 수정 저장</button>
  <button id="uncertain">UNCERTAIN · 보류</button>
 </div>
 <p id="message"></p>
</div>

<script>
let metadata = [];
let filtered = [];
let position = 0;
let currentId = null;
const $ = id => document.getElementById(id);

function normalized(text){
 return text.replace(/\s/g,'');
}
function defaultSentences(text){
 return text.replace(/^\[\d+\]\s?/gm,'').trim();
}
function updateFilter(keepId=null){
 const reason=$('reason').value, status=$('status').value;
 filtered=metadata.filter(x=>
  (!reason || x.reasons.includes(reason)) &&
  (!status || (status==='UNREVIEWED'
   ? !x.decision : x.decision===status))
 );
 const idx=filtered.findIndex(x=>x.id===keepId);
 position=idx>=0?idx:Math.min(position,Math.max(0,filtered.length-1));
 $('progress').textContent=`전체 ${metadata.length}건 · 검토 완료 ${
  metadata.filter(x=>x.decision).length}건 · 현재 필터 ${
  filtered.length}건`;
}
async function loadItem(){
 if(!filtered.length){
  currentId=null;
  $('rid').textContent='해당 조건의 리뷰가 없습니다.';
  return;
 }
 const id=filtered[position].id;
 const res=await fetch('/api/item?id='+encodeURIComponent(id));
 const data=await res.json();
 currentId=id;
 const r=data.row, e=data.edit;
 $('rid').textContent=`${position+1}/${filtered.length} · review_id: ${id}`;
 $('reasons').textContent=r.risk_reasons;
 $('meta').textContent=`movie_id: ${r.movie_id} · 기존 리뷰 라벨: ${
  r.review_label} · 현재 문장 수: ${r.sentence_count}`;
 $('original').textContent=r.original_text;
 $('current').textContent=r.split_sentences;
 $('corrected_text').value=e?.corrected_text ?? r.original_text;
 $('corrected_sentences').value=e?.corrected_sentences ??
  defaultSentences(r.split_sentences);
 $('review_note').value=e?.review_note ?? '';
 $('message').textContent=e ? `저장된 판정: ${e.decision}` : '아직 검토하지 않음';
}
async function save(decision){
 if(!currentId)return;
 const correctedText=$('corrected_text').value.trim();
 const correctedSentences=$('corrected_sentences').value
   .split(/\r?\n/).map(s=>s.trim()).filter(Boolean).join('\n');
 if(decision==='FIX'){
  if(!correctedText || !correctedSentences){
   alert('수정 리뷰와 최종 문장을 모두 입력하세요.');return;
  }
  if(normalized(correctedText)!==
     normalized(correctedSentences)){
   alert('수정 리뷰 텍스트와 최종 문장의 문자 구성이 다릅니다. '
    +'두 필드를 일치시켜 주세요.');return;
  }
 }
 const response=await fetch('/api/save',{
  method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({
   review_id:currentId,decision,
   corrected_text:correctedText,
   corrected_sentences:correctedSentences,
   review_note:$('review_note').value
  })
 });
 if(!response.ok){
  alert('저장 실패: '+await response.text());return;
 }
 const entry=metadata.find(x=>x.id===currentId);
 entry.decision=decision;
 const oldIndex=position;
 updateFilter(currentId);
 // 현재 필터에서 저장된 리뷰가 빠진 경우에도 다음 후보로 이동
 if(!filtered.some(x=>x.id===currentId)){
  position=Math.min(oldIndex,Math.max(0,filtered.length-1));
 }else{
  position=Math.min(position+1,filtered.length-1);
 }
 await loadItem();
}
async function start(){
 const res=await fetch('/api/list');
 metadata=await res.json();
 const reasons=[...new Set(metadata.flatMap(x=>x.reasons))].sort();
 for(const reason of reasons){
  const op=document.createElement('option');
  op.value=reason;op.textContent=reason;
  $('reason').appendChild(op);
 }
 updateFilter();
 await loadItem();
}
$('reason').onchange=async()=>{position=0;updateFilter();await loadItem()};
$('status').onchange=async()=>{position=0;updateFilter();await loadItem()};
$('prev').onclick=async()=>{
 position=Math.max(0,position-1);await loadItem();
};
$('next').onclick=async()=>{
 position=Math.min(filtered.length-1,position+1);await loadItem();
};
$('keep').onclick=()=>save('KEEP');
$('fix').onclick=()=>save('FIX');
$('uncertain').onclick=()=>save('UNCERTAIN');
start().catch(e=>alert('불러오기 실패: '+e.message));
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def send_data(self, data, content_type="application/json"):
        body = (
            data.encode("utf-8") if isinstance(data, str)
            else json.dumps(data, ensure_ascii=False).encode("utf-8")
        )
        self.send_response(200)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            return self.send_data(PAGE, "text/html")

        if path == "/api/list":
            with lock:
                result = [
                    {
                        "id": rid,
                        "reasons": [
                            x for x in items[rid]["risk_reasons"].split(";")
                            if x
                        ],
                        "decision": saved.get(rid, {}).get("decision", "")
                    }
                    for rid in order
                ]
            return self.send_data(result)

        if path == "/api/item":
            rid = parse_qs(parsed.query).get("id", [""])[0]
            if rid not in items:
                return self.send_error(404)
            with lock:
                result = {"row": items[rid], "edit": saved.get(rid)}
            return self.send_data(result)

        if path == "/export":
            out = io.StringIO()
            fields = list(rows[0]) + [
                "corrected_text", "corrected_sentences"
            ]
            writer = csv.DictWriter(out, fieldnames=fields)
            writer.writeheader()
            with lock:
                for rid in order:
                    row = dict(items[rid])
                    entry = saved.get(rid, {})
                    row["boundary_decision"] = entry.get("decision", "")
                    row["review_note"] = entry.get("review_note", "")
                    row["corrected_text"] = entry.get("corrected_text", "")
                    row["corrected_sentences"] = entry.get(
                        "corrected_sentences", ""
                    )
                    writer.writerow(row)
            body = out.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header(
                "Content-Type", "text/csv; charset=utf-8"
            )
            self.send_header(
                "Content-Disposition",
                'attachment; filename="sentence_boundary_reviewed.csv"'
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(404)

    def do_POST(self):
        if self.path != "/api/save":
            return self.send_error(404)

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 100000:
                raise ValueError("잘못된 요청 크기")

            data = json.loads(
                self.rfile.read(length).decode("utf-8")
            )

            rid = str(data["review_id"])
            decision = data["decision"]

            if rid not in items:
                raise ValueError("존재하지 않는 review_id")

            if decision not in {"KEEP", "FIX", "UNCERTAIN"}:
                raise ValueError("잘못된 판정")

            entry = {
                "review_id": rid,
                "decision": decision,
                "corrected_text": str(
                    data.get("corrected_text", "")
                ),
                "corrected_sentences": str(
                    data.get("corrected_sentences", "")
                ),
                "review_note": str(data.get("review_note", ""))
            }

            if decision == "FIX":
                clean = lambda s: re.sub(r"\s+", "", s)
                if (
                    not entry["corrected_text"].strip()
                    or not entry["corrected_sentences"].strip()
                    or clean(entry["corrected_text"]) !=
                       clean(entry["corrected_sentences"])
                ):
                    raise ValueError("수정 텍스트와 문장이 불일치")

            with lock:
                with EDITS.open("a", encoding="utf-8") as f:
                    f.write(
                        json.dumps(entry, ensure_ascii=False) + "\n"
                    )
                saved[rid] = entry

            return self.send_data({"ok": True})

        except (ValueError, KeyError, json.JSONDecodeError) as e:
            self.send_error(400, str(e))


if __name__ == "__main__":
    print(f"후보 리뷰: {len(rows):,}개")
    print(f"이미 검토한 리뷰: {len(saved):,}개")
    print(f"검토 결과 저장: {EDITS.name}")
    print(f"브라우저 주소: http://127.0.0.1:{PORT}")

    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Timer(
        0.8,
        lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")
    ).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n검토 도구 종료")
    finally:
        server.server_close()
