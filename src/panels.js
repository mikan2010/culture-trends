function selector(id,label,names,chosen){
 return '<label>'+E(label)+' <select id="'+id+'">'+names.map((a,i)=>'<option value="'+i+'" '+(i===chosen?'selected':'')+'>'+E(a)+'</option>').join('')+'</select></label>';
}

let series='analog',histYear=2009,era='昭和',eraKind='music',period=0;
function periodName(y){
 return y==null?'不明':[1926,1989,2019].includes(y)?'改元年':y<1926?'大正以前':y<1989?'昭和':y<2019?'平成':'令和'
}
function eraBox(){
 const rows=arts.filter(([,u])=>u.k===eraKind).map(([t,u])=>{
 let years=(u.props.P577||[]).map(Number).filter(x=>x>0&&x<=+D.dates.at(-1).slice(0,4));
 let y=years.length?Math.min(...years):null;
 let shares=u.values.map((v,i)=>100*v/sum(D.den.slice(i*7,i*7+7)));
 let gains=shares.slice(1).map((v,i)=>v-shares[i]),gain=Math.max(...gains),i=gains.indexOf(gain)+1;
 return {t,u,y,era:periodName(y),gain,i,all:sum(u.values)}
 });
 const known=rows.filter(r=>r.y).length;
 const eras=['大正以前','昭和','平成','令和','改元年','不明'];
 const subset=rows.filter(r=>r.era===era).sort((a,b)=>b.gain-a.gain||b.all-a.all);
 const controls=eras.map(a=>'<button data-era="'+a+'" aria-pressed="'+(a===era)+'">'+a+'　'+rows.filter(r=>r.era===a).length+'</button>').join('');
 return '<section id="older"><div class="between"><h2>今、どの時代の作品が注目されたか</h2><div class="row">'+['music','book'].map(n=>'<button data-kind="'+n+'" aria-pressed="'+(n===eraKind)+'">'+D.groups[n].name+'</button>').join('')+'</div></div>'+
 '<p class="space">'+D.dates[0]+' 〜 '+D.dates.at(-1)+' に日本語版Wikipediaの上位に入った '+rows.length+' 記事のうち、'+known+' 件で公表年を確認。年代ごとに前週からの構成比の上昇幅が大きい順に並べました。</p>'+
 '<div class="row space">'+controls+'</div><div class="scroll"><table><tr><th>作品名</th><th>公表年</th><th>最も伸びた週</th><th>前週差 pt</th><th>期間内の上位閲覧数</th></tr>'+
 (subset.filter(x=>x.gain>0).slice(0,10).map(r=>'<tr><td>'+article(r.t)+'</td><td>'+(r.y||'—')+'</td><td>'+range(7*r.i,7*r.i+6)+(D.bad.some(n=>n>=7*r.i-7&&n<7*r.i+7)?' ※':'')+'</td><td>'+sign(r.gain,4)+'</td><td>'+N(r.all)+'</td></tr>').join('')||'<tr><td colspan="5">上昇した記事はありません。</td></tr>')+'</table></div>'+
 '<p class="muted space">上昇した記事を最大10件表示。※ は比較対象の2週間に注意日を含む場合。Wikidataの公表年（P577）の最古の記載を使い、初出や日本発売の年と異なる場合があります。1926・1989・2019年は改元年として分けました。作品の年代から閲覧者の年齢は推定していません。</p></section>'
}
function histPlot(points,j){
 const lo=points[0].year,hi=points.at(-1).year,max=Math.max(...points.map(r=>r.total||0),1);
 const x=y=>81+854*(y-lo)/Math.max(1,hi-lo),y=n=>202-176*n/max;
 let marks='',lines='',dots='',part=[];
 function end(){if(part.length>1)lines+='<polyline points="'+part.join(' ')+'"/>';part=[]}
 for(const frac of [0,.5,1]){
  let v=max*frac;
  marks+='<line x1="80" y1="'+y(v)+'" x2="940" y2="'+y(v)+'"/><text x="72" y="'+(y(v)+4)+'" text-anchor="end">'+N(v)+'</text>'
 }
 const step=[1,2,5,10,20,50].find(n=>(hi-lo)/n<=10)||100;
 for(let y0=Math.ceil(lo/step)*step;y0<=hi;y0+=step)marks+='<text x="'+x(y0)+'" y="228" text-anchor="middle">'+y0+'</text>';
 marks+='<line class="sel" x1="'+x(points[j].year)+'" x2="'+x(points[j].year)+'" y1="13" y2="205"/>';
 points.forEach((r,i)=>{
  if(r.total==null){end();return}
  let cx=x(r.year),cy=y(r.total);
  if(i&&(r.year-points[i-1].year>1))end();
  part.push(cx+','+cy);
  dots+='<circle data-year="'+r.year+'" cx="'+cx+'" cy="'+cy+'" r="'+(j===i?5:points.length<40?4:3.2)+'" aria-pressed="'+(j===i)+'"><title>'+r.year+'年　'+N(r.total)+'</title></circle>'
 });end();
 return '<div class="scroll"><svg class="hist" viewBox="0 0 970 240" role="img" aria-label="'+lo+'年から'+hi+'年の推移。下の年選択から各年の数値を確認できます。">'+marks+lines+dots+'</svg></div>'
}
function historyView(){
 const labels={analog:'アナログ盤の生産',mb_history:'音楽のリリース'};
 const choices=Object.keys(labels).filter(n=>D.history[n]);
 let data=D.history[series],disc=series==='analog',unit=disc?'千枚':'件';
 let all=data.years.map((r,i)=>({year:r.year,total:r.total,url:data.urls[disc?0:i]}));
 let pts=all.filter(r=>r.year>=period);
 if(!pts.some(r=>r.total!=null)){period=0;pts=all}
 const val=pts.filter(r=>r.total!=null);
 const idx=val.reduce((best,r,i)=>Math.abs(r.year-histYear)<Math.abs(val[best].year-histYear)?i:best,0);
 const r=val[idx],j=pts.indexOf(r),prev=val[idx-1],peak=val.reduce((a,b)=>a.total>=b.total?a:b);
 const shifts=val.slice(1).map((v,i)=>({y:v.year,from:val[i].year,d:v.total-val[i].total})).filter(x=>x.y-x.from===1);
 const shift=shifts.sort((a,b)=>Math.abs(b.d)-Math.abs(a.d))[0];
 const mark=(yr)=>'<button class="link" data-year="'+yr+'">'+yr+'年</button>';
 const delta=prev?r.total-prev.total:null;
 const caption=disc?'日本レコード協会が公表する邦盤・洋盤の合計。1943〜45年は不明です。':'1926年と1930年以降の原則5年おきの年、昭和初期の一部と直近年を抽出。MusicBrainzで発売国に日本を含むリリース。年しか分からない登録も集計し、複数国・複数の発売日を持つ版を含みます。';
 const selectPts=val.map((a,i)=>'<option value="'+a.year+'" '+(i===idx?'selected':'')+'>'+a.year+'年（'+periodName(a.year)+'）</option>').join('');
 const methods=disc?'生産数量はアナログ盤に限られ、購買者数や音楽市場全体の規模とは異なります。':'初期の登録は特に少なく、0件は該当する登録がないことを示します。別版・再発を含みます。';
 $('panel').innerHTML='<section><div class="between"><h2>昭和からの長期推移</h2><span class="tag">単位　'+unit+'</span></div><div class="row space">'+choices.map(n=>'<button data-series="'+n+'" aria-pressed="'+(series===n)+'">'+labels[n]+'</button>').join('')+
 selector('period','期間',['全期間','1989年以降','2000年以降','2019年以降'],[0,1989,2000,2019].indexOf(period))+'</div>'+
 '<p>'+caption+'</p><p class="muted">'+val[0].year+'〜'+val.at(-1).year+'年のうち '+val.length+' 年分を表示。未取得や不明の年は線をつないでいません。</p>'+
 histPlot(pts,j)+'<div class="row space"><button data-year="'+(prev?.year||0)+'" '+(prev?'':'disabled')+'>前の記録</button><select id="hyear" aria-label="比較する年">'+selectPts+'</select><button data-year="'+(val[idx+1]?.year||0)+'" '+(val[idx+1]?'':'disabled')+'>次の記録</button></div>'+
 '<div class="call" aria-live="polite"><p class="lead">'+r.year+'年　'+N(r.total)+' '+unit+'</p><p>'+(prev?prev.year+'年から '+(delta>0?'+':'')+N(delta)+' '+unit+(prev.total?'（'+S(100*delta/prev.total,1)+'%）':''):'表示期間の最初の記録です。')+'</p></div>'+
 '<p>'+('表示中の最大値は '+mark(peak.year)+' の '+N(peak.total)+' '+unit+'。')+(shift&&shifts.length>2&&disc?'隣接年で増減幅が最大だったのは '+shift.from+'年から '+mark(shift.y)+' で、'+(shift.d>0?'+':'')+N(shift.d)+' '+unit+' です。':'')+'</p>'+
 (disc?'<p class="space">1976年のピーク後、2009年に10万2千枚まで減少。2025年は337万8千枚と、2009年の約33倍です。近年の回復は「2000年以降」に切り替えると確認できます。</p>':'<p class="note">データベースへの収録状況や登録の遅れで増減するため、これだけで発行点数や人気の変化を判断できません。</p>')+
 '<p class="muted space">'+(disc?riajCredit():mbCredit())+'<br>'+methods+'　'+ext(r.url,disc?'日本レコード協会の統計':r.year+'年のAPI照会条件')+'　取得記録 '+E(data.retrieved_at.slice(0,10))+'</p></section>'+eraBox();
 $('period').onchange=e=>{period=[0,1989,2000,2019][+e.target.value];historyView()};
 $('hyear').onchange=e=>{histYear=+e.target.value;historyView()};

 for(const b of document.querySelectorAll('[data-series],[data-year],[data-era],[data-kind]')){
  b.onclick=()=>{let d=b.dataset;if(d.series){series=d.series;period=0;histYear=series==='analog'?2009:2025}
    if(d.year)histYear=+d.year;if(d.era)era=d.era;if(d.kind)eraKind=d.kind;
    historyView()}
 }
}
