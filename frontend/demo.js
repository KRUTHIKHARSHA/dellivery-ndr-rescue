// In-memory fixtures. This module never contacts the backend or persists messages.
export function createDemo(){
  const cases=[];
  const now=Date.now();
  const at=minutes=>new Date(now-minutes*60000).toISOString();
  const greetings={
    en:'We couldn’t deliver your parcel. Would you like us to try again?',
    hi:'आपका पार्सल डिलीवर नहीं हो सका। क्या हम दोबारा कोशिश करें?',
    hinglish:'Aapka parcel deliver nahi ho paya. Kya hum dobara try karein?',
    ta:'உங்கள் பார்சலை வழங்க முடியவில்லை. மீண்டும் முயற்சி செய்யலாமா?'
  };
  function add(brand,lang,reason,age,phase='waiting',reply='',followup='',desk=false){
    const id=String(cases.length+1);
    const created=age?at(age):new Date().toISOString();
    const events=[{type:'ndr_received',at:created},{type:'agent',text:greetings[lang],at:created}];
    const append=(type,minutes,text)=>events.push({type,at:at(age-minutes),text});
    if(reply)append('customer',2,reply);
    if(followup)append('agent',3,followup);
    if(desk)append('handoff',4);
    const resolved=['scheduled','returned'].includes(phase);
    if(resolved)append('resolution_recorded',4+Number(id)%4);
    const latest=events.at(-1).at;
    const c={id,awb:'DEMO'+(820100+Number(id)),brand,lang,reason,phase,
      owner:desk?'desk':'bot',attempted:created,created,latest,events,resolved:resolved?latest:null};
    cases.unshift(c);
    return c;
  }
  const missed='CUSTOMER_NOT_REACHABLE',later='FUTURE_DELIVERY_REQUESTED';
  add('Cedar Studio','en',later,8*1440+108,'scheduled','Tomorrow morning works.','Your next attempt is scheduled for tomorrow morning.');
  add('Skyline Home','hi',missed,5*1440+92);
  add('Indigo Lane','ta',missed,3*1440+74,'waiting','ஒருவரிடம் பேச முடியுமா?','எங்கள் குழுவிடம் தெரிவிக்கிறேன்.',true);
  add('Paper Moon','en','CUSTOMER_REFUSED',2*1440+55,'returned','Please return it.','Your return has been confirmed.');
  add('Everyday Edit','hinglish','COD_NOT_READY',1440+43);
  add('Cedar Studio','hi',later,29,'scheduled','कल शाम को भेज दीजिए।','कल शाम के लिए डिलीवरी तय हो गई है।');
  add('Skyline Home','en','ADDRESS_ISSUE',17,'waiting','I need help finding the right entrance.','I’ll ask our team to help.',true);
  add('Paper Moon','en',missed,6,'confirm','Yes please. I’ll be home tomorrow morning.','Shall I book another delivery attempt for tomorrow morning?');

  return (path,body)=>{
    if(path.startsWith('desk?')){
      const offset=Number(new URLSearchParams(path.split('?')[1]).get('offset'));
      return cases.slice(offset,offset+100);
    }
    if(path==='desk/sample')return add('Cedar Studio',body.language,body.reason,0);
    const c=cases.find(row=>'desk/'+row.id===path || 'chat/'+row.id===path);
    if(!c)throw Error('This action is unavailable in the demo.');
    if(body){
      if(path.startsWith('chat/')){
        const text=String(body.text||'').trim();
        if(!text || c.phase==='opted_out')throw Error('This demo chat is closed.');
        const stamp=new Date().toISOString();
        c.events.push({type:'customer',text,at:stamp});
        if(/^stop[.! ]*$/i.test(text)){
          c.phase='opted_out';
          c.events.push({type:'opt_out',at:stamp});
        }else if(c.owner==='bot'){
          const confirming=c.phase==='confirm' && /^(yes|confirm|ok|okay|हाँ|हां|ஆம்|சரி)[.! ]*$/i.test(text);
          if(confirming){
            c.phase='scheduled';c.resolved=stamp;
            c.events.push({type:'agent',text:'Demo: Your re-attempt is confirmed.',at:stamp},{type:'resolution_recorded',at:stamp});
          }else{
            c.phase='confirm';
            const reply={en:'Demo: Shall I request another delivery attempt? Please confirm.',hi:'क्या हम दोबारा डिलीवरी का अनुरोध करें? कृपया पुष्टि करें।',hinglish:'Kya hum dobara delivery request karein? Please confirm.',ta:'மீண்டும் டெலிவரி செய்யக் கோரலாமா? உறுதிப்படுத்தவும்.'}[c.lang];
            c.events.push({type:'agent',text:reply,at:stamp});
          }
        }
        c.latest=stamp;
        cases.splice(cases.indexOf(c),1);cases.unshift(c);
        return c;
      }
      const type={take:'human_takeover',resume:'bot_resumed',send:'operator'}[body.command];
      if(!type)throw Error('This action is unavailable in the demo.');
      if(body.command!=='send')c.owner=body.command==='take'?'desk':'bot';
      c.latest=new Date().toISOString();
      c.events.push({type,text:body.text,at:c.latest});
      cases.splice(cases.indexOf(c),1);
      cases.unshift(c);
    }
    return c;
  };
}
