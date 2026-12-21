'use strict';
const $ = selector => document.querySelector(selector);
const reasons = {
  CUSTOMER_NOT_REACHABLE:'Unreachable', ADDRESS_ISSUE:'Address issue',
  FUTURE_DELIVERY_REQUESTED:'Later delivery', COD_NOT_READY:'Cash unavailable',
  CUSTOMER_REFUSED:'Delivery refused'
};
const phases = {waiting:'Awaiting reply',confirm:'Confirming',collecting:'Collecting details',scheduled:'Scheduled',
  returned:'Return confirmed',updated:'Address updated',prepaid:'Payment pending',opted_out:'Opted out',
  closed:'Closed',executing:'Updating TMS',uncertain:'Unverified',desk:'Desk review',review:'Needs review'};
const icon = id => '<svg aria-hidden="true"><use href="#'+id+'"/></svg>';
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const time = stamp => new Date(stamp).toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kolkata'});
const empty = (title,text) => '<div class="empty">'+icon('box')+'<h2>'+esc(title)+'</h2><p>'+esc(text)+'</p></div>';
const badge = c => {
  const phase = c.blocked ? 'opted_out' : c.owner==='desk' && !['opted_out','uncertain'].includes(c.phase) ? 'desk' : c.phase;
  return '<span class="pill '+esc(phase)+'">'+esc(phases[phase] || phase)+'</span>';
};
const invite = new URLSearchParams(location.hash.slice(1));
const customer = invite.has('chat');
let auth = invite.get('token') || '', active = invite.get('chat') || '', rows=[], filter='all', tab='messages';
let lastView='', timer, polling=false, pending=false, pollInterval, config;
const errors = {quota_busy:'The sandbox is busy. Try again in a minute.',no_unique_open_ndr:'No single open report was found for this AWB.',
  suppressed:'Contact is disabled for this customer.',sandbox_unavailable:'The TMS did not respond. Check the queue before retrying.',
  restricted_message:'Please remove promises or concessions.',case_changed:'Case changed. Review the latest messages.',
  sandbox_tools_off:'Creating test shipments is disabled.',shipment_unavailable:'This shipment cannot be contacted.'};
function notify(message){
  $('#toast').textContent=message;$('#toast').hidden=false;
  clearTimeout(timer);timer=setTimeout(()=>$('#toast').hidden=true,4500);
}
async function api(path,body,mid){
  const headers={};
  if(auth) headers.Authorization='Bearer '+auth;
  if(mid) headers['X-Message-ID']=mid;
  if(body) headers['Content-Type']='application/json';
  const res=await fetch(window.RESCUE_API+'/api/'+path,{method:body?'POST':'GET',headers,body:body?JSON.stringify(body):undefined,cache:'no-store'});
  const data=await res.json();
  if(!res.ok){
    if(!customer && [401,403].includes(res.status) && ['access_denied','sign_in_required'].includes(data.error)){
      clearInterval(pollInterval);$('#login').hidden=false;$('#shell').hidden=true;
    }
    throw new Error(errors[data.error] || 'Request failed. Check access and try again.');
  }
  return data;
}
function metrics(){
  const durations=rows.filter(c=>c.resolved).map(c=>Math.max(0,(Date.parse(c.resolved)-Date.parse(c.attempted))/60000)).sort((a,b)=>a-b);
  const n=durations.length, m=(durations[Math.floor(n/2)]+durations[Math.floor((n-1)/2)])/2;
  const scheduled=rows.filter(c=>c.phase==='scheduled').length;
  const cards=[['Contacted','msg',rows.length],['Resolved','check',n],
    ['Rescue rate · scheduled','trend',rows.length?Math.round(100*scheduled/rows.length)+'%':'—'],
    ['Median resolution','clock',!n?'—':m<1?'<1 min':m<60?Math.round(m)+' min':(m/60).toFixed(1)+' h']];
  $('#metrics').innerHTML=cards.map(([name,symbol,value])=>'<div class="metric"><div class="cardtop">'+name+icon(symbol)+'</div><strong>'+value+'</strong></div>').join('');
  for(const btn of document.querySelectorAll('nav button')){
    btn.querySelector('b').textContent=rows.filter(c=>inFilter(c,btn.dataset.filter)).length;
    btn.classList.toggle('active',filter===btn.dataset.filter);
  }
}
function inFilter(c,which){return which==='all'|| c.owner===which || c.phase===which;}
function renderList(){
  const q=$('#query').value.toLowerCase().trim();
  const visible=rows.filter(c=>inFilter(c,filter) && (!$('#reason').value || c.reason===$('#reason').value)
    && (c.awb+' '+c.brand).toLowerCase().includes(q));
  $('#count').textContent=visible.length;
  $('#rows').innerHTML=visible.map(c=>'<button class="row '+(c.id===active?'active':'')+'" data-id="'+esc(c.id)+'">'+
    '<span class="avatar">'+esc(c.brand.slice(0,2).toUpperCase())+'</span><span class="rowbody"><span class="rowhead"><strong>'+
    esc(c.awb)+'</strong><time>'+time(c.latest)+'</time></span><p>'+esc(c.brand)+' · '+esc(reasons[c.reason])+'</p>'+badge(c)+'</span></button>').join('')
    || empty('No matching cases',rows.length?'Try a different filter.':'Open a sandbox shipment to begin.');
}
function messages(c){
  return '<div class="messages" role="log">'+c.events.filter(e=>e.text).map(e=>'<div class="bubble '+esc(e.type)+'"><b>'+
    ({agent:'Rescue assistant',operator:'Operations',customer:customer?'You':'Customer'})[e.type]+'</b>'+esc(e.text)+'<time>'+time(e.at)+'</time></div>').join('')+'</div>';
}
function history(c){
  return '<div class="history">'+c.events.map(e=>'<div class="step">'+esc(e.type.replaceAll('_',' '))+'<time>'+
    esc(new Date(e.at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'}))+' IST</time></div>').join('')+'</div>';
}
function composer(){
  return '<form class="send"><input required maxlength="1200" aria-label="Message" placeholder="Type a message…" autocomplete="off"><button aria-label="Send" class="primary">'+icon('send')+'</button></form>';
}
function renderCase(c){
  const root=customer?$('#customer'):$('#thread');
  const signature=JSON.stringify([tab,c]);
  if(signature===lastView)return;
  const input=root.querySelector('.send input');
  const draft=root.dataset.id===c.id ? input?.value : '';
  const focused=input && input===document.activeElement;
  root.dataset.id=c.id;
  lastView=signature;
  const desk=c.owner==='desk', stopped=c.blocked||c.phase==='opted_out';
  const url='#chat='+encodeURIComponent(c.id)+'&token='+encodeURIComponent(c.invite);
  if(customer){
    root.innerHTML='<header><div class="avatar">'+icon('box')+'</div><div><h2>'+esc(c.brand)+'</h2><p>'+esc(c.awb)+' · '+(desk?'Operations':'Delivery support')+'</p></div></header>'+
      messages(c)+(stopped?'<p role="status" style="color:#43545b;padding:16px">Chat closed</p>':composer());
  }else{
    const canResume=['waiting','confirm','collecting'].includes(c.phase);
    const button=stopped||desk&&!canResume?'':'<button id="take">'+icon('person')+(desk?'Resume assistant':'Take over')+'</button>';
    root.innerHTML='<div class="caseheader"><div><h2>'+esc(c.awb)+'</h2><p>'+esc(c.brand)+' · '+esc(c.lang.toUpperCase())+'</p></div>'+
      '<a href="'+url+'" rel="noopener" target="_blank">Customer view'+icon('out')+'</a></div>'+
      '<div class="tabs"><button data-tab="messages" class="'+(tab==='messages'?'active':'')+'">Conversation</button><button data-tab="history" class="'+(tab==='history'?'active':'')+'">Timeline</button></div>'+
      '<div class="subhead">'+badge(c)+button+'</div>'+(tab==='history'?history(c):messages(c)+(desk&&!stopped?composer():''));
    root.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{tab=b.dataset.tab;renderCase(c);});
    if($('#take')) $('#take').onclick=async ev=>{
      ev.currentTarget.disabled=true;
      try{await api('desk/'+c.id,{command:desk?'resume':'take'});await refresh();}
      catch(e){notify(e.message);lastView='';renderCase(c);}
    };
  }
  const log=root.querySelector('.messages');
  if(log) log.scrollTop=log.scrollHeight;
  const form=root.querySelector('.send');
  if(form){
    const field=form.querySelector('input');
    field.value=draft||'';
    if(focused)field.focus();
    form.onsubmit=async ev=>{
      ev.preventDefault();
      if(!field.value.trim())return;
      const button=form.querySelector('button');
      button.disabled=true;
      const body={text:field.value.trim()};
      if(!customer)body.command='send';
      field.readOnly=true;
      try{
        await api((customer?'chat/':'desk/')+c.id,body,crypto.randomUUID());
        field.value='';await refresh();root.querySelector('.send input')?.focus();
      }catch(e){notify(e.message);}
      finally{button.disabled=false;field.readOnly=false;}
    };
  }
}
async function refresh(){
  if(polling){pending=true;return;}
  polling=true;
  try{
    if(customer){renderCase(await api('chat/'+encodeURIComponent(active)));return;}
    const all=[];
    for(let offset=0; ;offset+=100){
      const page=await api('desk?offset='+offset);
      all.push(...page);
      if(page.length<100)break;
    }
    rows=[...new Map(all.map(c=>[c.id,c])).values()];
    if(!active && rows.length)active=rows[0].id;
    metrics();renderList();
    if(active){
      const id=active,c=await api('desk/'+id);
      if(id===active)renderCase(c);
    }else $('#thread').innerHTML=empty('No conversation selected','Open a case to see messages and its TMS timeline.');
    $('#live').textContent='Live';$('#live').className='good';
  }catch(e){
    $('#live').textContent='Offline';$('#live').className='';
    if(customer)$('#customer').innerHTML=empty('Chat unavailable','Check your invite or try again later.');
    notify(e.message);lastView='';
  }finally{polling=false;if(pending){pending=false;refresh();}}
}
function show(){
  $('#login').hidden=true;$('#shell').hidden=customer;$('#customer').hidden=!customer;
  refresh();clearInterval(pollInterval);
  pollInterval=setInterval(()=>{if(!document.hidden)refresh();},customer?4000:8000);
}
async function init(){
  if(customer){show();return;}
  document.querySelectorAll('.brand').forEach(el=>el.innerHTML=icon('box')+'Rescue');
  for(const [key,value] of Object.entries(reasons)){
    $('#reason').add(new Option(value,key));$('#newreason').add(new Option(value,key));
  }
  $('#query').oninput=renderList;$('#reason').onchange=renderList;
  $('#rows').onclick=async e=>{
    const row=e.target.closest('button');if(!row)return;
    active=row.dataset.id;tab='messages';renderList();
    try{const c=await api('desk/'+active);if(c.id===active)renderCase(c);}
    catch(e){notify(e.message);}
    if(innerWidth<780)$('#thread').scrollIntoView({behavior:'smooth'});
  };
  document.querySelectorAll('nav button').forEach(btn=>btn.onclick=()=>{
    filter=btn.dataset.filter;metrics();renderList();
  });
  $('#add').onclick=()=>{$('#formerror').textContent='';$('#open').showModal();};
  $('#cancel').onclick=()=>$('#open').close();
  $('#source').onchange=()=>{
    const existing=$('#source').value==='lookup';
    $('#awbfield').hidden=!existing;$('#newfields').hidden=existing;$('#awb').required=existing;
  };
  $('#newcase').onsubmit=async e=>{
    e.preventDefault();const btn=e.submitter;btn.disabled=true;
    $('#formerror').textContent='';
    try{
      const sample=$('#source').value==='sample';
      const result=await api('desk/'+(sample?'sample':'open'),sample?
        {language:$('#language').value,reason:$('#newreason').value}:{awb:$('#awb').value});
      active=result.id;tab='messages';filter='all';$('#query').value='';$('#reason').value='';
      const c=await api('desk/'+active);
      renderCase(c);
      $('#open').close();await refresh();
    }catch(e){$('#formerror').textContent=e.message;}
    finally{btn.disabled=false;}
  };
  config=await api('config');
  if(config.local){show();return;}
  $('#login').hidden=false;
  $('#login form').onsubmit=async e=>{
    e.preventDefault();const [email,password]=e.target.querySelectorAll('input');
    try{
      const r=await fetch(config.url+'/auth/v1/token?grant_type=password',{method:'POST',
        headers:{apikey:config.anon,'Content-Type':'application/json'},
        body:JSON.stringify({email:email.value,password:password.value})});
      password.value='';
      if(!r.ok)throw Error();
      auth=(await r.json()).access_token;show();
    }catch{notify('Sign-in failed. Check your operator account.');}
  };
}
init().catch(()=>notify('Unable to connect to the backend.'));
