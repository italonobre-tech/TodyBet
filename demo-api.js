'use strict';
// Adaptador exclusivo para apresentação via file://. Não é autenticação de produção.
if(location.protocol==='file:'){
 const STORE='tody_offline_v1',SESSION='tody_offline_session';
 const originalFetch=window.fetch.bind(window);
 const result=(status,data)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
 const read=()=>JSON.parse(localStorage.getItem(STORE)||'{"users":{}}');
 const write=data=>localStorage.setItem(STORE,JSON.stringify(data));
 const active=db=>db.users[sessionStorage.getItem(SESSION)];
 async function hash(password,salt){const key=await crypto.subtle.importKey('raw',new TextEncoder().encode(password),'PBKDF2',false,['deriveBits']);const bits=await crypto.subtle.deriveBits({name:'PBKDF2',salt:new TextEncoder().encode(salt),iterations:100000,hash:'SHA-256'},key,256);return [...new Uint8Array(bits)].map(x=>x.toString(16).padStart(2,'0')).join('');}
 window.TodyDemo={avatar:()=>{try{return active(read())?.avatar||'';}catch{return '';}}};
 let queue=Promise.resolve();
 async function route(path,options={}){
  try{
   const method=options.method||'GET',body=options.body?JSON.parse(options.body):{},db=read();
   if((path==='/api/register'||path==='/api/login')&&method==='POST'){
    const email=String(body.email||'').trim().toLowerCase(),password=body.password;
    if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)||email.length>254||typeof password!=='string'||password.length<8||password.length>128)return result(400,{error:'Confira seu e-mail e use uma senha de 8 a 128 caracteres.'});
    if(path==='/api/register'){
     if(db.users[email])return result(409,{error:'Este e-mail já está cadastrado nesta demonstração.'});
     const name=String(body.name||'').trim();if(!name||name.length>35)return result(400,{error:'Informe seu nome ou apelido.'});
     const salt=crypto.randomUUID();db.users[email]={name,email,team:'',salt,password:await hash(password,salt),avatar:'',favorites:[],picks:{},wallet:{balance:0,transactions:[]}};write(db);
    }else if(!db.users[email]||await hash(password,db.users[email].salt)!==db.users[email].password)return result(401,{error:'E-mail ou senha não conferem.'});
    sessionStorage.setItem(SESSION,email);return result(200,{ok:true});
   }
   const u=active(db);if(!u)return result(401,{error:'Entre na sua conta de demonstração.'});
   if(path==='/api/me')return result(200,{user:{name:u.name,email:u.email,team:u.team,hasAvatar:!!u.avatar},preferences:{favorites:u.favorites,picks:u.picks}});
   if(path==='/api/games')return result(200,{games:window.TODY_GAMES,demo:true});
   if(path==='/api/logout'){sessionStorage.removeItem(SESSION);return result(200,{ok:true});}
   if(path==='/api/profile'&&method==='PUT'){
    const name=String(body.name||'').trim(),team=String(body.team||'').trim();if(!name||name.length>35||team.length>50)return result(400,{error:'Confira seu nome e seu time.'});u.name=name;u.team=team;
   }else if(path==='/api/preferences'&&method==='PUT'){
    const ids=new Set(window.TODY_GAMES.map(g=>g.id));if(!Array.isArray(body.favorites)||!body.picks||typeof body.picks!=='object'||body.favorites.some(id=>!ids.has(id))||Object.entries(body.picks).some(([id,v])=>!window.TODY_GAMES.some(g=>g.id===id&&g.stage==='upcoming')||!['a','draw','b'].includes(v)))return result(400,{error:'Escolhas inválidas.'});u.favorites=[...new Set(body.favorites)];u.picks=body.picks;
   }else if(path==='/api/avatar'&&method==='PUT'){
    const raw=atob(body.image||'');if(raw.length>2*1024*1024)return result(400,{error:'Escolha uma foto de até 2 MB.'});const mime=raw.startsWith('\x89PNG\r\n\x1a\n')?'image/png':raw.startsWith('\xff\xd8\xff')?'image/jpeg':raw.startsWith('RIFF')&&raw.slice(8,12)==='WEBP'?'image/webp':null;if(!mime)return result(400,{error:'Use uma foto JPG, PNG ou WebP.'});u.avatar='data:'+mime+';base64,'+body.image;
   }else if(path==='/api/avatar'&&method==='DELETE'){u.avatar='';
   }else if(path==='/api/wallet'&&method==='GET'){return result(200,{...u.wallet,demo:true});
   }else if(path==='/api/wallet/transactions'&&method==='POST'){
    const {amount,type,requestId}=body;if(!Number.isInteger(amount)||amount<1||amount>10000||!['deposit','withdraw'].includes(type)||typeof requestId!=='string'||requestId.length>100)return result(400,{error:'Informe de 1 a 10.000 créditos inteiros.'});
    const prior=u.wallet.transactions.find(t=>t.id===requestId);if(prior){if(prior.amount!==amount||prior.type!==type)return result(409,{error:'Operação já utilizada com outros dados.'});return result(200,{...u.wallet,demo:true});}
    if(type==='withdraw'&&amount>u.wallet.balance)return result(400,{error:'Você não tem créditos suficientes para essa retirada simulada.'});
    if(type==='deposit'&&u.wallet.balance+amount>1000000)return result(400,{error:'Limite da demonstração: 1.000.000 de créditos.'});
    u.wallet.balance+=type==='deposit'?amount:-amount;u.wallet.transactions.unshift({id:requestId,type,amount,balance:u.wallet.balance,date:new Date().toISOString()});write(db);return result(200,{...u.wallet,demo:true});
   }else return result(404,{error:'Rota não encontrada.'});
   write(db);return result(200,{ok:true});
  }catch(e){return result(400,{error:e.name==='QuotaExceededError'?'O navegador ficou sem espaço. Use uma foto menor.':'Não foi possível salvar no navegador. Verifique se o armazenamento está permitido.'});}
 }
 window.fetch=(path,options)=>{if(typeof path!=='string'||!path.startsWith('/api/'))return originalFetch(path,options);const run=()=>route(path.split('?')[0],options);const current=queue.then(run,run);queue=current.catch(()=>{});return current;};
}
