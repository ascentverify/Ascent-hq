(()=>{const r=document.documentElement,on=()=>r.classList.toggle('lux',!location.pathname.startsWith('/movie-box'));
on();setInterval(on,200);if(matchMedia('(prefers-reduced-motion:reduce)').matches)return;
const Q='.glass,.feat,.step,.stat,.dl-card,.appc,.media';let cur;
addEventListener('pointermove',e=>{const el=r.classList.contains('lux')&&e.target.closest?.(Q);if(cur&&cur!==el)cur.style.transform='';cur=el;if(!el)return;el.classList.add('tilt');const b=el.getBoundingClientRect();el.style.transform=`perspective(900px) rotateX(${(.5-(e.clientY-b.top)/b.height)*9}deg) rotateY(${((e.clientX-b.left)/b.width-.5)*9}deg)`});
addEventListener('pointerup',()=>cur&&(cur.style.transform=''));
const c=document.createElement('canvas');c.id='lux-fx';document.body.append(c);const x=c.getContext('2d');c.width=innerWidth;c.height=innerHeight;
const P=Array.from({length:40},()=>[Math.random()*c.width,Math.random()*c.height,Math.random()*2+1]);
(function f(){x.clearRect(0,0,c.width,c.height);x.fillStyle='#cce3de77';for(const p of P){p[1]=(p[1]-p[2]*.3+c.height)%c.height;x.beginPath();x.arc(p[0],p[1],p[2],0,7);x.fill()}requestAnimationFrame(f)})()})();
(()=>{let a=0,drag=null;setInterval(()=>{const s=document.querySelector('.scene3d'),p=location.pathname,src=p.startsWith('/ascent-drop')?'/assets/ascent-drop-icon-160.png':'/assets/ascent-music-icon.png';
if(!s||p.startsWith('/movie-box'))return;let w=s.parentNode.querySelector('.lux-icon');
if(!w){w=document.createElement('div');w.className='lux-icon';w.innerHTML='<div>'+'<img alt="">'.repeat(14)+'</div>';s.parentNode.append(w);[...w.firstChild.children].forEach((i,n)=>i.style.transform=`translateZ(${(n-7)*3}px)`);
w.onpointerdown=e=>{drag=e.clientX;w.setPointerCapture(e.pointerId)};w.onpointermove=e=>{if(drag!==null){a+=e.clientX-drag;drag=e.clientX}};w.onpointerup=w.onpointercancel=()=>drag=null}
if(w.dataset.s!==src){w.dataset.s=src;w.querySelectorAll('img').forEach(i=>i.src=src)}},200);
const still=matchMedia('(prefers-reduced-motion:reduce)').matches;(function f(){if(drag===null&&!still)a+=.6;document.querySelectorAll('.lux-icon div').forEach(d=>d.style.transform=`rotateX(-8deg) rotateY(${a}deg)`);requestAnimationFrame(f)})()})();
