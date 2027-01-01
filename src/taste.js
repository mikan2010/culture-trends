const topics={music:'楽曲・アルバム',performers:'歌手・グループ',book:'書籍・漫画',author:'作家・漫画家'};
const area=u=>['artist','band'].includes(u.k)?'performers':u.k;
const cohort=Object.fromEntries(Object.keys(topics).map(key=>[key,arts.filter(([,u])=>area(u)===key)]));
const indexTags={};
for(const [key,list] of Object.entries(cohort)){
 let grouped=indexTags[key]=new Map();
 for(const [t,u] of list)for(const [dim,vals] of Object.entries(u.tags||{})){
  if(!grouped.has(dim))grouped.set(dim,new Map());
  const one=grouped.get(dim);
  for(const label of Object.keys(vals)){if(!one.has(label))one.set(label,[]);one.get(label).push(t)}
 }
}
const dimensionOrder=['ジャンル','題材','舞台','形式','作風・潮流','用途・関連','楽器・歌唱','活動形態','執筆分野','関連作のジャンル','関連作の題材','関連作の用途・関連','関連作の形式','歌手・演奏','作詞','作曲','著者','作画・挿絵','関連名義'];
let focusArea='music',dimension='ジャンル',periodWeeks=2,lastWeek=nw,tagSort='rise',chosenTag='',keyword='',hideBad=true,allLabels=false,broad=false;
let lens=calcLens(),backStack=[];
function calcLens(){
 let days=periodWeeks*7,offset=lastWeek*7-days;
 let valid=new Set(),before=0,after=0;
 for(let j=offset;j<offset+days;j++){
  if(hideBad&&(D.bad.includes(j)||D.bad.includes(j-days)))continue;
  before+=D.den[j-days];after+=D.den[j];valid.add(j)
 }
 const per=new Map();
 for(const [t,u] of arts){
  let a=0,b=0;
  for(const [i,pv] of u.points){
   if(i<offset&&valid.has(i+days))a+=pv;
   else if(valid.has(i))b+=pv
  }
  const x=before?100*a/before:0,y=after?100*b/after:0;
  per.set(t,{t,u,a,b,x,y,z:y-x})
 }
 return {per,before,after,used:valid.size,days,prior:range(offset-days,offset-1),now:range(offset,offset+days-1)}
}
const weekShares=ts=>Array.from({length:nw},(_,i)=>100*sum(ts.map(t=>D.units[t].values[i]))/sum(D.den.slice(i*7,i*7+7)));
function score(label,members){
 const a=members.map(t=>lens.per.get(t)),x=sum(a.map(v=>v.x)),y=sum(a.map(v=>v.y)),active=a.filter(v=>v.b>0);
 const leaders=a.filter(v=>v.z>0).sort((a,b)=>b.z-a.z);
 const falls=a.filter(v=>v.z<0).sort((a,b)=>a.z-b.z);
 const head=active.sort((a,b)=>b.b-a.b)[0];
 return {label,members,x,y,z:y-x,active:active.length,old:a.filter(v=>v.a>0).length,leaders,falls,head}
}
function sparkline(ts){
 const a=weekShares(ts),max=Math.max(.000001,...a),use=a.length<=16;
 const x=i=>12+294*(i/(nw-1)),y=v=>71-59*v/max;
 return '<svg class="sparkline" viewBox="0 0 318 98" role="img" aria-label="全日ベースの週間構成比。最大 '+P(Math.max(...a))+'"><line x1="10" x2="308" y1="71" y2="71" stroke="var(--rule)"/>'+
 a.map((v,i)=>D.bad.some(day=>Math.floor(day/7)===i)?'<rect x="'+(x(i)-6)+'" y="6" width="12" height="65" fill="var(--warnbg)"/>':'').join('')+
 '<polyline points="'+a.map((v,i)=>x(i)+','+y(v)).join(' ')+'" stroke="var(--accent)" fill="none" stroke-width="2.5" stroke-linejoin="round"/>'+
 a.map((v,i)=>'<circle cx="'+x(i)+'" cy="'+y(v)+'" r="'+(use?3:1.5)+'" fill="var(--accent)"><title>'+md(7*i)+'週 '+P(v)+'</title></circle>').join('')+
 [0,Math.floor(nw/2),nw-1].map((i,j)=>'<text x="'+x(i)+'" y="91" text-anchor="'+['start','middle','end'][j]+'" fill="var(--mut)" font-size="12">'+md(7*i)+'</text>').join('')+'</svg>'
}
const lensCaption=()=>lens.prior+' と '+lens.now+' を比較（各'+lens.used+'日）';
const pickTag=(dim,label,key)=>'<button class="chip tagpick" aria-label="'+E(dim)+'の'+E(label)+'を比較" data-dim="'+E(dim)+'" data-label="'+E(label)+'" data-area="'+key+'">'+E(label)+'</button>';
function jump(dim,label,key){
 if($('modal').open)$('modal').close();
 focusArea=key;dimension=dim;chosenTag=label;keyword='';allLabels=false;
 broad=false;if(location.hash!=='#taste')history.pushState(null,'','#taste');
 show(5);$('topicFocus')?.scrollIntoView({block:'start'})
}
function tagSummary(row){
 const {z,x,y,head,leaders,falls}=row;
 const main=z<0?falls[0]:leaders[0];
 let msg='この2期間に上位入りした記事がありません。';
 if(head||main){
  const top=head?article(head.t)+' が当期のこの分類の閲覧数の '+(100*head.y/y).toFixed(1)+'% を占めます。':'当期の上位入りはありません。';
  msg=top+(main?' 増減への寄与が最も大きい '+article(main.t)+' を除くと、差は '+sign(z-main.z,4)+' pt です。':'')
 }
 let breadth='';
 if(row.active===1&&row.old<=1&&new Set([...leaders,...falls].map(v=>v.t)).size===1)breadth='動きのあった記事は1件だけです。分類全体の流行と判断するには情報が限られます。';
 else if(z>0&&main&&z-main.z<=0)breadth='最大の寄与を除くと上昇は残りません。';
 else if(z>0&&leaders.length>1&&z-main.z>0)breadth='最大の寄与を除いても上昇が残ります。';
 return '<div class="between"><div><p class="muted">'+E(topics[focusArea])+'　／　'+E(dimension)+'</p><h2>'+E(row.label)+'</h2></div><button id="resetTag">一覧に戻る</button></div>'+
 '<div class="duo"><div><p class="lead">'+P(x)+' → '+P(y)+'　'+sign(z,4)+' pt</p><p>上位に入った記事は '+row.old+' 件から '+row.active+' 件に変化。寄与が増えた記事は '+leaders.length+' 件、減った記事は '+falls.length+' 件です。</p></div>'+
 '<div>'+sparkline(row.members)+'<p class="muted">全日を含む週別構成比。色付きの帯は注意日がある週です。</p></div></div>'+
 '<div class="call">'+msg+' <b>'+breadth+'</b></div><h3>変化に関係した記事</h3>'+rankedTitles(row.members)+
 '<p class="muted space">差の絶対値順に上位12件。各記事で作り手、関連する作品、タグの出典を確認できます。</p>'
}
function rankedTitles(ts){
 const records=ts.map(t=>lens.per.get(t)).sort((a,b)=>Math.abs(b.z)-Math.abs(a.z)||b.b-a.b||sum(b.u.values)-sum(a.u.values));
 return '<div class="results">'+records.slice(0,12).map(r=>'<div class="result"><div>'+article(r.t)+'<div class="muted">'+E(people(r.u)||r.u.sub)+'</div></div><div class="right"><b>'+sign(r.z,4)+' pt</b><div class="muted">'+(r.b?N(r.b)+' 閲覧':'当期は圏外')+'</div></div></div>').join('')+'</div>'
}
function options(id,title,pairs,value){
 return '<label class="field">'+E(title)+'<select id="'+id+'">'+pairs.map(([id,label])=>'<option value="'+E(id)+'" '+(id===value?'selected':'')+'>'+E(label)+'</option>').join('')+'</select></label>'
}
function tasteView(){
 lens=calcLens();
 const dims=indexTags[focusArea],ordered=dimensionOrder.filter(d=>dims.has(d));
 if(!dims.has(dimension))dimension=ordered[0];
 const tags=dims.get(dimension)||new Map();
 const covered=cohort[focusArea].filter(([,u])=>Object.keys(u.tags?.[dimension]||{}).length).length;
 let buttons=Object.entries(topics).map(([k,v])=>'<button aria-pressed="'+(k===focusArea)+'" data-topic="'+k+'">'+v+'</button>').join('');
 const durations=[1,2,4,6].filter(n=>n*2<=nw);
 const weeks=Array.from({length:nw-periodWeeks*2+1},(_,i)=>[nw-i,md((nw-i)*7-1)+' まで']);
 const filters=options('tasteDim','切り口',ordered.map(d=>[d,d]),dimension)+options('tasteSort','並び順',[['rise','上昇幅'],['spread','伸びた記事数'],['size','現在の構成比'],['drop','低下幅']],tagSort)+options('tasteDuration','比較期間',durations.map(n=>[n,n+'週ずつ']),periodWeeks)+options('tasteEnd','最終週',weeks,lastWeek);
 $('panel').innerHTML='<section><div class="between"><h2>どんな作品や作り手が伸びたか</h2><button data-nav="2">名前から探す</button></div>'+
 '<p class="muted">上位記事の閲覧数に占める割合を、同じ長さの2期間で比べます。好感度や再生・購入の割合とは異なります。</p>'+
 '<div class="domain space">'+buttons+'</div><div class="controls">'+filters+'</div>'+
 '<div class="between space"><b>'+lensCaption()+'</b><label><input id="skipOdd" type="checkbox" '+(hideBad?'checked':'')+'> 注意日と対応日を除く</label><label><input id="multiple" type="checkbox" '+(broad?'checked':'')+'> 3件以上の記事で上昇</label></div>'+
 (lens.used<lens.days?'<p class="note">掲載下限が高い日と相手期間の同じ曜日を '+(lens.days-lens.used)+' 日ずつ除外しました。'+(lens.used/lens.days<.6?'比較できる日が少ないため特に注意してください。':'')+'</p>':'')+
 '<p class="muted">期間内の '+N(cohort[focusArea].length)+' 記事のうち「'+E(dimension)+'」の記載がある '+N(covered)+' 記事を集計。複数のタグが付く記事は各タグに1回ずつ含めます。行同士は合算できません。</p></section>'+
 '<section id="tasteTable"><div class="between"><h2>'+E(dimension)+'の変化</h2><input id="tagSearch" type="search" placeholder="タグを絞り込む" aria-label="タグを絞り込む" value="'+E(keyword)+'"></div><div id="tagRows"></div></section><section id="topicFocus"></section>'+
 '<section><h3>分類の根拠と限界</h3><p>Wikidataのジャンル、題材、舞台、楽器、文学などの潮流と、日本語版Wikipediaの分類情報を手掛かりに独自のルールで分類しました。「関連作の〜」は期間内の関連作品にある特徴です。関連名義は、記事カテゴリの表記が期間内の人名・グループ名などと合う場合に表示します。集計対象は作り手本人の記事です。</p><p class="muted space">音源、歌詞、本文は解析していません。作風・テイストは記録のある範囲に限られます。古い作品の再注目、映像化、訃報なども閲覧の増減に影響し得ます。</p></section>';
 function draw(){
  const open=keyword.trim().toLowerCase();
  const rows=[...tags].filter(([name])=>name.toLowerCase().includes(open)).map(([name,members])=>score(name,members)).filter(r=>!broad||r.leaders.length>=3);
  const order=r=>({rise:r.z,drop:-r.z,size:r.y,spread:r.leaders.length})[tagSort];
  rows.sort((a,b)=>order(b)-order(a)||b.z-a.z||b.y-a.y||a.label.localeCompare(b.label,'ja'));
  const first=rows.find(r=>r.label===chosenTag)||rows[0];chosenTag=first?.label||'';
  let visible=allLabels?rows:rows.slice(0,8);
  if(first&&!visible.includes(first))visible.unshift(first);
  const max=Math.max(.000001,...rows.map(r=>Math.abs(r.z)));
  $('tagRows').innerHTML=rows.length?'<div class="tagrow tagsHead"><span>タグを選択</span><span>上位記事数</span><span>当期比率</span><span>差 pt</span></div>'+
 visible.map(r=>'<button class="tagrow" aria-pressed="'+(r===first)+'" data-ranktag="'+E(r.label)+'"><span>'+E(r.label)+'<i style="background:var(--'+(r.z<0?'opp':'accent')+');width:'+Math.abs(r.z)*100/max+'%"></i></span><span>'+r.old+' → '+r.active+'</span><span>'+P(r.y)+'</span><span>'+sign(r.z,4)+'</span></button>').join('')+
 (rows.length>8?'<button class="space" id="expandTags">'+(allLabels?'上位だけ表示':'全'+N(rows.length)+'分類を表示')+'</button>':'')+'<p class="muted">棒は増減幅の絶対値です。上位入りがない場合は、構成比への寄与を0とします。</p>':'<p class="space">一致するタグはありません。表記・切り口・上昇件数の条件を変えてください。</p>';
  $('topicFocus').hidden=!first;
  $('topicFocus').innerHTML=first?tagSummary(first):'';
  if(first)$('resetTag').onclick=()=>$('tasteTable').scrollIntoView();
  if($('expandTags'))$('expandTags').onclick=()=>{allLabels=!allLabels;draw()};
  for(const b of document.querySelectorAll('[data-ranktag]'))b.onclick=()=>{chosenTag=b.dataset.ranktag;draw();$('topicFocus').scrollIntoView()}
 }
 draw();
 $('tagSearch').oninput=e=>{keyword=e.target.value;chosenTag='';draw()};
 for(const b of document.querySelectorAll('[data-topic]'))b.onclick=()=>{focusArea=b.dataset.topic;dimension='ジャンル';keyword=chosenTag='';allLabels=false;tasteView()};
 $('tasteDim').onchange=e=>{dimension=e.target.value;chosenTag=keyword='';allLabels=false;tasteView()};
 $('tasteSort').onchange=e=>{tagSort=e.target.value;chosenTag='';tasteView()};
 $('tasteDuration').onchange=e=>{periodWeeks=+e.target.value;lastWeek=Math.max(lastWeek,2*periodWeeks);chosenTag='';tasteView()};
 $('tasteEnd').onchange=e=>{lastWeek=+e.target.value;chosenTag='';tasteView()};
 $('multiple').onchange=e=>{broad=e.target.checked;chosenTag='';draw()};
 $('skipOdd').onchange=e=>{hideBad=e.target.checked;chosenTag='';tasteView()}
}

function profile(t,u){
 const key=area(u),self=lens.per.get(t),evidence=[],similar=new Map();
 const lines=dimensionOrder.flatMap(dim=>{
  const vals=u.tags?.[dim];if(!vals)return [];
  const buttons=Object.entries(vals).map(([name,origin])=>{
   const members=indexTags[key].get(dim).get(name);
   for(const other of members)if(other!==t){
    if(!similar.has(other))similar.set(other,[]);
    similar.get(other).push(name)
   }
   evidence.push('<li><b>'+E(name)+'</b>　'+E(origin)+'</li>');
   return pickTag(dim,name,key)
  });
  return ['<div class="relation"><h3>'+E(dim)+'</h3><div class="row">'+buttons.join('')+'</div></div>']
 });
 const related=u.related||[];
 const relatedList=related.slice().sort(([x],[y])=>Math.abs(lens.per.get(y).z)-Math.abs(lens.per.get(x).z)).slice(0,12);
 const knownRelated=relatedList.length?'<h3 class="space">つながりのある作品・作り手</h3>'+relatedList.map(([other,role])=>'<div class="result"><div>'+article(other)+'<div class="muted">'+E(role)+'</div></div><b>'+sign(lens.per.get(other).z,4)+' pt</b></div>').join('')+'<p class="muted">Wikidataの識別番号で結び付いた期間内の記事を最大12件表示します。</p>':'';
 const also=[...similar].map(([t,names])=>({...lens.per.get(t),names:[...new Set(names)]})).sort((a,b)=>b.names.length-a.names.length||b.z-a.z||sum(b.u.values)-sum(a.u.values)).slice(0,6);
 const peers=also.length?'<h3 class="space">共通の特徴を持つ記事</h3>'+also.map(r=>'<div class="result"><div>'+article(r.t)+'<p class="muted">'+E(r.names.slice(0,5).join(' ・ '))+'</p></div><b>'+sign(r.z,4)+' pt</b></div>').join('')+'<p class="muted">同分野で共通するタグが多い順。同数なら構成比の上昇幅順です。</p>':'';
 const conclusions=[];
 for(const d of ['ジャンル','題材','用途・関連','関連作のジャンル','作風・潮流','楽器・歌唱','活動形態','執筆分野']){
  for(const label of Object.keys(u.tags?.[d]||{})){
   const members=indexTags[key].get(d).get(label).filter(other=>other!==t);
   if(!members.length)continue;
   const row=score(label,members);
   if(row.old+row.active)conclusions.push({...row,d})
  }
 }
 const peerTrend=conclusions.length?'<h3 class="space">この記事を除いた動き</h3><p class="muted">同じ特徴を持つほかの記事で、関心が広がっているかを確認できます。</p>'+conclusions.slice(0,4).map(r=>'<div class="result"><div>'+pickTag(r.d,r.label,key)+'<div class="muted">'+r.d+'　上昇 '+r.leaders.length+' 件 ／ 低下 '+r.falls.length+' 件</div></div><b>'+sign(r.z,4)+' pt</b></div>').join(''):'';
 const m=weekShares([t]),peak=m.indexOf(Math.max(...m));
 return '<div class="call"><div class="muted">'+lensCaption()+'</div><p class="lead">'+P(self.x)+' → '+P(self.y)+'　'+sign(self.z,4)+' pt</p><p>上位内の閲覧数　'+N(self.a||null)+' → '+N(self.b||null)+'</p><small>横線は圏外。数値は上位への寄与。比較期間は「ジャンルと作風」で変更できます。</small></div>'+
 '<div class="duo"><div>'+sparkline([t])+'</div><div><h3>週間構成比のピーク</h3><p>'+range(peak*7,peak*7+6)+'　'+P(m[peak])+'</p><p class="muted">全日集計。色付きの帯は掲載下限が高い日を含む週です。</p></div></div>'+
 (lines.length?'<h3 class="space">特徴から全体の動きを見る</h3>'+lines.join('')+'<details class="space"><summary>タグの根拠を見る</summary><ul class="muted">'+evidence.join('')+'</ul></details>':'<p class="note">公開データから分類できる特徴が見つかりませんでした。上位入りした週と閲覧数は確認できます。</p>')+
 peerTrend+knownRelated+peers
}
