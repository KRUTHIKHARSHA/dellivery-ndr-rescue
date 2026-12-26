'use strict';

const $ = selector => document.querySelector(selector);
const reasons = {
  CUSTOMER_NOT_REACHABLE:'Customer unreachable', ADDRESS_ISSUE:'Address issue',
  FUTURE_DELIVERY_REQUESTED:'Later delivery', COD_NOT_READY:'Cash unavailable',
  CUSTOMER_REFUSED:'Delivery refused'
};
const reasonIcons={
  CUSTOMER_NOT_REACHABLE:'unreachable', ADDRESS_ISSUE:'pin',
  FUTURE_DELIVERY_REQUESTED:'clock', COD_NOT_READY:'cash', CUSTOMER_REFUSED:'refused'
};
function reasonMark(reason){
  const symbol=reason?reasonIcons[reason]||'alert':'stack';
  return `<span class="reason-mark reason-${symbol}">${icon(symbol)}</span>`;
}
function reasonLabel(reason){
  return `<span class="failure" title="Failure reason">${reasonMark(reason)}${esc(reasons[reason]||reason)}</span>`;
}
const languages = {en:'English',hi:'Hindi',ta:'Tamil',hinglish:'Hinglish'};
const phases = {
  waiting:'Awaiting reply', confirm:'Confirming', collecting:'Collecting details',
  scheduled:'Scheduled', returned:'Return confirmed', updated:'Address updated',
  prepaid:'Payment pending', opted_out:'Opted out', closed:'Closed',
  executing:'Updating TMS', uncertain:'Unverified', desk:'Desk review', review:'Needs review'
};
const eventNames = {
  ndr_received:'Delivery failure reported', agent:'Assistant replied', customer:'Customer replied',
  operator:'Operator replied', confirmed:'Customer confirmed', proposal_ready:'Confirmation requested',
  human_takeover:'Operator took over', handoff:'Sent to desk review', review_requested:'Review requested',
  reminder:'Reminder issued', bot_resumed:'Assistant resumed', opt_out:'Customer opted out',
  reconciliation_read:'Checked shipment in TMS', resolution_recorded:'Resolution recorded',
  matched_remote_state:'Matched TMS record', contact_suppressed:'Contact disabled', dispatch_cancelled:'Action paused'
};
const labels = {agent:'Rescue assistant',customer:'Customer',operator:'Operations'};
const icon = id => '<svg aria-hidden="true"><use href="#'+id+'"/></svg>';
const mark = '<img src="./mark.svg" alt="" width="32" height="32">';
const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const timeFormat = new Intl.DateTimeFormat('en-US',{hour:'numeric',minute:'2-digit',timeZone:'Asia/Kolkata'});
const dateFormat = new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'Asia/Kolkata'});
const time = stamp => timeFormat.format(new Date(stamp));
const date = stamp => dateFormat.format(new Date(stamp));
const day = stamp => date(stamp)===date(Date.now())?'Today':date(stamp);
const empty = (title,text) => '<div class="empty">'+icon('box')+'<h2>'+esc(title)+'</h2><p>'+esc(text)+'</p></div>';
function phaseOf(c){
  if(c.phase==='opted_out')return 'opted_out';
  if(c.phase==='uncertain')return 'uncertain';
  return c.owner==='desk'?'desk':c.phase;
}
function badge(c){
  const phase=phaseOf(c);
  return '<span class="pill '+esc(phase)+'">'+esc(phases[phase]||phase)+'</span>';
}
const invite = new URLSearchParams(location.hash.slice(1));
const demo = new URLSearchParams(location.search).has('demo');
const customer = !demo && invite.has('chat');
// A customer link pasted into an existing /desk tab only changes the fragment.
addEventListener('hashchange',()=>{
  if(!demo&&(customer||new URLSearchParams(location.hash.slice(1)).has('chat')))location.reload();
});
const sessionKey = 'rescue.operator';
const session = customer || demo ? null : sessionStorage.getItem(sessionKey);
const auth = customer ? invite.get('token') : session==='local' ? null : session;
let demoApi, active = customer ? invite.get('chat') : '', rows=[], filter='all', tab='messages';
let lastView='', timer, polling=false, pending=false, pollInterval;
const drafts=new Map();
let lastMetrics='', lastRows='', requestNumber=0;
let pinned=true;
const logResize=new ResizeObserver(()=>{
  if(pinned)bottom();
});
const errors = {
  quota_busy:'The sandbox is busy. Try again in a minute.', no_unique_open_ndr:'No single open report was found for this AWB.',
  suppressed:'Contact is disabled for this customer.', sandbox_unavailable:'The TMS did not respond. Check the queue before retrying.',
  restricted_message:'Please remove promises or concessions.', case_changed:'Case changed. Review the latest messages.',
  sandbox_tools_off:'Creating test shipments is disabled.', shipment_unavailable:'This shipment cannot be contacted.'
};

function notify(message){
  $('#toast').textContent=message;
  $('#toast').hidden=false;
  clearTimeout(timer);
  timer=setTimeout(()=>$('#toast').hidden=true,4500);
}
// Keep only page summaries already visible in this tab. Never cache chat transcripts.
const queuePages=new Map();
// Read markers are local to this browser and contain counts only.
const readKey='rescue-read-counts-v1';
let readCounts={};
try{readCounts=JSON.parse(localStorage.getItem(readKey)||'{}')||{};}catch{}
addEventListener('storage',e=>{
  if(e.key!==readKey)return;
  try{readCounts=JSON.parse(e.newValue||'{}')||{};renderList();}catch{}
});
let alertsOn=false, alertBaseline=null;
try{alertsOn=localStorage.getItem('rescue-alerts-v1')==='on';}catch{}
function updateAlerts(){
  const button=$('#alerts');
  if(!button)return;
  const supported='Notification' in window;
  const enabled=supported&&alertsOn&&Notification.permission==='granted';
  button.hidden=demo||!supported;
  button.textContent=enabled?'Notifications on':'Notifications off';
  button.setAttribute('aria-pressed',String(enabled));
}
function checkAlerts(all){
  const next=new Map(all.map(c=>[c.id,customerCount(c)]));
  if(alertBaseline && !demo && alertsOn && 'Notification' in window && Notification.permission==='granted'){
    const count=all.filter(c=>c.owner==='desk' && next.get(c.id)>(alertBaseline.get(c.id)??0) && (document.hidden||c.id!==active)).length;
    if(count){
      try{new Notification('Rescue delivery desk',{body:count+' shipment '+(count===1?'has':'have')+' new customer messages.',tag:'rescue-review'});}catch{}
    }
  }
  alertBaseline=next;
}
function customerCount(c){return c.customer_count??(c.events||[]).filter(e=>e.type==='customer').length;}
function unreadCount(c){return Math.max(0,customerCount(c)-(readCounts[c.id]||0));}
function queuePreview(c){
  if(unreadCount(c)&&c.customer_preview)return c.customer_preview;
  const last=c.preview||[...(c.events||[])].reverse().find(e=>e.text);
  if(!last)return 'No messages yet';
  return (last.type==='operator'?'Operations: ':last.type==='agent'?'Assistant: ':'')+last.text;
}
const legacySummaries=new Map();
async function fillLegacySummaries(all){
  const missing=all.filter(c=>c.customer_count===undefined&&!c.events);
  let index=0;
  async function worker(){
    while(index<missing.length){
      const c=missing[index++];
      let cached=legacySummaries.get(c.id);
      if(!cached||cached.latest!==c.latest){
        try{
          const detail=await api('desk/'+c.id);
          cached={latest:c.latest,customer_count:customerCount(detail),
            customer_preview:[...(detail.events||[])].reverse().find(e=>e.type==='customer')?.text||null,
            preview:[...(detail.events||[])].reverse().find(e=>e.text)||null};
          legacySummaries.set(c.id,cached);
        }catch{continue;}
      }
      Object.assign(c,{customer_count:cached.customer_count,preview:cached.preview,customer_preview:cached.customer_preview});
    }
  }
  await Promise.all(Array.from({length:Math.min(4,missing.length)},worker));
}
function markRead(c){
  const count=customerCount(c);
  if((readCounts[c.id]||0)>=count)return;
  readCounts[c.id]=count;
  try{localStorage.setItem(readKey,JSON.stringify(readCounts));}catch{}
}
async function api(path,body,mid){
  if(demo)return demoApi(path,body);
  const headers={};
  const cached=queuePages.get(path);
  if(cached) headers['If-None-Match']=cached.tag;
  if(auth) headers.Authorization='Bearer '+auth;
  if(mid) headers['X-Message-ID']=mid;
  if(body) headers['Content-Type']='application/json';
  const res=await fetch(window.RESCUE_API+'/api/'+path,{method:body?'POST':'GET',headers,body:body?JSON.stringify(body):undefined,cache:'no-store'});
  if(res.status===304 && cached)return cached.rows;
  const data=await res.json();
  if(!res.ok){
    if(!customer && [401,403].includes(res.status) && ['access_denied','sign_in_required'].includes(data.error)){
      leaveDesk(true);
    }
    if(customer && data.error==='invalid_invite'){
      clearInterval(pollInterval);
      lastView='';
      $('#customer').replaceChildren();
    }
    throw new Error(errors[data.error] || 'Request failed. Check access and try again.');
  }
  if(Array.isArray(data)){
    data.hasMore=res.headers.get('X-Has-More')==='1';
    const tag=res.headers.get('ETag');
    if(path.startsWith('desk?offset=') && tag)queuePages.set(path,{tag,rows:data});
  }
  return data;
}

const measures = [
  ['Contacted','msg','Cases with a published first message. A customer may not have read it.'],
  ['Resolved','check','Verified re-attempt bookings and confirmed returns. Address changes and pending payments are tracked separately.'],
  ['Rescue rate','trend','Verified scheduled re-attempts divided by contacted cases. This measures bookings, not completed deliveries.'],
  ['Median resolution','clock','Middle time from failed attempt to verified booking or return, across resolved cases.']
];
function median(sorted){
  const n=sorted.length;
  return n?(sorted[Math.floor(n/2)]+sorted[Math.floor((n-1)/2)])/2:null;
}
function duration(m){
  if(m===null)return '—';
  if(m<1)return '<1 min';
  return m<60?Math.round(m)+' min':(m/60).toFixed(1)+' h';
}

// Rebuild cumulative values from actual case events. Equal times share a point.
function series(){
  const events=[];
  for(const c of rows){
    events.push({t:Date.parse(c.created),open:true});
    if(c.resolved)events.push({t:Date.parse(c.resolved),booked:c.phase==='scheduled',
      minutes:Math.max(0,(Date.parse(c.resolved)-Date.parse(c.attempted))/60000)});
  }
  events.sort((a,b)=>a.t-b.t);
  const lines=[[],[],[],[]], times=[];
  let opened=0,booked=0;
  events.forEach((e,i)=>{
    if(e.open) opened++;
    else{
      if(e.booked)booked++;
      let low=0,high=times.length;
      while(low<high){
        const pivot=(low+high)>>1;
        if(times[pivot]<e.minutes) low=pivot+1;
        else high=pivot;
      }
      times.splice(low,0,e.minutes);
    }
    if(events[i+1]?.t===e.t)return;
    lines[0].push(opened);
    lines[1].push(times.length);
    lines[2].push(opened?100*booked/opened:0);
    if(times.length) lines[3].push(median(times));
  });
  return lines;
}
function chart(values){
  if(values.length<2)return '';
  const min=Math.min(...values),max=Math.max(...values);
  const points=values.map((v,i)=>[+(i*106/(values.length-1)).toFixed(1),max===min?17:+(32-28*(v-min)/(max-min)).toFixed(1)]);
  const line=points.map(([x,y],i)=>i?'L'+x+' '+y:'M'+x+' '+y).join(' ');
  return '<svg class="sparkline" viewBox="-2 0 114 38" aria-hidden="true"><path d="'+line+'"/><circle cx="106" cy="'+points.at(-1)[1]+'" r="3.2"/></svg>';
}
function metrics(){
  const lines=series();
  const values=[rows.length, lines[1].at(-1)??0,rows.length?Math.round(lines[2].at(-1))+'%':'—',duration(lines[3].at(-1)??null)];
  const markup=measures.map(([label,symbol],i)=>`
    <button class="metric" aria-label="${label}: ${esc(values[i])}. View metric definitions" aria-haspopup="dialog">
      <span class="metric-label">${icon(symbol)}${label}${i===2?'<span class="proxy">Scheduled</span>':''}</span>
      <span class="number">${esc(values[i])}</span>${chart(lines[i])}
    </button>`).join('');
  if(lastMetrics!==markup){
    $('#metrics').innerHTML=markup;
    lastMetrics=markup;
  }
}
function updateCounts(matches){
  for(const btn of document.querySelectorAll('nav button')){
    btn.querySelector('span').textContent=matches.filter(c=>inFilter(c,btn.dataset.filter)).length;
    const selected=filter===btn.dataset.filter;
    btn.classList.toggle('active',selected);
    btn.setAttribute('aria-pressed',selected);
  }
}
function inFilter(c,which){
  return which==='all'|| (which==='unread'?unreadCount(c)>0:which==='desk'?c.owner==='desk':c.phase===which);
}
// Queue ranges are calendar days in India, independent of the operator's timezone.
const indiaDay=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'});
const shortDay=new Intl.DateTimeFormat('en-GB',{timeZone:'UTC',day:'numeric',month:'short'});
const dayKey=stamp=>indiaDay.format(new Date(stamp));
const asUTC=key=>new Date(key+'T00:00:00Z');
const isoDay=d=>d.toISOString().slice(0,10);
function shiftDate(key,days){
  const d=asUTC(key);
  d.setUTCDate(d.getUTCDate()+days);
  return isoDay(d);
}
let chosenReason='', rangeStart='', rangeEnd='', order='new';

function bindPicker(button,panel,prepare){
  function position(){
    const anchor=button.getBoundingClientRect();
    const maxLeft=innerWidth-panel.offsetWidth-10;
    panel.style.left=Math.max(10,Math.min(maxLeft,anchor.right-panel.offsetWidth))+'px';
    panel.style.top=Math.max(8,Math.min(innerHeight-panel.offsetHeight-10,anchor.bottom+6))+'px';
  }
  const resize=new ResizeObserver(position);
  button.onclick=()=>{
    prepare();
    panel.showModal();
    panel.scrollTop=0;
    position();
    button.setAttribute('aria-expanded','true');
    resize.observe(panel);
    window.addEventListener('resize',position);
  };
  panel.onclose=()=>{
    button.setAttribute('aria-expanded','false');
    resize.disconnect();
    window.removeEventListener('resize',position);
  };
  panel.querySelector('[data-dismiss]').onclick=()=>panel.close();
  panel.addEventListener('click',event=>{
    if(event.target!==panel)return;
    const rect=panel.getBoundingClientRect();
    if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)panel.close();
  });
}

function setupCalendar(){
  const panel=$('#calendar-panel'), grid=$('#days');
  const from=$('#from-date'), to=$('#to-date');
  const monthFormat=new Intl.DateTimeFormat('en-GB',{month:'long',year:'numeric',timeZone:'UTC'});
  let start,end,today,month,selectEnd;
  function paint(focusDay){
    const first=asUTC(month+'-01');
    const total=new Date(Date.UTC(first.getUTCFullYear(),first.getUTCMonth()+1,0)).getUTCDate();
    const offset=(first.getUTCDay()+6)%7;
    $('#month-label').textContent=monthFormat.format(first);
    $('#next-month').disabled=month>=today.slice(0,7);
    from.querySelector('span').textContent=start?date(asUTC(start)):'Start date';
    to.querySelector('span').textContent=end?date(asUTC(end)):'End date';
    to.disabled=!start;
    from.setAttribute('aria-pressed',!selectEnd);
    to.setAttribute('aria-pressed',selectEnd);
    $('#date-apply').disabled=!start;
    $('#date-apply').textContent=start&&!end?'Apply day':'Apply dates';
    for(const preset of panel.querySelectorAll('[data-days]')){
      preset.setAttribute('aria-pressed',end===today && start===shiftDate(today,1-Number(preset.dataset.days)));
    }
    const cursor=[focusDay,selectEnd?end:start,start,today].find(key=>key?.startsWith(month))||month+'-01';
    const cells=[];
    for(let i=1;i<=total;i++){
      const key=month+'-'+String(i).padStart(2,'0');
      const edge=key===start||key===end;
      const inside=key>start && key<end;
      cells.push(`<button data-date="${key}" tabindex="${key===cursor?0:-1}" aria-label="${date(asUTC(key))}"
        aria-pressed="${inside||edge}" class="${edge?'endpoint':inside?'inside':''}"
        ${key===today?'aria-current="date"':''} ${key>today?'disabled':''}>${i}</button>`);
    }
    grid.innerHTML=cells.join('');
    grid.firstElementChild.style.gridColumnStart=offset+1;
    if(focusDay)grid.querySelector('[tabindex="0"]').focus({preventScroll:true});
  }
  bindPicker($('#date-trigger'),panel,()=>{
    today=dayKey(Date.now());
    start=rangeStart;end=rangeEnd;selectEnd=false;
    month=(start||today).slice(0,7);
    paint();
  });
  function chooseField(second){
    selectEnd=second;
    month=((second?end:start)||start||today).slice(0,7);
    paint();
  }
  from.onclick=()=>chooseField(false);
  to.onclick=()=>chooseField(true);
  function moveMonth(delta){
    const next=asUTC(month+'-01');
    next.setUTCMonth(next.getUTCMonth()+delta);
    month=isoDay(next).slice(0,7);
    paint();
  }
  $('#prev-month').onclick=()=>moveMonth(-1);
  $('#next-month').onclick=()=>moveMonth(1);
  grid.onkeydown=event=>{
    const key=event.target.dataset.date;
    const delta={ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7}[event.key];
    if(!key||!delta)return;
    event.preventDefault();
    const target=shiftDate(key,delta);
    if(target>today)return;
    month=target.slice(0,7);
    paint(target);
  };
  grid.onclick=event=>{
    const key=event.target.dataset.date;
    if(!key||key>today)return;
    if(selectEnd && start){
      [start,end]=key<start?[key,start]:[start,key];
      selectEnd=false;
    }else{
      start=key;end='';selectEnd=true;
    }
    paint(key);
  };
  panel.querySelectorAll('[data-days]').forEach(btn=>btn.onclick=()=>{
    start=shiftDate(today,1-Number(btn.dataset.days));
    end=today;selectEnd=false;month=today.slice(0,7);
    paint();
  });
  function commit(first,last){
    rangeStart=first;rangeEnd=last;
    panel.close();applyFilters();
  }
  $('#date-apply').onclick=()=>commit(start,end||start);
  $('#date-reset').onclick=()=>commit('','');
  $('#date-chip').onclick=()=>{commit('','');$('#date-trigger').focus();};
}

function setupReasons(){
  const panel=$('#reason-panel');
  bindPicker($('#reason'),panel,()=>{
    const scope=baseMatches().filter(c=>inFilter(c,filter));
    const options=[['','All reasons'],...Object.entries(reasons)];
    $('#reason-options').innerHTML=options.map(([key,label])=>{
      const count=key?scope.filter(c=>c.reason===key).length:scope.length;
      return `<button data-reason="${key}" aria-pressed="${key===chosenReason}">
        ${reasonMark(key)}${label}<span class="count">${count}</span>${icon('tick')}</button>`;
    }).join('');
    panel.querySelectorAll('[data-order]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.order===order));
  });
  panel.addEventListener('click',e=>{
    const option=e.target.closest('[data-reason],[data-order]');
    if(!option)return;
    if(option.hasAttribute('data-reason'))chosenReason=option.dataset.reason;
    else order=option.dataset.order;
    panel.close();applyFilters();
  });
  $('#applied').onclick=()=>{chosenReason='';applyFilters();$('#reason').focus();};
}

function updateSelection(){
  $('#selections').hidden=!chosenReason&&!rangeStart;
  $('#applied').hidden=!chosenReason;
  $('#reason').classList.toggle('selected',!!chosenReason||order==='old');
  if(chosenReason){
    $('#applied').innerHTML=reasonMark(chosenReason)+esc(reasons[chosenReason])+icon('close');
    $('#applied').setAttribute('aria-label','Clear '+reasons[chosenReason]+' filter');
  }
  $('#date-chip').hidden=!rangeStart;
  $('#date-trigger').classList.toggle('selected',!!rangeStart);
  if(rangeStart){
    const start=asUTC(rangeStart),end=asUTC(rangeEnd);
    const left=rangeStart.slice(0,4)===rangeEnd.slice(0,4)?shortDay.format(start):date(start);
    const label=rangeStart===rangeEnd?date(start):left+' – '+date(end);
    $('#date-chip').innerHTML=icon('dates')+label+icon('close');
    $('#date-chip').setAttribute('aria-label','Clear failed attempt dates '+label);
  }
}
function resetFilters(){
  $('#query').value='';filter='all';chosenReason='';order='new';rangeStart='';rangeEnd='';
}
function baseMatches(){
  const q=$('#query').value.toLowerCase().trim();
  return rows.filter(c=>{
    if(!(c.awb+' '+c.brand).toLowerCase().includes(q))return false;
    if(!rangeStart)return true;
    const attempted=dayKey(c.attempted);
    return attempted>=rangeStart&&attempted<=rangeEnd;
  });
}
function visibleRows(renderCounts=false){
  const matches=baseMatches().filter(c=>!chosenReason||c.reason===chosenReason);
  if(renderCounts)updateCounts(matches);
  const visible=matches.filter(c=>inFilter(c,filter)).sort((a,b)=>new Date(b.latest)-new Date(a.latest));
  return order==='old'?visible.reverse():visible;
}
// Match only explicitly registered artwork. Shipment data never supplies an image URL.
const brandKey=name=>name.normalize('NFC').trim().replace(/\s+/g,' ').toLowerCase();
const merchantLogos=new Map();
for(const symbol of document.querySelectorAll(demo?'symbol[data-demo-brand]':'symbol[data-brand]')){
  merchantLogos.set(brandKey(symbol.dataset.demoBrand||symbol.dataset.brand),symbol.id);
}
// Original geometric marks for merchants without approved artwork.
const markShapes=[
  '<path d="M5 12 12 5l7 7-7 7z"/><path d="m9 12 3-3 3 3-3 3z" fill="var(--mark-bg)"/>',
  '<path d="M5 17 10 6l4 8 3-5 3 8z"/>',
  '<path d="M6 6h6v6H6zm7 7h6v6h-6zM13 6h6v6h-6z"/>',
  '<path d="M5 14c0-5 4-9 9-9-1 3-1 5 1 7 2 2 4 2 5 2-2 4-5 6-9 6-4 0-6-2-6-6z"/>',
  '<path d="m5 9 7-4 7 4-7 4zm0 3 7 4 7-4v4l-7 4-7-4z"/>',
  '<path d="M6 18V8l6-3 6 3v10h-4v-6h-4v6z"/>',
  '<path d="M5 12a7 7 0 0 1 14 0v6h-4v-6a3 3 0 0 0-6 0v6H5z"/>',
  '<path d="m5 17 4-11 3 6 3-6 4 11h-4l-1-4-2 4-2-4-1 4z"/>'
];
function merchantMark(brand){
  const key=brandKey(brand||'');
  const logo=merchantLogos.get(key);
  if(logo)return `<span class="merchant-mark logo" aria-hidden="true">${icon(logo)}</span>`;
  if(!key)return `<span class="merchant-mark tone-0" aria-hidden="true">${icon('store')}</span>`;
  const hash=Array.from(key).reduce((n,ch)=>Math.imul(n^ch.codePointAt(0),16777619)>>>0,2166136261);
  const tone=hash%6, shape=markShapes[(hash>>>8)%markShapes.length];
  return `<span class="merchant-mark generated-mark tone-${tone}" aria-hidden="true"><svg viewBox="0 0 24 24">${shape}</svg></span>`;
}
function renderList(){
  const visible=visibleRows(true), list=$('#rows');
  const count=visible.length+' matching shipments';
  if($('#result-count').textContent!==count)$('#result-count').textContent=count;
  updateSelection();
  const today=dayKey(Date.now());
  const markup=visible.map(c=>`
    <button class="row ${c.id===active?'active':''} ${unreadCount(c)?'has-unread':''}" data-id="${esc(c.id)}" aria-current="${c.id===active}">
      ${merchantMark(c.brand)}
      <span class="rowbody">
        <span class="rowhead"><span class="merchant">${esc(c.brand)}</span><time title="${date(c.latest)} · ${time(c.latest)} IST">${dayKey(c.latest)===today?time(c.latest):shortDay.format(asUTC(dayKey(c.latest)))}</time></span>
        ${unreadCount(c)?`<span class="unread-badge" aria-label="${unreadCount(c)} unread customer messages">${unreadCount(c)>99?'99+':unreadCount(c)}</span>`:''}
        <span class="row-preview" dir="auto">${esc(queuePreview(c))}</span>
        <span class="rowmeta"><span class="awb">${esc(c.awb)}</span><span>·</span>${esc(languages[c.lang]||c.lang)}</span>
        <span class="rowfoot">${badge(c)}${reasonLabel(c.reason)}</span>
      </span>
    </button>`).join('') || (rows.length?
      empty('No matching shipments','Try another search or filter.')+'<button class="secondary" id="clearFilters">Clear filters</button>':
      empty('No shipments yet','Open a case to start a conversation.'));
  if(lastRows===markup)return;
  const focus=list.contains(document.activeElement)?document.activeElement.dataset.id:null;
  list.innerHTML=markup;
  lastRows=markup;
  if(focus)Array.from(list.children).find(b=>b.dataset.id===focus)?.focus({preventScroll:true});
}
const pendingReplies=new Map();
function expectsAssistantReply(c){
  if(c.owner!=='desk')return true;
  const last=[...(c.events||[])].reverse().find(e=>
    ['review_requested','operator','human_takeover','bot_resumed'].includes(e.type));
  return last?.type==='review_requested';
}
function pendingMarkup(id){
  const pending=pendingReplies.get(id);
  if(!pending)return '';
  const {text,typing}=pending;
  return `<div class="pending-reply" aria-live="polite">
    <div class="message customer"><div class="byline">${icon('person')}<span>You</span>${!typing?'<span class="pending-clock" aria-label="Sending">◷</span>':''}</div>
      <div class="bubble" dir="auto">${esc(text)}</div></div>
    ${typing?`<div class="message agent typing-indicator" role="status" aria-label="Rescue assistant is preparing a reply">
      <div class="byline">${icon('spark')}<span>Rescue assistant</span></div>
      <div class="bubble typing-dots" aria-hidden="true"><i></i><i></i><i></i></div></div>`:''}</div>`;
}
function showPending(log,id,text,typing=true){
  pendingReplies.set(id,{text,typing});
  log.querySelector('.pending-reply')?.remove();
  log.insertAdjacentHTML('beforeend',pendingMarkup(id));
  log.scrollTop=log.scrollHeight;
}
const briefTyping=()=>new Promise(resolve=>setTimeout(resolve,320));
function messages(c,asCustomer=customer){
  let previous='';
  const items=c.events.filter(e=>e.text).map(e=>{
    const stamp=day(e.at), separator=stamp===previous?'':'<div class="date">'+stamp+'</div>';
    previous=stamp;
    const label=asCustomer && e.type==='customer'?'You':labels[e.type];
    return separator+`<div class="message ${esc(e.type)}">
      <div class="byline">${icon(e.type==='agent'?'spark':e.type==='customer'?'person':'headset')}
      <span>${esc(label)}</span><time>${time(e.at)}</time></div>
      <div class="bubble" dir="auto">${esc(e.text)}</div></div>`;
  });
  return '<div class="messages" role="log" aria-label="Conversation">'+items.join('')+(asCustomer?pendingMarkup(c.id):'')+'</div>';
}
function titleFor(type){
  const phrase=type.replaceAll('_',' ').replace('payment-mode','payment link').replace('reattempt','re-attempt');
  return eventNames[type] || phrase[0].toUpperCase()+phrase.slice(1);
}
let newestEvent=false;
function eventStyle(type){
  if(type==='ndr_received')return ['alert','warning'];
  if(type==='agent'||type==='bot_resumed')return ['spark','assistant'];
  if(type==='customer')return ['person','person'];
  if(['human_takeover','handoff','operator','review_requested','language_handoff'].includes(type))return ['headset','operator'];
  if(type==='resolution_recorded'||type==='confirmed'||type.endsWith('_verified'))return ['check','success'];
  if(type==='opt_out'||type==='contact_suppressed')return ['refused','warning'];
  return ['history','system'];
}
function history(c){
  const events=newestEvent?[...c.events].reverse():c.events;
  let previous='';
  const steps=events.map((e,i)=>{
    const stamp=date(e.at);
    const group=stamp===previous?'':`<div class="day-group">${stamp}</div>`;
    previous=stamp;
    const [symbol,tone]=eventStyle(e.type);
    const latest=e===c.events.at(-1);
    const next=events[i+1];
    const connector=next&&date(next.at)===stamp;
    let detail='';
    if(e.type==='ndr_received')detail=reasonLabel(c.reason);
    else if(e.text)detail=`<div class="event-text" dir="auto">${esc(e.text)}</div>`;
    else if(e.type==='resolution_recorded')detail=esc(phases[c.phase]||c.phase);
    return group+`<article class="step ${connector?'connected':''}" ${latest?'aria-current="step"':''}>
      <span class="step-icon event-${tone}">${icon(symbol)}</span>
      <div class="event-body">
        <div class="event-line"><span>${esc(titleFor(e.type))}</span>
          ${latest?'<span class="latest">Latest</span>':''}
          <time datetime="${esc(e.at)}" title="${stamp} · IST">${time(e.at)}</time>
        </div>
        ${detail}
      </div>
    </article>`;
  }).join('');
  return `<div class="history">
    <div class="activity-head">
      <h3>Case activity <span>${events.length}</span></h3>
      <button id="event-order" aria-label="Sort activity ${newestEvent?'oldest':'newest'} first">
        ${icon('sequence')}${newestEvent?'Newest':'Oldest'} first</button>
    </div>
    <div class="events">${steps}</div>
    <p class="time-note">All times in IST</p>
  </div>`;
}
function composer(){
  return `<form class="send"><input required maxlength="1200" aria-label="Message" placeholder="${customer?'Type a message…':'Reply to customer…'}" autocomplete="off"><button aria-label="Send" class="primary">${icon('send')}</button></form>`;
}
let trackingState={id:null,phase:null,at:0,data:null,error:false};
function trackingIcon(label){
  return {"Delivery attempt failed":"alert","Delivery issue reported":"alert",
    "Re-attempt scheduled":"calendar","Order booked":"box","Shipped":"parcel",
    "Out for delivery":"trend","Delivered":"check","Address updated":"pin",
    "Payment link issued":"cash","Return confirmed":"back-arrow"}[label]||'history';
}
function trackingContent(c){
  const state=trackingState.id===c.id?trackingState:null;
  const data=state?.data;
  const next=data?.next_attempt;
  const labels={
    en:['Shipment tracking','Current status','Next attempt','Tracking updates are temporarily unavailable.','No recorded updates yet.'],
    hi:['शिपमेंट ट्रैकिंग','वर्तमान स्थिति','अगला प्रयास','ट्रैकिंग अभी उपलब्ध नहीं है।','अभी कोई अपडेट दर्ज नहीं है।'],
    hinglish:['Shipment tracking','Current status','Next attempt','Tracking abhi available nahi hai.','Abhi koi update nahi hai.'],
    ta:['பார்சல் கண்காணிப்பு','தற்போதைய நிலை','அடுத்த முயற்சி','கண்காணிப்பு தற்போது கிடைக்கவில்லை.','பதிவான தகவல் இன்னும் இல்லை.']
  }[c.lang]||['Shipment tracking','Current status','Next attempt','Tracking unavailable.','No recorded updates yet.'];
  const events=data?.events||[];
  return `<h2>${esc(labels[0])}</h2><p class="tracking-reference">${esc(c.awb)}</p>
    ${data?.status?`<div class="tracking-status"><small>${esc(labels[1])}</small><strong>${esc(data.status)}</strong></div>`:''}
    ${next?`<p class="tracking-next">${esc(labels[2])} · ${esc(next.date)} · ${esc(next.slot)}</p>`:''}
    ${state?.error?`<p role="status">${esc(labels[3])}</p>`:''}
    ${events.length?`<ol class="tracking-steps">${events.map((e,i)=>`<li class="${i===events.length-1?'current':''}"><span class="tracking-event-icon">${icon(trackingIcon(e.label))}</span><div><strong>${esc(e.label)}</strong><time>${date(e.at)} · ${time(e.at)} IST</time></div></li>`).join('')}</ol>`:state?.error?'':`<p>${esc(data?labels[4]:'Loading tracking…')}</p>`}`;
}
function paintTracking(c){
  document.querySelectorAll('[data-tracking-content]').forEach(el=>el.innerHTML=trackingContent(c));
}
async function loadTracking(c){
  if(trackingState.id===c.id && trackingState.phase===c.phase && Date.now()-trackingState.at<60000)return;
  const request={id:c.id,phase:c.phase,at:Date.now(),data:trackingState.id===c.id?trackingState.data:null,error:false};
  trackingState=request;
  try{
    const data=await api('chat/'+encodeURIComponent(c.id)+'/tracking');
    if(trackingState!==request)return;
    request.data=data;
  }catch{if(trackingState!==request)return;request.error=true;}
  paintTracking(c);
}
function customerProgress(c){
  if(c.owner!=='desk')return '';
  const copy={
    en:['Delivery issue reported','Support conversation','Re-attempt scheduled','Address updated','Return confirmed','Payment pending','Waiting for operations review. Any existing booking remains in place until a change is confirmed.'],
    hi:['डिलीवरी समस्या दर्ज','सहायता बातचीत','दोबारा डिलीवरी तय','पता अपडेट हुआ','वापसी की पुष्टि','भुगतान बाकी','टीम की समीक्षा बाकी है। बदलाव की पुष्टि तक मौजूदा बुकिंग बनी रहेगी।'],
    hinglish:['Delivery issue report hua','Support conversation','Re-attempt scheduled','Address update hua','Return confirm hua','Payment pending','Team review ka intezar hai. Change confirm hone tak existing booking rahegi.'],
    ta:['விநியோகச் சிக்கல் பதிவு செய்யப்பட்டது','உதவி உரையாடல்','மறு முயற்சி திட்டமிடப்பட்டது','முகவரி புதுப்பிக்கப்பட்டது','திருப்புதல் உறுதியானது','பணம் நிலுவையில் உள்ளது','குழுவின் பரிசீலனைக்காக காத்திருக்கிறது. மாற்றம் உறுதியாகும் வரை தற்போதைய முன்பதிவு தொடரும்.']
  }[c.lang]||[];
  const waiting=c.owner==='desk';
  return `<section class="customer-progress" aria-label="Delivery progress">
    ${waiting?`<p class="review-notice" role="status">${esc(copy[6])}</p>`:''}
  </section>`;
}
function handler(c){
  const desk=c.owner==='desk', stopped=c.blocked||c.phase==='opted_out';
  const canResume=['waiting','confirm','collecting'].includes(c.phase);
  const text=stopped?'Contact disabled':desk?'You’re handling this case':'Assistant is active';
  const button=stopped||desk&&!canResume?'':`<button id="take" class="secondary">${icon(desk?'spark':'headset')}${desk?'Resume assistant':'Take over'}</button>`;
  return `<footer><div class="handling">${icon(stopped?'alert':desk?'headset':'spark')}${text}${button}</div>${desk&&!stopped?composer():''}</footer>`;
}
function shipment(c){
  const facts=[
    ['store','Brand',c.brand],[reasonIcons[c.reason]||'alert','Failure reason',reasons[c.reason]||c.reason],
    ['globe','Language',languages[c.lang]||c.lang],['calendar','Failed attempt',date(c.attempted)],
    ['clock','Attempt time',time(c.attempted)+' IST']
  ];
  return `<aside class="details" aria-label="Shipment details">
    <div class="panelhead"><h2>Shipment details</h2><button id="closeDetails" class="quiet" aria-label="Close details">${icon('close')}</button></div>
    <svg class="illustration" aria-hidden="true"><use href="#parcel"/></svg>
    <div class="tracking"><span>Air waybill</span><div>${esc(c.awb)}<button class="quiet" id="copyAwb" aria-label="Copy AWB" title="Copy AWB">${icon('copy')}</button></div></div>
    <dl class="facts">${facts.map(([symbol,title,value])=>`<div><dt>${icon(symbol)}${title}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>
    <div class="assignment"><span>Assigned to</span><div><span class="assignee">${icon(c.owner==='desk'?'headset':'spark')}</span>
      ${c.owner==='desk'?'Operations desk':'Rescue assistant'}</div></div>
    <div class="sandbox">${icon('box')}${demo?'Demo · Sample data':'Sandbox pilot'}</div>
  </aside>`;
}

function backToQueue(){
  $('#shell').classList.remove('in-case');
  $('#thread').classList.remove('show-details');
  $('.row.active')?.focus({preventScroll:true});
}
function bottom(){
  const log=$('.messages');
  if(log){pinned=true;log.scrollTop=log.scrollHeight;}
}
// Replace only missing data. Background refreshes leave the current view usable.
function casePlaceholder(root){
  logResize.disconnect();
  const header=`<div class="caseheader" aria-hidden="true">
    <span class="ghost tile"></span><div class="ghost-copy"><i class="ghost"></i><i class="ghost"></i></div>
    <span class="ghost action"></span></div>`;
  const chat=`<div class="ghost-log" aria-hidden="true">
    <i class="ghost"></i><i class="ghost"></i><i class="ghost"></i><i class="ghost"></i>
    </div><div class="ghost-footer" aria-hidden="true"><i class="ghost"></i></div>`;
  root.setAttribute('aria-busy','true');
  root.innerHTML=customer?header+chat:`
    <section class="conversation">
      ${header}
      <div class="tabs ghost-tabs" aria-hidden="true"><i class="ghost"></i><i class="ghost"></i></div>
      ${chat}
    </section>
    <aside class="details" aria-hidden="true">
      <div class="panelhead"><i class="ghost"></i></div>
      <div class="illustration ghost"></div>
      <div class="tracking ghost-copy"><i class="ghost"></i><i class="ghost"></i></div>
      <div class="ghost-facts">${'<div><i class="ghost"></i><i class="ghost"></i></div>'.repeat(5)}</div>
    </aside>`;
  if(!customer){
    const back=document.createElement('button');
    back.className='quiet';
    back.id='back';
    back.setAttribute('aria-label','Back to queue');
    back.innerHTML=icon('back-arrow');
    back.onclick=backToQueue;
    root.querySelector('.conversation').prepend(back);
  }
}
function deskBusy(loading){
  $('.queue').inert=loading;
  $('#add').disabled=loading;
  for(const target of [$('#metrics'),$('.queue')])target.setAttribute('aria-busy',String(loading));
}
function deskPlaceholder(){
  deskBusy(true);
  $('#load-status').textContent='Loading shipments';
  $('#metrics').innerHTML=`<div class="metric" aria-hidden="true">
    <i class="ghost"></i><i class="ghost"></i><i class="ghost"></i>
  </div>`.repeat(4);
  $('#rows').innerHTML=`<div class="ghost-row" aria-hidden="true">
    <i class="ghost tile"></i><div class="ghost-copy"><i class="ghost"></i>
    <i class="ghost"></i><i class="ghost"></i></div><i class="ghost"></i>
  </div>`.repeat(8);
  casePlaceholder($('#thread'));
}
function finishInitialLoad(){
  if(!$('.queue').inert)return;
  $('#desk-issue').hidden=true;
  $('main').hidden=false;
  deskBusy(false);
  $('#load-status').textContent='';
}
function retryPanel(root,title,message,retry){
  $('#load-status').textContent='';
  root.setAttribute('aria-busy','false');
  root.innerHTML=empty(title,message);
  const button=document.createElement('button');
  button.className='secondary';
  button.textContent='Try again';
  button.onclick=retry;
  root.querySelector('.empty').append(button);
}
function deskUnavailable(){
  $('#load-status').textContent='';
  $('#live').textContent='Offline';
  $('#live').className='';
  $('main').hidden=true;
  $('#desk-issue').hidden=false;
  retryPanel($('#desk-issue'),'Desk unavailable','Couldn’t load your shipments. Check your connection and try again.',()=>location.reload());
}
function renderCase(c){
  const root=customer?$('#customer'):$('#thread');
  root.setAttribute('aria-busy','false');
  $('#load-status').textContent='';
  const signature=JSON.stringify([tab,newestEvent,c]);
  if(signature===lastView)return;
  logResize.disconnect();
  const input=root.querySelector('.send input');
  const focused=input && input===document.activeElement && root.dataset.id===c.id;
  const historyTop=root.dataset.id===c.id?root.querySelector('.history')?.scrollTop:0;
  const oldLog=root.querySelector('.messages');
  const top=oldLog && root.dataset.id===c.id && !pinned ? oldLog.scrollTop:null;
  root.dataset.id=c.id;
  lastView=signature;
  const desk=c.owner==='desk', stopped=c.blocked||c.phase==='opted_out';
  if(customer){
    const trackingOpen=!!root.querySelector('#tracking-dialog[open]');
    root.innerHTML=`<header>${merchantMark(c.brand)}<div><h2>${esc(c.brand)}</h2>
      <p>${esc(c.awb)} · ${desk?'Operations':'Delivery support'}</p></div>
      <div class="customer-status" aria-label="Delivery status">${badge(c)}</div>
      <button id="track-toggle" class="secondary" aria-haspopup="dialog">Track shipment</button></header>
      <div class="customer-body"><aside class="customer-track" data-tracking-content>${trackingContent(c)}</aside>
      <section class="customer-chat">${customerProgress(c)}${messages(c)}
      ${stopped?'<p role="status">Chat closed</p>':composer()}</section></div>
      <dialog id="tracking-dialog" aria-label="Shipment tracking"><button id="track-close" class="quiet" aria-label="Close tracking">${icon('close')}</button>
      <div data-tracking-content>${trackingContent(c)}</div></dialog>`;
    const dialog=$('#tracking-dialog');
    $('#track-toggle').onclick=()=>dialog.showModal();
    $('#track-close').onclick=()=>dialog.close();
    if(trackingOpen)dialog.showModal();
    loadTracking(c);
  }else{
    const url=demo?'#preview':'#chat='+encodeURIComponent(c.id)+'&token='+encodeURIComponent(c.invite);
    root.innerHTML=`<section class="conversation">
      <div class="caseheader">
        <button id="back" class="quiet" aria-label="Back to queue">${icon('back-arrow')}</button>
        ${merchantMark(c.brand)}
        <div class="case-title"><h2 title="${esc(c.brand)}">${esc(c.brand)}</h2><span title="${esc(c.awb)}">${esc(c.awb)}</span></div>${badge(c)}
        <a class="secondary" href="${url}" rel="noopener" target="_blank" aria-label="Customer view" title="Customer view"><span>Customer view</span>${icon(demo?'person':'out')}</a>
        <button id="showDetails" class="quiet" aria-label="Show shipment details">${icon('panel')}</button>
      </div>
      <div class="tabs">${[['messages','msg','Conversation'],['history','history','Timeline']].map(([name,symbol,title])=>
        `<button data-tab="${name}" aria-pressed="${tab===name}">${icon(symbol)}${title}</button>`).join('')}${reasonLabel(c.reason)}</div>
      ${tab==='history'?history(c):messages(c)+handler(c)}
    </section>`+shipment(c);
    if(demo){
      const preview=$('.caseheader a');
      preview.removeAttribute('target');
      preview.onclick=e=>{
        e.preventDefault();
        $('#preview h2').innerHTML=merchantMark(c.brand)+esc(c.brand);
        $('#preview-chat').innerHTML=messages(c,true);
        const form=$('#preview-send'), field=form.querySelector('input');
        field.value='';
        form.hidden=c.phase==='opted_out';
        form.onsubmit=async event=>{
          event.preventDefault();
          const text=field.value.trim();
          if(!text)return;
          const log=$('#preview .messages');
          showPending(log,c.id,text,expectsAssistantReply(c));
          field.readOnly=true;field.value='';
          try{
            const [updated]=await Promise.all([api('chat/'+c.id,{text}),briefTyping()]);
            pendingReplies.delete(c.id);
            field.value='';
            $('#preview-chat').innerHTML=messages(updated,true);
            const log=$('#preview .messages');
            log.scrollTop=log.scrollHeight;
            form.hidden=updated.phase==='opted_out';
            await refresh();
            if(!form.hidden)field.focus();
          }catch(error){field.value=text;notify(error.message);}
          finally{pendingReplies.delete(c.id);$('#preview .pending-reply')?.remove();field.readOnly=false;}
        };
        $('#preview').showModal();
        const log=$('#preview .messages');
        log.scrollTop=log.scrollHeight;
      };
    }
    if(tab==='history'){
      $('.history').scrollTop=historyTop||0;
      $('#event-order').onclick=()=>{
        newestEvent=!newestEvent;
        renderCase(c);
        $('.history').scrollTop=0;
        $('#event-order').focus({preventScroll:true});
      };
    }
    $('#back').onclick=backToQueue;
    $('#showDetails').onclick=()=>{root.classList.add('show-details');$('#closeDetails').focus();};
    $('#closeDetails').onclick=()=>{root.classList.remove('show-details');$('#showDetails').focus();};
    $('#copyAwb').onclick=async ()=>{
      try{await navigator.clipboard.writeText(c.awb);notify('AWB copied');}
      catch{notify('Select the AWB to copy it manually.');}
    };
    root.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{
      tab=b.dataset.tab;renderCase(c);$('[data-tab="'+tab+'"]').focus();
    });
    if($('#take')) $('#take').onclick=async ev=>{
      const btn=ev.currentTarget;
      btn.disabled=true;btn.setAttribute('aria-busy','true');
      try{await api('desk/'+c.id,{command:desk?'resume':'take'});await refresh();}
      catch(e){notify(e.message);}
      finally{btn.disabled=false;btn.removeAttribute('aria-busy');}
    };
  }
  const log=root.querySelector('.messages');
  if(log){
    pinned=top===null;
    log.scrollTop=pinned?log.scrollHeight:top;
    log.onscroll=()=>{
      if(log.clientHeight)pinned=log.scrollHeight-log.scrollTop-log.clientHeight<32;
    };
    logResize.observe(log);
  }
  const form=root.querySelector('.send');
  if(form){
    const field=form.querySelector('input');
    field.value=drafts.get(c.id)||'';
    const button=form.querySelector('button');
    const updateSend=()=>{button.disabled=field.readOnly||!field.value.trim();};
    updateSend();
    field.oninput=()=>{drafts.set(c.id,field.value);updateSend();};
    if(focused)field.focus();
    form.onsubmit=async ev=>{
      ev.preventDefault();
      if(!field.value.trim()||field.readOnly)return;
      button.disabled=true;
      button.setAttribute('aria-busy','true');
      const body={text:field.value.trim()};
      if(!customer)body.command='send';
      field.readOnly=true;
      if(customer){
        const log=root.querySelector('.messages');
        if(log)showPending(log,c.id,body.text,expectsAssistantReply(c));
        field.value='';
      }
      try{
        const request=api((customer?'chat/':'desk/')+c.id,body,crypto.randomUUID());
        if(customer)await Promise.all([request,briefTyping()]);
        else await request;
        pendingReplies.delete(c.id);
        drafts.delete(c.id);
        field.value='';await refresh();
        if(c.id===active){bottom();root.querySelector('.send input')?.focus();}
      }catch(e){if(customer)field.value=body.text;notify(e.message);}
      finally{
        pendingReplies.delete(c.id);
        root.querySelector('.pending-reply')?.remove();
        button.removeAttribute('aria-busy');field.readOnly=false;updateSend();
      }
    };
  }
}
async function selectCase(id,open=false){
  const request=++requestNumber;
  if(open){
    $('#shell').classList.add('in-case');
    bottom();
  }
  if(id!==active||open){
    $('#thread').classList.remove('show-details');
    tab='messages';
  }
  active=id;
  renderList();
  const root=$('#thread');
  if(!id){
    lastView='';
    logResize.disconnect();
    root.dataset.id='';
    $('#load-status').textContent='';
    root.setAttribute('aria-busy','false');
    root.innerHTML=empty('No case selected','Open a case or adjust your filters.');
    $('#shell').classList.remove('in-case');
    return;
  }
  if(root.dataset.id!==id||!lastView){
    lastView='';
    root.dataset.id=id;
    if(root.getAttribute('aria-busy')!=='true')casePlaceholder(root);
    $('#load-status').textContent='Loading conversation';
  }
  try{
    const c=await api('desk/'+id);
    if(request!==requestNumber)return;
    renderCase(c);
    if(open && tab==='messages' && !document.hidden){
      markRead(c);renderList();
    }
    if(open){bottom();if($('#back').offsetWidth)$('#back').focus({preventScroll:true});}
  }catch(e){
    if(request!==requestNumber)return;
    if(!lastView){
      retryPanel(root,'Could not load case','The shipment queue is still available.',
        ()=>selectCase(id,true).catch(error=>notify(error.message)));
      $('#shell').classList.remove('in-case');
    }
    throw e;
  }
}
function applyFilters(){
  const visible=visibleRows();
  $('#rows').scrollTop=0;
  if(visible.some(c=>c.id===active))renderList();
  else selectCase(visible[0]?.id).catch(e=>notify(e.message));
}
async function refresh(){
  if(polling){pending=true;return;}
  polling=true;
  const selection=requestNumber;
  try{
    if(customer){
      const c=await api('chat/'+encodeURIComponent(active));
      renderCase(c);loadTracking(c);return;
    }
    const all=[];
    for(let offset=0; ;offset+=100){
      const page=await api('desk?offset='+offset);
      all.push(...page);
      if(!page.hasMore && page.length<100)break;
    }
    rows=[...new Map(all.map(c=>[c.id,c])).values()];
    await fillLegacySummaries(rows);
    checkAlerts(rows);

    metrics();
    finishInitialLoad();
    const visible=visibleRows();
    if(selection===requestNumber)await selectCase(visible.some(c=>c.id===active)?active:visible[0]?.id);
    else renderList();
    $('#live').textContent=demo?'Demo':'Live';$('#live').className=demo?'sample':'good';
  }catch(e){
    $('#live').textContent='Offline';$('#live').className='';
    if(customer&&!lastView){
      $('#load-status').textContent='';
      retryPanel($('#customer'),'Chat unavailable','If the link has expired, ask the delivery desk for a fresh link.',()=>{
        casePlaceholder($('#customer'));
        refresh();
      });
    }else if(!customer&&!lastMetrics){
      deskUnavailable();
    }else notify(e.message);
  }finally{polling=false;if(pending){pending=false;refresh();}}
}
function leaveDesk(expired=false){
  clearInterval(pollInterval);
  $('#shell').hidden=true;
  if(!demo)sessionStorage.removeItem(sessionKey);
  location.replace(expired?'./?expired':'./');
}
function show(){
  if(customer){
    $('#customer').hidden=false;
    $('#load-status').textContent='Loading conversation';
    casePlaceholder($('#customer'));
  }
  refresh();
  if(demo)return;
  clearInterval(pollInterval);
  pollInterval=setInterval(()=>{if(!document.hidden||(!customer&&alertsOn))refresh();},customer?4000:8000);
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!demo)refresh();});
window.addEventListener('focus',()=>{if(!demo&&!document.hidden)refresh();});
async function init(){
  if(customer){show();return;}
  if(!demo&&!session){leaveDesk();return;}
  $('.brand').innerHTML=mark+'Rescue';
  $('#exit').onclick=()=>leaveDesk();
  updateAlerts();
  $('#alerts').onclick=async()=>{
    if(!('Notification' in window))return;
    if(alertsOn&&Notification.permission==='granted')alertsOn=false;
    else{
      try{alertsOn=(await Notification.requestPermission())==='granted';}
      catch{alertsOn=false;}
      if(!alertsOn)notify('Browser notifications are not enabled. Unread counts remain available.');
    }
    try{localStorage.setItem('rescue-alerts-v1',alertsOn?'on':'off');}catch{}
    alertBaseline=null;updateAlerts();
  };
  deskPlaceholder();
  $('#shell').hidden=false;
  addEventListener('pageshow',e=>{
    if(e.persisted&&!demo&&session!==sessionStorage.getItem(sessionKey))location.replace('./');
  });
  if(demo){
    const {createDemo}=await import('./demo.js');
    demoApi=createDemo();
    document.title='Demo · Rescue';
    $('#exit span').textContent='Exit demo';
    $('#exit').title='Exit demo';
    $('#exit').setAttribute('aria-label','Exit demo');
    $('#preview button').onclick=()=>$('#preview').close();
    $('#source').value='sample';
    $('#source').closest('label').hidden=true;
    $('#open-title').textContent='Open a demo case';
    $('#newfields p').textContent='This sample stays in this tab. Refreshing resets the demo.';
    $('#guide p').textContent='These numbers reflect the sample cases in this tab. Filters only change the queue.';
    $('#metrics').setAttribute('aria-label','Demo metrics');
  }else{
    const config=await api('config');
    if(session==='local'&&!config.local){
      leaveDesk(true);
      return;
    }
    if(!config.sandboxTools){
      $('#source').value='lookup';
      $('#source').closest('label').hidden=true;
    }
  }
  for(const [key,value] of Object.entries(reasons)){
    $('#newreason').add(new Option(value,key));
  }

  $('#query').oninput=applyFilters;
  setupCalendar();
  setupReasons();
  $('#rows').onkeydown=e=>{
    if(!['ArrowDown','ArrowUp','Home','End'].includes(e.key))return;
    const current=e.target.closest('.row');
    if(!current)return;
    e.preventDefault();
    const next={ArrowDown:current.nextElementSibling,ArrowUp:current.previousElementSibling,
      Home:current.parentElement.firstElementChild,End:current.parentElement.lastElementChild};
    next[e.key]?.focus();
  };
  $('#rows').onclick=e=>{
    if(e.target.closest('#clearFilters')){
      resetFilters();applyFilters();$('#query').focus();
      return;
    }
    const row=e.target.closest('[data-id]');if(!row)return;
    selectCase(row.dataset.id,true).catch(e=>notify(e.message));
  };
  document.querySelectorAll('nav button').forEach(btn=>btn.onclick=()=>{
    filter=btn.dataset.filter;applyFilters();
  });
  $('#definitions').innerHTML=measures.map(([title,symbol,description])=>
    `<dt>${icon(symbol)}${title}</dt><dd>${description}</dd>`).join('');
  $('#chartNote').textContent='Each line shows the running value after successive case openings and resolutions. Each chart has its own scale.';
  $('#metrics').onclick=e=>{if(e.target.closest('button'))$('#guide').showModal();};
  $('#guide button').onclick=()=>$('#guide').close();
  document.addEventListener('keydown',e=>{
    if($('dialog[open]')||$('#shell').hidden||e.ctrlKey||e.metaKey||e.altKey)return;
    if(e.key==='Escape'&&$('#thread').classList.contains('show-details'))$('#closeDetails')?.click();
    else if(e.key==='Escape'&&$('#back')?.offsetWidth)backToQueue();
    else if(e.key==='/'&&!e.target.matches('input,select,textarea')&&$('#query').offsetWidth){
      e.preventDefault();$('#query').focus();
    }
  });
  $('#add').onclick=()=>{$('#formerror').textContent='';$('#open').showModal();};
  $('#dismiss').onclick=$('#cancel').onclick=()=>$('#open').close();
  $('#source').onchange=()=>{
    const existing=$('#source').value==='lookup';
    $('#awbfield').hidden=!existing;$('#newfields').hidden=existing;$('#awb').required=existing;
  };
  $('#source').onchange();
  $('#newcase').onsubmit=async e=>{
    e.preventDefault();const btn=e.submitter;btn.disabled=true;btn.setAttribute('aria-busy','true');
    $('#formerror').textContent='';
    try{
      const sample=$('#source').value==='sample';
      const result=await api('desk/'+(sample?'sample':'open'),sample?
        {language:$('#language').value,reason:$('#newreason').value}:{awb:$('#awb').value});
      tab='messages';resetFilters();
      $('#thread').classList.remove('show-details');
      $('#shell').classList.add('in-case');
      $('#rows').scrollTop=0;
      $('#open').close();
      try{await selectCase(result.id,true);}catch(e){notify(e.message);}
      await refresh();
    }catch(e){$('#formerror').textContent=e.message;}
    finally{btn.disabled=false;btn.removeAttribute('aria-busy');}
  };
  show();
}
init().catch(()=>{
  if(customer)notify('Unable to load the chat. Please refresh to try again.');
  else deskUnavailable();
});
