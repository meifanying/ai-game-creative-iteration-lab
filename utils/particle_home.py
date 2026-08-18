"""Canvas-powered Phase 1 landing experience."""

from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components


HOME_HTML = r"""
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--ink:#050607;--gun:#171a1c;--white:#edf0ed;--muted:#777e7b;--acid:#d8ff3e;--cyan:#86dce3}
*{box-sizing:border-box}html,body{margin:0;overflow:hidden;background:var(--ink);color:var(--white);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei","Noto Sans SC",system-ui,sans-serif}
body{height:760px}.scene{position:relative;height:760px;isolation:isolate;background:radial-gradient(ellipse at 50% 44%,#101315 0,#07090a 34%,#030405 74%);transition:transform .75s cubic-bezier(.16,1,.3,1),opacity .35s}
canvas{position:absolute;inset:0;width:100%;height:100%;z-index:0}.grid{position:absolute;inset:0;opacity:.16;pointer-events:none;background-image:linear-gradient(rgba(255,255,255,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.025) 1px,transparent 1px);background-size:80px 80px;mask-image:radial-gradient(circle at 50% 44%,#000,transparent 70%)}
.system{display:none}
.copy{position:absolute;left:50%;bottom:52px;width:min(600px,88%);transform:translateX(-50%);z-index:4;text-align:center;transition:opacity .4s,transform .5s}.copy .tag,.copy p{display:none}.copy h1{margin:0;font-size:clamp(26px,3.1vw,39px);line-height:1.12;letter-spacing:-.045em;font-weight:620}.copy .hint{display:inline-flex;align-items:center;gap:10px;margin-top:18px;color:#b7bfbb;font-size:12px}.copy .hint:before{content:"";width:20px;height:1px;background:rgba(216,255,62,.65)}
.core-wrap{position:absolute;left:50%;top:40%;width:310px;height:310px;transform:translate(-50%,-50%);z-index:5;cursor:pointer;outline:none;transition:transform .45s cubic-bezier(.16,1,.3,1),filter .35s}
.core-wrap:focus-visible{filter:drop-shadow(0 0 18px rgba(216,255,62,.32))}.proximity .core-wrap{transform:translate(-50%,-50%) scale(1.025)}
.core-axis{position:absolute;inset:-56px;border:1px solid rgba(255,255,255,.055);clip-path:polygon(18% 0,82% 0,100% 18%,100% 82%,82% 100%,18% 100%,0 82%,0 18%);transition:opacity .35s,transform .6s;opacity:.28}.proximity .core-axis{opacity:.8;transform:rotate(3deg)}
.axis-x,.axis-y{position:absolute;left:50%;top:50%;background:rgba(216,255,62,.16);opacity:0;transition:opacity .35s}.axis-x{width:380px;height:1px;transform:translate(-50%,-50%)}.axis-y{height:380px;width:1px;transform:translate(-50%,-50%)}.proximity .axis-x,.proximity .axis-y,.booting .axis-x,.booting .axis-y{opacity:1}
.machine,.ring,.core-axis,.axis-x,.axis-y{display:none}
.shell{position:absolute;inset:0;background:linear-gradient(135deg,rgba(81,91,94,.58) 0,rgba(23,28,30,.9) 22%,rgba(5,7,8,.82) 52%,rgba(59,67,69,.48) 100%);border:1px solid rgba(220,232,228,.18);clip-path:polygon(50% 0,77% 8%,96% 31%,91% 67%,68% 96%,31% 90%,5% 69%,0 35%,22% 10%)}
.shell:before{content:"";position:absolute;inset:10px;background:linear-gradient(130deg,rgba(169,188,190,.12),rgba(8,10,11,.4) 45%,rgba(151,166,167,.08));border:1px solid rgba(218,230,228,.08);clip-path:polygon(50% 0,79% 12%,100% 44%,83% 85%,39% 100%,5% 72%,8% 25%)}
.plate{position:absolute;background:linear-gradient(135deg,rgba(74,83,85,.38),rgba(4,6,7,.76));border:1px solid rgba(232,242,239,.16);backdrop-filter:blur(5px);transition:transform .45s cubic-bezier(.16,1,.3,1)}
.p1{inset:4px 49% 51% 15px;clip-path:polygon(32% 0,100% 15%,82% 100%,0 74%)}.p2{inset:10px 11px 49% 52%;clip-path:polygon(0 10%,78% 0,100% 73%,17% 100%)}.p3{inset:53% 50% 8px 8px;clip-path:polygon(0 15%,83% 0,100% 85%,27% 100%)}.p4{inset:51% 7px 12px 53%;clip-path:polygon(10% 0,100% 17%,72% 100%,0 81%)}
.energy{position:absolute;inset:64px;clip-path:polygon(50% 0,91% 24%,100% 72%,52% 100%,5% 77%,0 30%);background:radial-gradient(circle at 48% 45%,rgba(239,255,235,.82) 0 2%,rgba(216,255,62,.35) 3% 7%,rgba(134,189,190,.16) 14%,rgba(12,16,16,.72) 50%,rgba(2,3,3,.9) 73%);box-shadow:inset 0 0 24px rgba(216,255,62,.12);opacity:.68;transition:opacity .35s,filter .35s,transform .55s}.energy:after{content:"";position:absolute;inset:24%;border:1px solid rgba(225,255,239,.23);clip-path:polygon(50% 0,100% 52%,50% 100%,0 52%);animation:innerDrift 4.8s ease-in-out infinite}
.proximity .energy{opacity:1;filter:brightness(1.16)}.proximity .p1{transform:translate(-3px,-2px)}.proximity .p2{transform:translate(3px,-1px)}.proximity .p3{transform:translate(-2px,3px)}.proximity .p4{transform:translate(3px,3px)}
.ring{position:absolute;left:50%;top:50%;width:330px;height:112px;border:1px solid rgba(255,255,255,.09);border-radius:50%;transform:translate(-50%,-50%) rotate(-13deg);pointer-events:none;transition:border-color .35s,transform .7s}.ring.r2{width:286px;height:286px;border-style:dashed;transform:translate(-50%,-50%) rotate(21deg);opacity:.35}.proximity .ring{border-color:rgba(216,255,62,.22);transform:translate(-50%,-50%) rotate(-8deg)}
.node{position:absolute;z-index:6;width:210px;min-height:82px;padding:16px 17px 14px 20px;color:var(--white);text-decoration:none;border:1px solid rgba(225,240,235,.09);background:rgba(8,10,11,.30);backdrop-filter:blur(5px);clip-path:polygon(0 0,calc(100% - 13px) 0,100% 13px,100% 100%,13px 100%,0 calc(100% - 13px));opacity:0;pointer-events:none;transform:translateY(15px) scale(.94);transition:opacity .5s ease-out,transform .6s cubic-bezier(.16,1,.3,1),border-color .3s,filter .3s}
.node:before{content:"";position:absolute;left:0;top:0;width:2px;height:100%;background:var(--acid);transform:scaleY(0);transition:transform .25s}.node .id{font:600 10px/1 ui-monospace,SFMono-Regular,Consolas,monospace;letter-spacing:.16em;color:#6f7773}.node h2{margin:10px 0 5px;font-size:19px;font-weight:600;letter-spacing:-.02em}.node p{margin:0;color:#7d8581;font-size:12px;line-height:1.5;max-height:0;opacity:0;overflow:hidden;transition:max-height .25s,opacity .25s}.n1{left:8%;top:26%}.n2{right:8%;top:26%}.n3{left:calc(50% - 110px);top:66%}
.revealed .node{opacity:1;pointer-events:auto;transform:none}.revealed .n1{transition-delay:.05s}.revealed .n2{transition-delay:.13s}.revealed .n3{transition-delay:.21s}.node:hover,.node:focus-visible{transform:translateY(-4px) scale(1.012);border-color:rgba(216,255,62,.46);outline:none}.node:hover:before,.node:focus-visible:before{transform:scaleY(1)}.node:hover p,.node:focus-visible p{max-height:45px;opacity:1}.revealed:has(.node:hover) .node:not(:hover){opacity:.28;filter:blur(.2px)}
.booting{transform:scale(1.12)}.booting .copy{opacity:0;transform:translateX(-50%) translateY(12px)}.booting .machine{animation:coreTurn 1s cubic-bezier(.16,1,.3,1) both}.booting .energy{animation:energyCharge .8s ease-out both}.booting .p1{transform:translate(-18px,-15px)}.booting .p2{transform:translate(18px,-12px)}.booting .p3{transform:translate(-15px,17px)}.booting .p4{transform:translate(17px,16px)}.launched .copy{opacity:0;pointer-events:none}.launched .core-wrap{transform:translate(-50%,-50%) scale(.78)}.launched .core-axis{transform:rotate(38deg);opacity:.65}
.transfer:before{content:"";position:absolute;inset:0;z-index:7;pointer-events:none;background:linear-gradient(90deg,transparent,rgba(216,255,62,.12),transparent);transform:translateX(-120%);animation:transferScan .85s ease-in-out both}.transfer .node:not(.selected){opacity:.12!important}.transfer .selected{border-color:rgba(216,255,62,.78);box-shadow:0 0 26px rgba(216,255,62,.12);transform:translateY(-5px) scale(1.025)!important}.exit{transform:scale(1.10);opacity:0;transition:transform .4s ease-in,opacity .42s ease-in}.exit .node:not(.selected){opacity:0!important}.exit .selected{left:50%!important;top:42%!important;transform:translate(-50%,-50%) scale(1.08)!important}@keyframes transferScan{40%{opacity:1}100%{transform:translateX(120%);opacity:0}}
@keyframes crystalFloat{0%,100%{transform:rotate(-4deg) translateY(0) scale(1)}50%{transform:rotate(5deg) translateY(-5px) scale(1.018)}}@keyframes coreTurn{0%{transform:rotate(0) scale(1)}55%{transform:rotate(47deg) scale(1.12)}100%{transform:rotate(38deg) scale(.9)}}@keyframes energyCharge{0%{filter:brightness(1)}45%{filter:brightness(2.1);transform:scale(1.16)}100%{filter:brightness(1.25);transform:scale(.94)}}@keyframes innerDrift{50%{transform:rotate(38deg) scale(.8);opacity:.45}}
@media(max-width:720px){body,.scene{height:790px}.system{left:18px;top:18px}.core-wrap{top:31%;width:210px;height:210px}.energy{inset:57px}.copy{bottom:34px}.copy h1{font-size:30px}.n1{left:5%;top:52%;width:43%}.n2{right:5%;top:52%;width:43%}.n3{left:calc(50% - 108px);top:68%;width:216px}.node{min-height:94px;padding:15px}.node p{display:none}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}.node{opacity:1;pointer-events:auto;transform:none}.copy .hint{display:none}}
</style>
</head>
<body>
<main class="scene" id="scene">
 <canvas id="space"></canvas><div class="grid"></div>
 <div class="core-wrap" id="core" role="button" tabindex="0" aria-label="启动 AI Creative Core">
  <div class="axis-x"></div><div class="axis-y"></div><div class="ring"></div><div class="ring r2"></div><div class="core-axis"></div>
  <div class="machine"><div class="shell"></div><div class="plate p1"></div><div class="plate p2"></div><div class="plate p3"></div><div class="plate p4"></div><div class="energy"></div></div>
 </div>
 <a class="node n1" data-route="generate" href="#generate"><div class="id">01 / GENERATE</div><h2>广告生成</h2><p>输入游戏 Brief，生成三个不同广告创意。</p></a>
 <a class="node n2" data-route="compare" href="#compare"><div class="id">02 / TEST</div><h2>创意测试</h2><p>比较不同广告版本的投放表现。</p></a>
 <a class="node n3" data-route="optimize" href="#optimize"><div class="id">03 / OPTIMIZE</div><h2>下一版优化</h2><p>根据测试结果生成下一轮方案。</p></a>
 <section class="copy"><h1>AI游戏广告优化工具</h1><div class="hint">点击核心开始</div></section>
</main>
<script>
(()=>{
 const scene=document.querySelector('#scene'),canvas=document.querySelector('#space'),ctx=canvas.getContext('2d',{alpha:true});
 const core=document.querySelector('#core'),nodes=[...document.querySelectorAll('.node')];
 const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches, coarse=matchMedia('(pointer: coarse)').matches;
 let W=0,H=0,dpr=1,particles=[],mouse={x:-9999,y:-9999,active:false},state=reduced?'revealed':'idle',bootAt=0,transferAt=0,transferIndex=0,raf=0,last=0;
 const corePos=()=>({x:W*.5,y:H*(W<720?.31:.42)}), nodePos=()=>W<720?[{x:W*.26,y:H*.57},{x:W*.74,y:H*.57},{x:W*.5,y:H*.74}]:[{x:W*.16,y:H*.33},{x:W*.84,y:H*.33},{x:W*.5,y:H*.72}];
 const crystalV=[[-.16,-1.10,.12],[-.98,-.26,-.18],[-.50,-.35,-.94],[.34,-.18,-1.02],[1.03,-.05,-.24],[.70,.09,.73],[-.23,.16,1.03],[-1.08,.06,.37],[.14,1.18,-.10]];
 const crystalF=[[0,1,2],[0,2,3],[0,3,4],[0,4,5],[0,5,6],[0,6,7],[0,7,1],[8,2,1],[8,3,2],[8,4,3],[8,5,4],[8,6,5],[8,7,6],[8,1,7]];
 function projectGem(v,rx,ry,scale,c){let [x,y,z]=v,cy=Math.cos(ry),sy=Math.sin(ry),cx=Math.cos(rx),sx=Math.sin(rx);let x1=x*cy-z*sy,z1=x*sy+z*cy,y1=y*cx-z1*sx,z2=y*sx+z1*cx,d=3.7+z2;return{x:c.x+x1*scale/d,y:c.y+y1*scale/d,z:z2}}
 function orbit(c,scale,t){ctx.save();ctx.translate(c.x,c.y);ctx.rotate(-.23);ctx.scale(1,.31);ctx.strokeStyle='rgba(183,205,200,.09)';ctx.lineWidth=.7;ctx.beginPath();ctx.ellipse(0,0,scale*1.2,scale*.62,0,0,Math.PI*2);ctx.stroke();ctx.strokeStyle=state==='proximity'?'rgba(216,255,62,.24)':'rgba(180,200,196,.10)';ctx.beginPath();ctx.arc(0,0,scale*1.2,Math.PI*.08+t*.00012,Math.PI*.37+t*.00012);ctx.stroke();ctx.restore()}
 function crystal(c,t){let intensity=state==='proximity'?1.18:1,boot=state==='booting'?Math.min((t-bootAt)/1180,1):0,ry=t*.00012+(mouse.active?(mouse.x-c.x)*.00034:0)+boot*.72,rx=-.26+(mouse.active?(mouse.y-c.y)*.00018:0)+boot*.12,scale=(W<720?285:430)*(1+boot*.12),follow=mouse.active?Math.min(1,Math.hypot(mouse.x-c.x,mouse.y-c.y)/260):0,lightC={x:c.x+(mouse.active?(mouse.x-c.x)*.07*follow:0),y:c.y+(mouse.active?(mouse.y-c.y)*.055*follow:0)};orbit(c,scale*.72,t);
  let outer=crystalV.map(v=>projectGem(v,rx,ry,scale,c));let faces=crystalF.map((f,i)=>({f,z:(outer[f[0]].z+outer[f[1]].z+outer[f[2]].z)/3,i})).sort((a,b)=>a.z-b.z);
  let halo=ctx.createRadialGradient(lightC.x,lightC.y,4,c.x,c.y,scale*.72);halo.addColorStop(0,`rgba(216,255,62,${.15*intensity})`);halo.addColorStop(.22,'rgba(112,155,142,.065)');halo.addColorStop(1,'rgba(0,0,0,0)');ctx.fillStyle=halo;ctx.beginPath();ctx.arc(c.x,c.y,scale*.72,0,6.283);ctx.fill();
  faces.forEach(({f,z,i})=>{let p=f.map(n=>outer[n]),light=Math.max(0,Math.min(1,.30+z*.23+(i%4)*.06));let g=ctx.createLinearGradient(p[0].x,p[0].y,p[2].x,p[2].y);g.addColorStop(0,`rgba(${27+light*82},${33+light*89},${35+light*91},${.82+light*.10})`);g.addColorStop(.52,`rgba(${8+light*23},${12+light*29},${13+light*31},.90)`);g.addColorStop(1,`rgba(${2+light*10},${3+light*13},${4+light*14},.94)`);ctx.fillStyle=g;ctx.beginPath();ctx.moveTo(p[0].x,p[0].y);ctx.lineTo(p[1].x,p[1].y);ctx.lineTo(p[2].x,p[2].y);ctx.closePath();ctx.fill()});
  let inner=crystalV.map(v=>projectGem(v.map(n=>n*.42),rx*.72,-ry*1.2,scale,c));for(let i=0;i<34;i++){let a=i*2.4+t*(.00026+(i%4)*.00004),r=(.035+(i%8)*.019)*scale,x=lightC.x+Math.cos(a)*r,y=lightC.y+Math.sin(a*1.31)*r*.66,s=.55+(i%4)*.28;ctx.fillStyle=`rgba(${i%5?'205,238,224':'216,255,62'},${.12+(i%5)*.045})`;ctx.beginPath();ctx.arc(x,y,s,0,6.283);ctx.fill()}let glow=ctx.createRadialGradient(lightC.x-5,lightC.y-4,1,lightC.x,lightC.y,scale*.34);glow.addColorStop(0,'rgba(245,255,231,.96)');glow.addColorStop(.09,`rgba(216,255,62,${.78*intensity})`);glow.addColorStop(.34,'rgba(109,181,171,.13)');glow.addColorStop(1,'rgba(0,0,0,0)');ctx.fillStyle=glow;ctx.beginPath();ctx.arc(lightC.x,lightC.y,scale*.34,0,6.283);ctx.fill();
  crystalF.slice(0,8).forEach((f,i)=>{let p=f.map(n=>inner[n]);ctx.fillStyle=`rgba(185,235,215,${.055+(i%3)*.035})`;ctx.beginPath();ctx.moveTo(p[0].x,p[0].y);ctx.lineTo(p[1].x,p[1].y);ctx.lineTo(p[2].x,p[2].y);ctx.closePath();ctx.fill()});
  ctx.strokeStyle=`rgba(229,245,241,${state==='proximity'?'.28':'.10'})`;ctx.lineWidth=1;[[0,2],[0,4],[8,3],[8,6]].forEach(e=>{ctx.beginPath();ctx.moveTo(outer[e[0]].x,outer[e[0]].y);ctx.lineTo(outer[e[1]].x,outer[e[1]].y);ctx.stroke()});
 }
 function resize(){const r=scene.getBoundingClientRect();W=r.width;H=r.height;dpr=Math.min(devicePixelRatio||1,1.6);canvas.width=W*dpr;canvas.height=H*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);seed()}
 function seed(){const count=reduced?70:Math.min(W<720?190:430,Math.floor(W*H/2200));particles=Array.from({length:count},(_,i)=>{const z=.25+Math.random()*.75;return{x:Math.random()*W,y:Math.random()*H,z,vx:(Math.random()-.5)*.055*(.4+z),vy:(Math.random()-.5)*.045*(.4+z),s:.35+z*.85,a:.12+z*.42,phase:Math.random()*6.28}})}
 function nearCore(){const c=corePos(),dx=mouse.x-c.x,dy=mouse.y-c.y;return mouse.active&&Math.hypot(dx,dy)<190}
 function update(p,t){const c=corePos();p.phase+=.006;p.vx+=Math.sin(p.phase)*.0007;p.vy+=Math.cos(p.phase*.8)*.0006;
  if(mouse.active&&state==='idle'){let dx=p.x-mouse.x,dy=p.y-mouse.y,d2=dx*dx+dy*dy;if(d2<10500&&d2>4){let f=(1-Math.sqrt(d2)/103)*.018;p.vx+=dx*f;p.vy+=dy*f}}
  if(state==='proximity'||state==='preview'){let dx=c.x-p.x,dy=c.y-p.y,d=Math.max(35,Math.hypot(dx,dy));if(d<270){let tangent=.012*(1-d/300);p.vx+=(dx/d)*.003+(-dy/d)*tangent;p.vy+=(dy/d)*.003+(dx/d)*tangent}}
  if(state==='booting'){let q=Math.min((t-bootAt)/1050,1),dx=c.x-p.x,dy=c.y-p.y,d=Math.max(8,Math.hypot(dx,dy));if(q<.27){p.vx+=(dx/d)*(.08+.18*q);p.vy+=(dy/d)*(.08+.18*q)}else if(q>.62){const targets=nodePos(),n=targets[p._i%3],tx=n.x-p.x,ty=n.y-p.y,td=Math.max(9,Math.hypot(tx,ty));p.vx+=(tx/td)*.10;p.vy+=(ty/td)*.10}}
  if(state==='transferring'){let q=Math.min((t-transferAt)/1120,1),target=q<.42?c:nodePos()[transferIndex],dx=target.x-p.x,dy=target.y-p.y,d=Math.max(8,Math.hypot(dx,dy)),force=q<.42?.055:.095;p.vx+=(dx/d)*force;p.vy+=(dy/d)*force}
  p.vx*=.982;p.vy*=.982;p.x+=p.vx*(.6+p.z);p.y+=p.vy*(.6+p.z);if(p.x<-15)p.x=W+15;if(p.x>W+15)p.x=-15;if(p.y<-15)p.y=H+15;if(p.y>H+15)p.y=-15}
 function draw(t){ctx.clearRect(0,0,W,H);const c=corePos();particles.forEach((p,i)=>{p._i=i;update(p,t);ctx.fillStyle=`rgba(${p.z>.72?'218,255,130':'210,220,216'},${p.a})`;if(i%5===0){ctx.fillRect(p.x,p.y,p.s*(2.2+p.z*2.8),Math.max(.45,p.s*.55))}else if(i%7===0){ctx.fillRect(p.x,p.y,p.s,p.s)}else{ctx.beginPath();ctx.arc(p.x,p.y,p.s*.72,0,6.283);ctx.fill()}if(i%17===0){ctx.strokeStyle='rgba(190,205,198,.055)';ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(p.x-p.vx*52,p.y-p.vy*52);ctx.stroke()}});
  crystal(c,t);if(state==='proximity'||state==='booting'||state==='revealed'){ctx.strokeStyle='rgba(216,255,62,.13)';ctx.lineWidth=.7;nodePos().forEach(n=>{ctx.beginPath();ctx.moveTo(c.x,c.y);ctx.lineTo(n.x,n.y);ctx.stroke()})}
 }
 function loop(t){if(document.hidden){raf=0;return}if(!last)last=t;const proximity=nearCore();if((state==='idle'||state==='preview')&&mouse.active){state='preview';scene.classList.toggle('proximity',proximity)}else if(state==='preview'&&!mouse.active){state='idle';scene.classList.remove('proximity')}draw(t);raf=requestAnimationFrame(loop)}
 function start(){if(state==='booting'||state==='launched')return;if(reduced){state='launched';scene.classList.add('revealed','launched');return}state='booting';bootAt=performance.now();scene.classList.add('booting','proximity');setTimeout(()=>scene.classList.add('prelaunch'),760);setTimeout(()=>{state='revealed';scene.classList.remove('booting');scene.classList.add('revealed')},1080);setTimeout(()=>{state='launched';scene.classList.remove('prelaunch');scene.classList.add('launched')},1420)}
 function send(type,payload={}){window.parent.postMessage({isStreamlitMessage:true,type,...payload},'*')}
 function navigate(e){e.preventDefault();if(!scene.classList.contains('revealed')){start();return}const node=e.currentTarget;node.classList.add('selected');scene.classList.add('exit');setTimeout(()=>send('streamlit:setComponentValue',{value:node.dataset.route,dataType:'json'}),360)}
 addEventListener('resize',resize,{passive:true});scene.addEventListener('pointermove',e=>{const r=scene.getBoundingClientRect();mouse.x=e.clientX-r.left;mouse.y=e.clientY-r.top;mouse.active=true},{passive:true});scene.addEventListener('pointerleave',()=>mouse.active=false);core.addEventListener('click',start);core.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();start()}});nodes.forEach(n=>n.addEventListener('click',navigate));
 document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!raf)raf=requestAnimationFrame(loop)});send('streamlit:componentReady',{apiVersion:1});send('streamlit:setFrameHeight',{height:790});resize();if(reduced||coarse){state='revealed';scene.classList.add('revealed','launched')}raf=requestAnimationFrame(loop);
})();
</script>
</body></html>
"""


COMPONENT_DIR = Path(__file__).with_name("particle_home_frontend")
COMPONENT_FILE = COMPONENT_DIR / "index.html"
COMPONENT_DIR.mkdir(exist_ok=True)
if not COMPONENT_FILE.exists() or COMPONENT_FILE.read_text(encoding="utf-8") != HOME_HTML:
    COMPONENT_FILE.write_text(HOME_HTML, encoding="utf-8")
_particle_component = components.declare_component("particle_home", path=str(COMPONENT_DIR))


def render_particle_home() -> None:
    route = _particle_component(default=None, key="particle_home_phase_1")
    if route in {"generate", "compare", "optimize"}:
        st.session_state["system_transition"] = route
        st.session_state["active_page"] = route
        st.session_state["page_state"] = "building"
        st.session_state.pop("last_internal_route", None)
        st.query_params["page"] = route
        st.rerun()
