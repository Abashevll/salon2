const $=s=>document.querySelector(s), fmt=n=>n.toLocaleString("ru-RU")+" ₸";
const esc=t=>String(t??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fd=s=>{const[d,t]=s.split(" "),[y,m,dd]=d.split("-");return `${dd}.${m}.${y} ${t}`};
const tag=s=>`<span class="tag ${s==="Расталды"||s==="Орындалды"?"ok":s==="Бас тартылды"?"no":""}">${s}</span>`;
let user=null;

async function api(url,method="GET",body){
  const r=await fetch(url,{method,headers:{"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
  const d=await r.json().catch(()=>null);
  if(!r.ok) throw new Error(typeof d?.detail==="string"?d.detail:"Қате пайда болды. Қайталап көріңіз");
  return d;
}
function toast(t){const e=$("#toast");e.textContent=t;e.style.display="block";setTimeout(()=>e.style.display="none",2800)}

const media=(src,icon,cls="")=>src?`<img class="cimg ${cls}" src="${esc(src)}" alt="" loading="lazy">`:`<div class="cimg ph ${cls}">${icon}</div>`;
const svcCard=s=>`<div class="card pc"><a href="/service?id=${s.id}">${media(s.img,s.icon)}</a><h3><a href="/service?id=${s.id}">${esc(s.name)}</a></h3><span class="muted">${s.minutes} мин · ${esc(s.cat)}</span><p class="desc">${esc(s.description||"")}</p>
  <div class="row"><span class="price">${fmt(s.price)}</span><a class="btn sm" href="/book?service=${s.id}">Жазылу</a></div></div>`;
const mastCard=m=>`<div class="card pc"><a href="/master?id=${m.id}">${media(m.photo,esc(m.name[0]),"av")}</a><h3><a href="/master?id=${m.id}">${esc(m.name)}</a></h3><span class="muted">${esc(m.cat)} · тәжірибе ${m.experience||0} жыл</span>
  <div class="row"><a class="btn sm dark" href="/master?id=${m.id}">Профиль</a><a class="btn sm" href="/book?master=${m.id}">Жазылу</a></div></div>`;

// Барлық беттерде ортақ: шапка, футер, кіру күйін тексеру. need: "user" | "admin"
async function init(need){
  user=await api("/api/me");
  const p=location.pathname,a=h=>p===h?' class="act"':"";
  $("#hdr").innerHTML=`<a class="logo" href="/">Көркем</a><nav>
    <a href="/"${a("/")}>Басты бет</a><a href="/services"${a("/services")}>Қызметтер</a><a href="/masters"${a("/masters")}>Шеберлер</a><a href="/contacts"${a("/contacts")}>Байланыс</a></nav>
    <div class="auth">${user?`<a href="/account"${a("/account")}>${esc(user.name)}</a>${user.master_id?`<a href="/worker"${a("/worker")}>Жұмыс кабинеті</a>`:""}${user.is_admin?`<a href="/admin"${a("/admin")}>Әкімші</a>`:""}<button class="btn ghost" id="out">Шығу</button>`:`<a href="/login"${a("/login")}>Кіру</a>`}<a class="btn" href="/book">Жазылу</a></div>`;
  if($("#out"))$("#out").onclick=async()=>{await api("/api/logout","POST");location.href="/"};
  $("#ftr").innerHTML=`<div class="wrap"><div><b>Көркем</b><br>Сұлулық салоны</div>
    <div><b>Мекенжай</b><br>Павлодар қ., Қ. Сәтбаев к-сі, 10</div><div><b>Жұмыс уақыты</b><br>Күн сайын 10:00–20:00</div><div><b>Телефон</b><br>+7 700 000 00 00</div></div>`;
  if(need&&!user){location.href="/login?next="+encodeURIComponent(location.pathname+location.search);return false}
  if(need==="admin"&&!user.is_admin){location.href="/";return false}
  if(need==="worker"&&!user.master_id){location.href="/";return false}
  return true;
}
