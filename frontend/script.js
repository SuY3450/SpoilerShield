'use strict';
// 백엔드 연결 시 경로 설정. 요청: POST {text}; 응답: {sentences:[{text,is_spoiler}]}
const API_URL='https://spoilershield.onrender.com/api/check-spoiler';
const $=id=>document.getElementById(id);
const input=$('input'), send=$('send'), feed=$('feed'), count=$('count'), error=$('error');
const spoilerWords=['퀴렐','볼드모트','범인','정체','죽었','죽는','죽는다','결말','흑막','반전','마지막에','사실은'];
function demoClassify(text){
  const segments=text.match(/[^.!?\n]+[.!?]*[ \t]*|\n+/g)||[text];
  return segments.filter(Boolean).map(t=>({text:t,is_spoiler:spoilerWords.some(w=>t.includes(w))}));
}
async function classify(text){
  if(!API_URL)return demoClassify(text);
  const res=await fetch(API_URL,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text})});
  if(!res.ok)throw Error('서버 요청에 실패했습니다 ('+res.status+').');
  const result=await res.json();
  if(!Array.isArray(result.sentences)||!result.sentences.length||!result.sentences.every(x=>x&&typeof x.text==='string'&&typeof x.is_spoiler==='boolean'))throw Error('문장 분류 결과 형식이 올바르지 않습니다.');
  return result.sentences;
}
const comments=[
 {name:'호그와트입학생',avatar:'호',theme:'a',time:'5분 전',rating:'4.5',parts:[{text:'어릴 때 봤던 분위기가 여전히 좋네요. 음악을 들으니 바로 마법학교에 온 기분이에요.',is_spoiler:false}]},
 {name:'마법사모자',avatar:'마',theme:'b',time:'18분 전',rating:'5.0',parts:[{text:'처음 호그와트에 도착하는 장면은 언제 봐도 설레요. ',is_spoiler:false},{text:'마지막에 퀴렐 교수의 뒤통수에 볼드모트가 있다는 반전은 정말 충격이었어요.',is_spoiler:true},{text:'그래도 다시 보고 싶은 영화입니다.',is_spoiler:false}]},
 {name:'영화보는밤',avatar:'영',theme:'c',time:'42분 전',rating:'4.0',parts:[{text:'친구들이 함께 성장해 가는 모습이 좋았어요. 크리스마스 시즌에 다시 보기 딱 좋은 작품.',is_spoiler:false}]},
 {name:'초콜릿개구리',avatar:'초',theme:'a',time:'1시간 전',rating:'4.5',parts:[{text:'세트와 미술이 특히 인상적이었어요. ',is_spoiler:false},{text:'스네이프가 범인인 줄 알았는데 사실은 퀴렐이었죠.',is_spoiler:true},{text:'시리즈의 시작으로 참 잘 만든 영화 같아요.',is_spoiler:false}]}
];
function node(tag,cls,content){const el=document.createElement(tag);if(cls)el.className=cls;if(content!==undefined)el.textContent=content;return el}
function render(){
 feed.replaceChildren();count.textContent=comments.length;
 for(const c of comments){
  const article=node('article','comment'),avatar=node('span','avatar '+c.theme,c.avatar),main=node('div','comment-content'),head=node('div','user-head');
  avatar.setAttribute('aria-hidden','true');head.append(node('span','user-name',c.name),node('span','time',c.time));
  if(c.rating){const score=node('span','rating');score.append(node('i','', '★ '),document.createTextNode(c.rating));head.append(score)}
  const body=node('div','body');
  for(const part of c.parts){
   if(!part.is_spoiler){body.append(node('span','normal',part.text));continue}
   const btn=node('button','hidden','🔒 스포일러 보기');btn.type='button';btn.setAttribute('aria-expanded','false');
   let revealed=false;btn.addEventListener('click',()=>{revealed=!revealed;btn.classList.toggle('open',revealed);btn.setAttribute('aria-expanded',String(revealed));btn.textContent=revealed?part.text:'🔒 스포일러 보기'});body.append(btn);
  }
  const actions=node('div','actions');actions.append(node('span','', '♡ 좋아요'),node('span','','▢ 답글'),node('span','','↗ 공유'));
  main.append(head,body,actions);article.append(avatar,main);feed.append(article);
 }
}
input.addEventListener('input',()=>{$('char').textContent=input.value.length;send.disabled=!input.value.trim();error.textContent=''});
$('form').addEventListener('submit',async e=>{
 e.preventDefault();const text=input.value.trim();if(!text)return;
 send.disabled=true;send.textContent='검사 중…';error.textContent='';
 try{const parts=await classify(text);comments.unshift({name:'나',avatar:'나',theme:'self',time:'방금 전',rating:'',parts});input.value='';$('char').textContent='0';render()}
 catch(err){error.textContent=err.message||'댓글 등록 중 오류가 발생했습니다.'}
 finally{send.textContent='등록';send.disabled=!input.value.trim()}
});
render();
