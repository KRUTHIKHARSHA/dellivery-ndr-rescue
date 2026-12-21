'use strict';

const $ = selector => document.querySelector(selector);
const sessionKey = 'rescue.operator';
const email = $('#email'), password = $('#password');
const demoEmail = $('#demo-email').textContent;
const demoPassword = $('#demo-password').textContent;

function enterDesk(session){
  sessionStorage.setItem(sessionKey, session);
  location.assign('./desk');
}

function showPassword(show){
  password.type=show?'text':'password';
  const label=show?'Hide password':'Show password';
  $('#reveal').setAttribute('aria-label',label);
  $('#reveal').title=label;
  $('#slash').toggleAttribute('hidden',!show);
}

async function settings(){
  const response=await fetch(window.RESCUE_API+'/api/config',{cache:'no-store'});
  if(!response.ok)throw Error();
  return response.json();
}

function login(){
  // Keep existing customer links working without loading the operator desk.
  if(new URLSearchParams(location.hash.slice(1)).has('chat')){
    location.replace('./desk'+location.hash);
    return;
  }
  addEventListener('pageshow',()=>{
    sessionStorage.removeItem(sessionKey);
    password.value='';
    showPassword(false);
    $('#submit').disabled=false;
    $('#submit').removeAttribute('aria-busy');
    $('#error').hidden=!location.search.includes('expired');
    $('#error').textContent='Your session ended or access was denied. Sign in again.';
  });
  $('#reveal').onclick=()=>showPassword(password.type==='password');
  $('#fill').onclick=()=>{
    email.value=demoEmail;
    password.value=demoPassword;
    $('details').open=false;
    $('#error').hidden=true;
    $('#submit').focus();
  };
  $('#pilot').onclick=e=>{e.preventDefault();enterDesk('local');};
  if(['localhost','127.0.0.1'].includes(location.hostname)){
    settings().then(config=>{$('#pilot').hidden=!config.local;}).catch(()=>{});
  }
  $('#signin').onsubmit=async e=>{
    e.preventDefault();
    const user=email.value.trim().toLowerCase();
    $('#error').hidden=true;
    if(user===demoEmail){
      if(password.value===demoPassword){
        location.assign($('#demo').href);
        return;
      }
      $('#error').textContent='Check the demo password or choose Try the demo.';
      $('#error').hidden=false;
      return;
    }
    $('#submit').disabled=true;
    $('#submit').setAttribute('aria-busy','true');
    try{
      const config=await settings();
      if(!config.url||!config.anon)throw Error();
      const response=await fetch(config.url+'/auth/v1/token?grant_type=password',{
        method:'POST',headers:{apikey:config.anon,'Content-Type':'application/json'},
        body:JSON.stringify({email:user,password:password.value})
      });
      if(!response.ok)throw Error();
      const {access_token}=await response.json();
      if(!access_token)throw Error();
      enterDesk(access_token);
    }catch{
      $('#error').textContent='Couldn’t sign in. Check your connection and operator credentials.';
      $('#error').hidden=false;
      $('#submit').disabled=false;
      $('#submit').removeAttribute('aria-busy');
    }finally{password.value='';}
  };
}
login();
