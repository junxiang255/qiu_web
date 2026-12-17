(()=>{'use strict';
/* Attach the silver bin clasp in hair coordinates so it shares the head mesh.
   The same texture is used for WebGL, Canvas2D and the folded portrait. */
function wearBinPin(sprite){
  const cel=document.createElement('canvas');cel.width=sprite.width;cel.height=sprite.height;
  const p=cel.getContext('2d');p.drawImage(sprite,0,0);
  p.save();p.scale(cel.width/1024,cel.height/1536);p.translate(404,206);p.rotate(.51);
  p.lineJoin='round';p.lineCap='round';
  function steel(x,y,x2,y2,...colors){
    const g=p.createLinearGradient(x,y,x2,y2);colors.forEach((a,i)=>g.addColorStop(i/(colors.length-1),a));return g
  }
  function part(d,fill,stroke,width=2){
    const path=new Path2D(d);if(fill){p.fillStyle=fill;p.fill(path)}
    if(stroke){p.lineWidth=width;p.strokeStyle=stroke;p.stroke(path)}
  }
  const rim='#54485c',bright='#fffbf1';
  const body='M-29 -17 L-24 24 Q-23 31 -16 31 H16 Q23 31 24 24 L29 -17Z';
  p.shadowColor='#2e234daa';p.shadowBlur=5;p.shadowOffsetY=4;p.shadowOffsetX=2;
  part(body,steel(-28,0,28,1,'#827786','#dbd6cf','#fff9e9','#c3becc','#8c8693','#d7d5e0'),rim,2.6);
  p.shadowColor='transparent';
  part('M-27 -14H27L26 -6Q-3 -3 -26 -8Z','#51465b61');
  part('M-25 -10L-20 23 Q-20 27 -15 27 H13',null,bright,2.3);
  for(const i of [-1,0,1]){
    p.save();p.translate(i*14.5,6.5);p.rotate(i*.102);
    const inset='M-3.7 -10 Q0 -15 3.7 -10V11Q0 16 -3.7 11Z';
    p.translate(1.1,1.5);part(inset,bright,bright,1.2);
    p.translate(-1.1,-1.5);part(inset,steel(0,-13,0,14,'#453a4b','#655b64','#8e8284'),'#675c63',1.4);p.restore()
  }
  part('M-12 -25 L-10 -34 Q-9 -37 -5 -37 H6 Q10 -37 11 -34 L12 -25 H5 L4 -31 H-4 L-5 -25Z','#dedce2',rim,2.5);
  part('M-8 -35H7',null,bright,1.8);
  part('M-34 -16 V-21 Q-34 -26 -26 -26 L25 -26 Q33 -26 34 -21 L34 -16 Q34 -13 31 -13 H-31 Q-34 -13 -34 -16Z',steel(-1,-26,0,-13,'#dedbea','#fffcf6','#c9c6d0','#8a8191'),rim,2.5);
  part('M-27 -23 H-8 M-3 -23 H16',null,bright,2.5);
  p.restore();return cel
}

/* Spring Fox / procedural 2D puppet, art coordinates 1024 x 1536. No SDK. */
function FoxRig(canvas,img,force2d=false){
 const gl=!force2d&&canvas.getContext('webgl',{alpha:true,premultipliedAlpha:true,antialias:false,depth:false,stencil:false});
 const face=document.createElement('canvas');face.width=216;face.height=120;
 const c=face.getContext('2d');
 const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
 function path(p,f,s,w){
   const a=new Path2D(p);
   if(f){c.fillStyle=f;c.fill(a)}if(s){c.lineWidth=w;c.strokeStyle=s;c.stroke(a)}
 }
 function blush(x,y,power){
   if(!power)return;
   c.save();c.translate(x,y);c.scale(1,.55);c.globalAlpha=power;
   let g=c.createRadialGradient(0,0,0,0,0,25);g.addColorStop(0,'#ff557eaa');g.addColorStop(1,'#ff779900');
   c.fillStyle=g;c.fillRect(-26,-26,52,52);c.restore()
 }
 // Preserve the painted eyes. Sample the reference once; only the soft inner
 // iris field moves. Eyelashes, eyeliner, glints and the lower lid come from the art.
 c.drawImage(img,-406,-232);
 const reference=c.getImageData(0,0,216,120);
 // The fringe is a foreground cel. Keep it in the same UV space as the
 // original head, regardless of expression, tilt, or render backend.
 const bangs=document.createElement('canvas');
 bangs.width=face.width;bangs.height=face.height;
 {
    const top=bangs.getContext('2d');
    // Contour traced at 5x from the 216x120 portrait inset. The silhouette
    // follows the separate tufts, not the ellipse of the eyelid.
    top.scale(.2,.2);
    const hair=new Path2D(
      'M0 0 H1080 V600 H788 '+
      'Q863 514 894 404 Q928 355 938 276 Q900 401 792 429 '+
      'Q933 346 957 168 L947 166 L921 159 Q918 138 909 124 L900 124 '+
      'L884 118 L875 63 L875 112 L856 110 L847 102 L840 104 '+
      'L819 102 L805 100 L803 95 L797 96 L784 96 L781 100 '+
      'L773 110 L780 78 L775 95 L740 97 L737 115 L732 119 '+
      'L731 96 L701 101 L694 114 L693 102 L674 114 '+
      'Q681 84 681 58 Q682 142 604 149 L594 141 '+
      'Q604 102 591 63 Q589 130 555 153 L482 165 '+
      'L426 170 L405 168 L404 174 Q352 170 328 161 '+
      'L319 125 L324 173 L302 166 L289 130 L295 150 '+
      'L265 155 Q257 141 258 102 L261 169 L229 180 '+
      'L210 177 L187 138 L195 181 L186 196 L173 191 L158 146 '+
      'Q164 181 149 212 L148 250 L125 277 Q136 296 160 306 '+
      'Q209 424 289 450 L224 430 L258 523 L314 600 H0Z');
    // The two tiny wedges under the original outer lashes are hair, not skin.
    // Extend the adjacent highlight in the direction of each lock.
    top.save();top.clip(hair);
    top.drawImage(img,406,232,216,120,0,0,1080,600);
    top.restore();
    for(const [outline,edge,x1,x2] of [
      ['M915 123 Q929 152 962 165 Q946 249 918 290 Q932 198 915 123Z','M915 123 Q932 198 918 290',914,955],
      ['M127 277 L148 210 Q136 282 175 341 L160 306Z','M148 210 Q136 282 175 341',148,122]
    ]){
      const g=top.createLinearGradient(x1,0,x2,0);
      g.addColorStop(0,'#806280');g.addColorStop(.38,'#c0bedf');g.addColorStop(1,'#e4e6ff');
      top.fillStyle=g;top.fill(new Path2D(outline));
      top.lineWidth=4;top.strokeStyle='#725371c0';top.stroke(new Path2D(edge))
    }


 }
 function drawForeground(){
   c.setTransform(1,0,0,1,0,0);
   c.drawImage(bangs,0,0)
 }

 const plate=c.createImageData(216,120);
 const ease=t=>{t=clamp(t);return t*t*(3-2*t)};
 // Upper lashes and the iris clipping edge use the same curve in eye-local coordinates.
 function lidGeometry(v){
   const shut=clamp(v.lid),op=1-shut;
   const upper=-15.8+v.shy*3.2+v.angry*5.5;
   const centre=9.5+v.sleep*1.7-v.happy*12.8-v.shy*9.5;
   const arc=-4.4+v.happy*12.5+v.shy*8-v.sleep*.9;
   const mid=upper*op+centre*shut,skew=(-.6-6.4*v.angry)*op-1.25*shut;
   const bend=(9.7-v.angry*1.7)*op+arc*shut;
   return {shut,op,mid,skew,bend,centre,arc,ink:ease(shut/.14)};
 }
 const eyes=[{x:464,y:287,px:469,s:-1},{x:562,y:275,px:561,s:1}];
 const field=[];
 for(const {x:cx,y:cy,px,s} of eyes){
   for(let y=cy-34;y<=cy+26;y++)for(let x=cx-39;x<=cx+39;x++){
     const u=(x-cx)*s,dy=y-cy+.11*(x-cx);
     const edge=ease((39-Math.abs(u))/11);
     const inside=ease((24-Math.abs(x-px))/12)*ease((17-Math.abs(dy))/8);
     const near=ease((27-u)/45);
     const upper=ease((14-dy)/24)*ease((28+dy)/12)*edge;
     const cap=-23.5+Math.max(0,u-6)*.37+Math.max(0,-u-9)*.26;
     const eyeMask=ease((dy-cap+4)/6)*ease((24-dy)/7)*ease((38-u-Math.max(0,dy+6)*.34)/6)*ease((u+32)/7);
     const shade=ease((dy-cap)/24);
     const soft=ease((23-Math.abs(x-px))/8)*ease((16-Math.abs(dy))/6);
     field.push({x:x-406,y:y-232,i:4*((y-232)*216+x-406),s,inside,
       brow:upper*(near*13.2-1.35),shy:upper*4,
       squash:soft*(x-px)*.052,eyeMask,shade,dy,u:clamp(u/22,-1.26,1.32)});
   }
 }
 function gaze(v,L){
   const src=reference.data,dst=plate.data;
   dst.set(src);
   const dx=clamp(v.gx,-1,1)*(3.4-.9*v.angry);
   const dy=clamp(v.gy,-1,1)*1.82;
   for(let n=0;n<field.length;n++){
     const k=field[n];
     // Shared gaze; a tiny offset compensates for the asymmetric original fringe.
     const x=k.x-(dx+(k.s<0?-1.25:.5))*k.inside-k.squash;
     const y=k.y-dy*k.inside-k.brow*v.angry-k.shy*v.shy;
     const u=Math.floor(x),z=Math.floor(y),a=x-u,b=y-z;
     const pos=(z*216+u)*4;
     let fade=0;
     if(L.shut>0){
       const t=k.u,t2=t*t;
       const top=L.mid+L.skew*t+L.bend*t2;
       const lower=(16.8-9.2*t2)*L.op+(L.centre-1.25*t+L.arc*t2)*L.shut;
       // Hide only the region actually covered by a lid. Keep the iris fixed.
       const above=ease((top+1.65-k.dy)/2.05);
       const below=ease((k.dy-lower+1.8)/2.8)*ease(L.shut/.50);
       const corners=ease((Math.abs(t)-.86)*6.4)*ease(L.shut/.42);
       fade=k.eyeMask*L.ink*Math.max(above,below,corners,ease((L.shut-.92)/.08));
     }
     const warm=k.shade*(1-.18*Math.abs(k.dy-3)/20);
     for(let j=0;j<3;j++){
       const p=pos+j;
       const pixel=(1-b)*(src[p]*(1-a)+src[p+4]*a)+b*(src[p+864]*(1-a)+src[p+868]*a);
       const skin=j===0?251+4*warm:(j===1?190:185)+29*warm;
       dst[k.i+j]=pixel+(skin-pixel)*fade
     }
   }
   c.putImageData(plate,0,0);
 }
 function eye(right,v,L){
   const {x,y,s}=eyes[right?1:0];
   const shut=clamp(v.lid);
   if(shut<.004&&v.angry<.01)return;
   c.save();c.translate(x,y);c.rotate(-.108);c.scale(s,1);
   c.lineJoin=c.lineCap='round';
   if(shut>.004){
     c.save();
     c.globalAlpha=L.ink;
     const y=x=>L.mid+L.skew*x/22+L.bend*x*x/484;
     const t=1.92+.94*L.op,inner=y(-22),outer=y(22),control=2*L.mid-(inner+outer)/2;
     // Taper the line towards the tear duct, flare at the outer corner.
     const outline='M-22 '+inner+' Q0 '+(control-2*t)+' 22 '+(outer-t)+' Q26 '+(outer-t)+' 30 '+(outer-5.6)+' Q26 '+(outer+1.6)+' 21 '+(outer+t*.66)+' Q0 '+(control+t*1.46)+' -22 '+inner+'Z';
     const lash=c.createLinearGradient(-23,0,28,0);
     lash.addColorStop(0,'#8b4a50');lash.addColorStop(.51,'#422039');lash.addColorStop(1,'#643143');
     path(outline,lash);
     for(const x of [15,19])path('M'+(x-1)+' '+y(x)+' q3 -1 4 -5',0,'#623145',1.38);
     if(L.shut>.1&&L.shut<.94){
       c.globalAlpha=.48*ease((L.shut-.1)/.4)*ease((.94-L.shut)/.24);
       const low=x=>(16.8-9.2*x*x)*L.op+(L.centre-1.25*x+L.arc*x*x)*L.shut;
       path('M-15.4 '+low(-.7)+' Q0 '+(2*low(0)-.5*(low(-.7)+low(.7)))+' 15.4 '+low(.7),0,'#a56770',1.2)
     }
     c.restore()
   }
   if(v.angry>.01){
     c.globalAlpha=.91*v.angry;
     path('M-25 -11 Q-13 -12 4 -22 Q12 -26 19 -25 Q8 -25 -14 -9 Q-23 -5 -25 -11Z','#734051');
     c.globalAlpha=.78*v.angry;
     path('M-18 -5 Q-2 -10 13 -18',0,'#a75461',1.35)
   }
   c.restore()
 }

 function paintFace(v){
   paintFeatures(v);
   drawForeground();
 }
 function paintFeatures(v){
   const L=lidGeometry(v);c.setTransform(1,0,0,1,-406,-232);gaze(v,L);
   eye(false,v,L);eye(true,v,L);
   blush(462,310,v.shy+v.angry*.92);blush(569,300,v.shy+v.angry*.92);
   if(v.angry>.02){
      c.save();c.globalAlpha=.68*v.angry;
      for(const [x,y] of [[457,311],[573,299]]){
        c.save();c.translate(x,y);
        for(const u of [-6,0,6])path('M'+u+' -3 l-3 6',0,'#f26a7c',1.25);
        c.restore()
      }
      c.restore()
   }
   c.save();c.translate(519,329);c.rotate(-.06);
   const skin=c.createRadialGradient(0,0,8,0,0,21);skin.addColorStop(0,'#ffdedb');skin.addColorStop(.47,'#ffdfdc');skin.addColorStop(1,'#ffdfdc00');
   c.fillStyle=skin;c.fillRect(-23,-23,46,46);
   if(v.angry>.03){
     c.save();c.globalAlpha=clamp(v.angry*3);
     c.translate(-2,-.7);c.lineJoin=c.lineCap='round';
     const puff=2.3+v.angry*1.2;
     path('M-10 3 Q-7 -2 -3 0 Q0 '+puff+' 3 -.5 Q7 -2 10 2',0,'#ac4e5b',2.05);
     path('M-3 5 Q0 6 4 4',0,'#ffacac',1.4);c.restore();
     c.restore();return
   }
   const width=11+3*v.happy-5*v.sleep-3*v.shy;
   let d=clamp(.1+v.talk*.9+v.happy*.55+v.sleep*.25-v.angry*.8-v.shy*.28);
   const u=5-10*v.angry-3*v.sleep;
   if(d<.18)path('M-'+width+' -1 Q0 '+(2*u)+' '+width+' -1',0,'#af5050',1.9);
   else{
     c.scale(width/11,1);
     const m='M-11 -2 Q-7 '+(-2-8*d)+' 10 -3 Q12 '+(2+10*d)+' 0 '+(3+7*d)+' Q-10 '+(2+7*d)+' -11 -2';
     path(m,'#ec8a8d','#b4545c',1.4);c.clip(new Path2D(m));path('M-9 7 Q-3 -1 9 3 L11 14H-9Z','#ffb6ae');
   }c.restore()
 }
 if(!gl){
   const a=canvas.getContext('2d');
   // Precompose the head band, then warp the band once, including the fringe.
   const band=document.createElement('canvas');band.width=1024;band.height=120;
   const bed=band.getContext('2d');
   bed.drawImage(img,0,232,1024,120,0,0,1024,120);
   return {type:'canvas2d',draw(v){
     paintFace(v);bed.drawImage(face,406,0);a.setTransform(canvas.width/1184,0,0,canvas.height/1712,80*canvas.width/1184,114*canvas.height/1712);
     a.clearRect(-80,-114,1184,1712);
     const dx=v.gx*17,dy=v.breath*6+v.gy*8+v.sleep*19;
     for(let y=0;y<1536;y+=8){
       const f=clamp((630-y)/240),z=clamp((950-y)/630);
       const x=dx*f+Math.sin(y/240)*v.wind*z*6;
       const py=y+dy*f-z*v.bounce;
       const tail=clamp(1-Math.abs(y-535)/350);
       if(y>=232&&y<352){
         a.drawImage(band,0,y-232,1024,8,x,py,1024,9)
       }else if(tail){
         const split=660+clamp((y-640)/180)*92;
         a.drawImage(img,0,y,split,8,x,py,split,9);
         a.drawImage(img,split,y,1024-split,8,x+split-1,py,1025-split+v.wag*36*tail,9)
       }else if(y<160){
         a.drawImage(img,0,y,512,8,x-v.earL*23*(1-y/160),py,513,9);
         a.drawImage(img,512,y,512,8,x+512+v.earR*23*(1-y/160),py,512,9)
       }else a.drawImage(img,0,y,1024,8,x,py,1024,9)
     }

   }}
 }
 const vert=`
 attribute vec2 xy;
 varying vec2 uv;
 uniform vec4 gaze; // look x,y, tilt, breathing
 uniform vec4 hair; // wind, left ear, right ear, tail
 uniform vec4 body; // wave, bounce, sleepy, excited
 void main(){
   vec2 p=xy, q=p;
   uv=p/vec2(1024.,1536.);
   float x=p.x, y=p.y, side=sign(x-510.);
   float head=1.-smoothstep(329.,438.,y);
   float top=1.-smoothstep(285.,1030.,y);
   float hairEnd=smoothstep(260.,367.,y)*(1.-smoothstep(382.,449.,y))*smoothstep(58.,151.,abs(x-510.));
   float lock=smoothstep(175.,345.,y)*smoothstep(90.,172.,abs(x-510.))*head;
   float inside=1.-smoothstep(80.,218.,abs(x-510.));
   float face=head*inside;
   float fringe=(1.-smoothstep(235.,291.,y))*smoothstep(128.,241.,y)*inside;
   float arm=(1.-smoothstep(358.,403.,x))*smoothstep(320.,370.,y)*(1.-smoothstep(414.,517.,y));
   float sleeve=smoothstep(493.,881.,y)*(1.-smoothstep(957.,1084.,y))*smoothstep(75.,290.,abs(x-460.));
   float hem=smoothstep(723.,952.,y)*(1.-smoothstep(1000.,1115.,y));
   float pivot=652.+smoothstep(682.,830.,y)*105.;
   float tail=smoothstep(pivot-9.,pivot+48.,x)*smoothstep(371.,441.,y)*(1.-smoothstep(870.,1018.,y));
   float tuft=tail*(1.-smoothstep(441.,890.,y));
   float a=gaze.z*head;
   vec2 local=p-vec2(510.,363.);
   q+=mat2(cos(a)-1.,sin(a),-sin(a),cos(a)-1.)*local;
   q.x+=gaze.x*(17.*head+9.*face+6.*top)+hair.x*(4.*top+7.*fringe+10.*lock+7.*hairEnd);
   q.y+=gaze.y*(9.*head+6.*face)+gaze.w*7.*top+body.z*head*20.-body.y*top;
   float ear=(x<500.?hair.y:hair.z)*(1.-smoothstep(9.,161.,y));
   q+=vec2(side*38.,22.)*ear;
   q.y+=hair.x*4.*lock*side;
   q.x+=arm*(body.x*31.+hair.x*3.);
   q.y+=arm*abs(body.x)*7.;
   q.x+=(sleeve*(hair.x*10.+side*max(body.w,0.)*9.)+hem*hair.x*6.)*(1.-tail);
   q.y+=sleeve*(gaze.w*4.-max(body.w,0.)*7.);
   q.x+=hair.w*(tuft*54.+tail*11.);
   q.y+=tuft*(hair.w*27.+hair.x*13.+body.z*34.-max(body.w,0.)*15.)+tail*hair.x*6.;
   float cheek=smoothstep(26.,57.,abs(x-518.))*(1.-smoothstep(66.,96.,abs(x-518.)))*(1.-smoothstep(11.,40.,abs(y-317.+(x-518.)*.115)));
   q.x+=side*cheek*max(-body.w,0.)*6.;
   q.x+=sin(y*.012)*hair.x*3.*top;
   gl_Position=vec4((q.x+80.)/592.-1.,1.-(q.y+114.)/856.,0.,1.);
 }`;
 const frag=`
 precision highp float;
 varying vec2 uv;
 uniform sampler2D sprite;
 uniform sampler2D face;
 void main(){
   vec2 pt=(uv*vec2(1024.,1536.)-vec2(406.,232.))/vec2(216.,120.);
   vec4 color=texture2D(sprite,uv);
   if(pt.x>=0.&&pt.x<=1.&&pt.y>=0.&&pt.y<=1.) color=texture2D(face,pt);
   gl_FragColor=color;
 }`;
 const prog=gl.createProgram();
 for(const [kind,text] of [[gl.VERTEX_SHADER,vert],[gl.FRAGMENT_SHADER,frag]]){
   const s=gl.createShader(kind);gl.shaderSource(s,text);gl.compileShader(s);
   if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));gl.attachShader(prog,s)
 }
 gl.linkProgram(prog);if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(prog));gl.useProgram(prog);
 const points=[],indices=[],nx=64,ny=96;
 for(let j=0;j<=ny;j++)for(let i=0;i<=nx;i++){
   points.push(i*16,j*16);
   if(i<nx&&j<ny){const k=j*(nx+1)+i;indices.push(k,k+1,k+nx+1,k+nx+1,k+1,k+nx+2)}
 }
 const buffer=(type,arr)=>{gl.bindBuffer(type,gl.createBuffer());gl.bufferData(type,arr,gl.STATIC_DRAW)};
 buffer(gl.ARRAY_BUFFER,new Float32Array(points));buffer(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(indices));
 const loc=gl.getAttribLocation(prog,'xy');
 gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);
 const uniform=name=>gl.getUniformLocation(prog,name);
 const [g,h,b]=['gaze','hair','body'].map(uniform);
 const T=gl.TEXTURE_2D;
 gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);
 for(const [i,im] of [img,face].entries()){
   gl.activeTexture(gl.TEXTURE0+i);
   gl.bindTexture(T,gl.createTexture());
   for(const k of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(T,k,gl.CLAMP_TO_EDGE);
   for(const k of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(T,k,gl.LINEAR);
   gl.texImage2D(T,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);
   gl.uniform1i(uniform(i?'face':'sprite'),i)
 }
 return {type:'webgl',draw(v){
   paintFace(v);gl.viewport(0,0,canvas.width,canvas.height);
   gl.texSubImage2D(T,0,0,0,gl.RGBA,gl.UNSIGNED_BYTE,face);
   gl.uniform4f(g,v.gx,v.gy,v.tilt,v.breath);
   gl.uniform4f(h,v.wind,v.earL,v.earR,v.wag);
   gl.uniform4f(b,v.wave,v.bounce,v.sleep,v.happy-v.angry);
   gl.clear(gl.COLOR_BUFFER_BIT);
   gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0)
 }}
}

/* Drop-in renderer and interaction controller. */
const foxVoiceKey='qiu.fox.voice.v1';
function attachFoxChat(root,portrait,react,stopTouch,voice){

 const style=document.createElement('style');
 style.textContent=`
 .fox-talk{position:absolute;top:40px;right:0;width:36px;height:36px;border-radius:50%;background:#1076de;color:white;display:grid;place-items:center;box-shadow:0 4px 14px #095dc43b;border:2px solid white}
 .fox-talk:hover{transform:scale(1.08)}
 :host([folded]) .fox-talk,:host([stage]) .fox-talk{display:none}
 .fox-window{box-sizing:border-box;pointer-events:auto;position:fixed;inset:auto;margin:0;padding:0;border:1px solid #dce6f5;border-radius:24px;box-shadow:0 16px 64px #17315833;width:min(370px,calc(100vw - 24px));height:min(490px,calc(100dvh - 36px));max-height:none;max-width:none;background:#fafbff;color:#19385c;font:500 15px/1.6 system-ui,"Microsoft YaHei",sans-serif;text-align:left;user-select:text}
 .fox-window[open]{display:flex;flex-direction:column}
 :host([talking]){z-index:1000}
 .fox-window{z-index:5}
 .fox-window.slim header{padding:6px 9px;gap:4px}
 .fox-window.slim header img,.fox-window.slim header small,.fox-window.slim .welcome img,.fox-window.slim .meter{display:none}
 .fox-window.slim header strong{font-size:15px}
 .fox-window.slim .compose,.fox-window.slim .messages{padding:6px}
 .fox-window.slim .send{padding:8px}
 .fox-window.slim footer{font-size:10px;margin:2px 0 0}
 .fox-window.slim .messages .welcome{margin:0 auto}
 .fox-window.slim{overflow:auto}
 .fox-window.slim .messages{min-height:48px}
 .fox-window header,.fox-window footer,.fox-window form{display:flex;align-items:center;gap:10px}
 .fox-window header{background:linear-gradient(115deg,#ffeff4,#e4f2ff);padding:16px}
 .fox-window header img{flex:none;object-fit:cover;border-radius:50%;width:48px;height:48px;border:2px solid white;background:#fff8fa}
 .fox-window .timbre{display:block;background:#ffffffb8;color:#255591;border:1px solid #d5e3fa;border-radius:12px;padding:2px 4px;font:inherit;font-size:12px;cursor:pointer;margin-top:3px}
 .fox-window.slim .timbre{margin-top:0}
 .fox-window .guide-again,.fox-window .guide-enable{background:#eef5ff;color:#1268bf;border-radius:16px;padding:4px 10px;margin-top:6px;font-size:12px}
 .fox-window strong{font-size:18px;letter-spacing:1px}
 .fox-window small{display:block;color:#56708b;font-size:12px}
 .fox-window button{padding:7px;color:#415e7e;white-space:nowrap;font-size:13px}
 .fox-window button:hover{color:#0873dc}
 .fox-window .close-ai{font:24px/1 system-ui}
 .fox-window .messages{flex:1;overflow:auto;min-height:0;overscroll-behavior:contain;padding:15px;background:linear-gradient(165deg,#fffbfd,#f2f7ff)}
 .fox-window .messages p{width:fit-content;max-width:84%;margin:0 0 13px;padding:10px 13px;box-sizing:border-box;border-radius:4px 16px 16px;background:white;box-shadow:0 2px 10px #35577c0e;white-space:pre-wrap;overflow-wrap:anywhere}
 .fox-window .messages .mine{margin-left:auto;background:#116fdb;color:white;border-radius:16px 4px 16px 16px}
 .fox-window .messages .welcome{font-size:14px;color:#5a7190;text-align:center;margin:30px auto 0}
 .fox-window .messages .welcome img{display:block;width:96px;height:144px;object-fit:contain;margin:0 auto 12px}
 .fox-window .messages .error{color:#a53656}
 .fox-window a{color:#116fdb}
 .fox-window .compose{background:white;padding:12px 14px;border-top:1px solid #e1eaf7}
 .fox-window textarea{resize:none;flex:1;min-width:0;color:inherit;font:inherit;font-size:16px;background:#f5f8fd;border-radius:13px;border:1px solid #dae6f8;padding:9px 12px;line-height:1.4}
 .fox-window textarea:focus{outline:2px solid #abcffc}
 .fox-window .send{background:#0d71dc;color:white;border-radius:13px;padding:10px 15px;font-size:15px}
 .fox-window .send:hover{color:white;background:#035ec1}
 .fox-window .send:disabled{opacity:.55;cursor:wait}
 .fox-window .fox-read,.fox-window .voice-toggle{background:#edf5ff;color:#1761ac;border-radius:14px;padding:5px 9px;font-size:12px;line-height:1.3}
 .fox-window .fox-read{display:block;margin-top:6px}
 .fox-window .voice-toggle[aria-pressed=true]{background:#126ad6;color:white}
 .fox-window footer{margin-top:7px;justify-content:space-between;color:#627897;font-size:11px}
 @media(max-width:760px),(max-height:520px){.fox-talk{width:32px;height:32px;right:-2px;top:28px}.fox-window header{padding:10px}.fox-window .messages .welcome{margin-top:4px}.fox-window .messages .welcome img{height:100px}}
 `;
 root.append(style);
 const box=document.createElement('div');
 box.innerHTML=`<button class="fox-talk" type="button" aria-label="和秋月雾雪聊天" title="和秋月雾雪聊天" aria-haspopup="dialog"><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M7 18 3 21l1-6a9 9 0 1 1 3 3Z"/><path d="M8 11h.1m3.9 0h.1m3.9 0h.1" stroke-width="2.8"/></svg></button>
 <dialog class="fox-window" aria-label="秋月雾雪 AI 对话">
 <header><img alt=""><div style="flex:1"><strong>秋月雾雪</strong><select class="timbre" aria-label="切换聊天和触碰音色" title="同时切换聊天朗读和触碰配音"><option value="new">音色 · 新声</option><option value="original">音色 · 原声</option></select></div><button type="button" class="clear-ai">清空</button><button type="button" aria-label="关闭聊天" class="close-ai">×</button></header>
 <div class="messages" role="log" aria-live="polite"></div>
 <div class="compose"><form><textarea aria-label="聊天内容" rows="1" maxlength="500" placeholder="想聊点什么？"></textarea><button type="submit" class="send">发送</button></form>
 <footer><button type="button" class="voice-toggle" aria-pressed="false">自动朗读 · 关</button><span>朗读由 Fish Audio 提供</span><span class="meter">0/500</span></footer></div></dialog>`;
 root.append(box);
 const q=s=>box.querySelector(s),dialog=q('dialog'),log=q('.messages'),input=q('textarea'),send=q('.send');
 q('header img').src=portrait;
 const timbre=q('.timbre');
 timbre.value=voice.id;
 timbre.onchange=()=>{
   stopVoice();stopTouch();
   voice.id=timbre.value==='original'?'original':'new';
   try{localStorage.setItem(foxVoiceKey,voice.id)}catch{}
 };
 const voiceToggle=q('.voice-toggle');
 const moods={happy:'开心',excited:'兴奋',shy:'害羞',angry:'生气',sad:'难过',calm:'平静',surprised:'惊喜'};
 let activeVoice=null,autoVoice=false;
 function stopVoice(){
   const old=activeVoice;if(!old)return;
   activeVoice=null;old.ctrl.abort();old.audio.pause();
   old.btn.textContent=old.title;
 }
 voiceToggle.onclick=()=>{
   autoVoice=!autoVoice;
   voiceToggle.setAttribute('aria-pressed',String(autoVoice));
   voiceToggle.textContent=autoVoice?'自动朗读 · 开':'自动朗读 · 关';
   if(!autoVoice)stopVoice();
 };
 function voiceButton(out,data){
   if(!data.voice||!Object.hasOwn(moods,data.emotion))return;
   const btn=document.createElement('button'),title='▷ '+moods[data.emotion]+' · 朗读';
   btn.type='button';btn.className='fox-read';btn.textContent=title;
   btn.title='由 Fish Audio 合成，最多朗读前 160 字';
   out.append(btn);
   const cache=new Map();
   btn.onclick=async()=>{
     if(activeVoice?.btn===btn){stopVoice();return}
     stopVoice();
     const id=voice.id;let blob=cache.get(id);
     const audio=new Audio(),ctrl=new AbortController(),job={audio,ctrl,btn,title};
     activeVoice=job;btn.textContent='合成中 · 取消';
     const timer=setTimeout(()=>ctrl.abort(),23500);
     let url;
     const finish=()=>{if(url)URL.revokeObjectURL(url);if(activeVoice===job)stopVoice()};
     ctrl.signal.addEventListener('abort',()=>{if(url)URL.revokeObjectURL(url)},{once:true});
     try{
       if(!blob){
         const res=await fetch('/api/fox/voice',{method:'POST',redirect:'error',cache:'no-store',credentials:'same-origin',
           headers:{'Content-Type':'application/json','X-Fox-Chat':'1'},body:JSON.stringify({ticket:data.voice,voice:id}),signal:ctrl.signal});
         if(!res.ok)throw new Error(String(res.status));
         blob=await res.blob();if(activeVoice===job)cache.set(id,blob);
       }
       if(activeVoice!==job)return;
       audio.src=url=URL.createObjectURL(blob);
       audio.onended=finish;
       audio.onerror=()=>{if(activeVoice===job){finish();cache.delete(id);btn.textContent='播放失败 · 重试'}};
       stopTouch();await audio.play();
       if(activeVoice===job){react(data.emotion);btn.textContent='Ⅱ '+moods[data.emotion]+' · 停止'}
     }catch(e){
       if(activeVoice!==job)return;
       finish();
       btn.textContent=e.name==='NotAllowedError'?'▷ 点击播放':e.message==='429'?'已达朗读限额':e.message==='403'?'朗读已过期':'语音暂不可用 · 重试';
     }finally{clearTimeout(timer)}
   };
   if(autoVoice&&dialog.open)btn.click();
 }

 let turns=[],pending=null;
 function bubble(value,kind=''){
   const node=document.createElement('p');node.className=kind;node.textContent=value;
   log.append(node);log.scrollTop=log.scrollHeight;return node;
 }
 function count(){q('.meter').textContent=input.value.length+'/500'}
 function reset(){stopVoice();
   pending?.abort();pending=null;turns=[];input.value='';count();send.disabled=false;
   log.innerHTML='<div class="welcome"><img alt="" src="/static/img/qiu-fox-v2.webp">和秋月雾雪聊聊吧<br><small>登录后可用。消息发给 DeepSeek，朗读时回复发给 Fish Audio，请勿输入隐私信息。</small><button class="guide-again">这页是做什么的？</button><button class="guide-enable" hidden>恢复自动介绍</button></div>';
 }
 reset();
 const host=root.host,talk=q('.fox-talk');
 let side='';
 const bound=(x,a,b)=>Math.max(a,Math.min(b,x));
 function dock(){
   if(!dialog.open||host.hidden)return;
   const v=window.visualViewport,b=host.getBoundingClientRect();
   const w=Math.min(v?.width||innerWidth,document.documentElement.clientWidth);
   const h=v?.height||innerHeight,pad=8,gap=14;
   const L=(v?.offsetLeft||0)+pad,T=(v?.offsetTop||0)+pad,R=L+w-2*pad,B=T+h-2*pad;
   const room={left:b.left-gap-L,right:R-b.right-gap,above:b.top-gap-T,below:B-b.bottom-gap};
   const best=(a,c,min)=>[a,c].includes(side)&&room[side]>=min?side:room[a]>=room[c]?a:c;
   const horizontal=best('left','right',342),vertical=best('above','below',340);
   const wide=room[horizontal]>=315;
   const across=wide||room[vertical]<254&&room[horizontal]/300>room[vertical]/290;
   side=across?horizontal:vertical;
   const width=Math.max(1,Math.min(370,R-L,across?room[side]:Infinity));
   const height=Math.max(1,Math.min(490,B-T,across?Infinity:room[side]));
   const x=across?(side==='left'?b.left-gap-width:b.right+gap):b.left+(b.width-width)/2;
   const y=across?b.bottom-height:(side==='above'?b.top-gap-height:b.bottom+gap);
   dialog.dataset.side=side;
   dialog.classList.toggle('slim',width<300||height<300);
   Object.assign(dialog.style,{inset:'auto',width:width+'px',height:height+'px',
     left:bound(x,L,R-width)+'px',top:bound(y,T,B-height)+'px'});
 }
 const pages=new Map(Object.entries({
   '首页':'/','作品推荐':'/RecWorks.html','画家专区':'/art','二创专区':'/fanwork',
   '聊天室':'/chat','留言板':'/guestbook','签到':'/checkin','本周乐色王':'/ew.html',
   '开发人员':'/devs.html','全部入口':'/nav'
 }));
 function intent(text){
   const m=text.match(/^(?:秋月雾雪[，, ]*)?(?:请)?(?:帮我|给我)?(?:打开|进入|带我去看?|查看|去看看?|回到)\s*(.+?)[吧。！!]*$/u);
   if(!m)return;
   const s=m[1].trim();
   if(pages.has(s))return {kind:'page',name:s};
   const work=s.match(/^(?:作品推荐(?:页)?(?:里面的|里的|中的|下的|里|中|的|[:：])?\s*|作品[:： ]\s*|《)(.+?)》?$/u);
   if(work)return {kind:'work',name:work[1].replace(/^《|》$/g,'').trim()};
   const user=s.match(/^[「“]?(.{1,48}?)[」”]?\s*的(?:个人)?主页$/u);
   if(user)return {kind:'profile',name:user[1].trim()};
   if(/^打开/.test(text))return {kind:'work',name:s,guess:true};
 }
 let guiding=null;
 async function guideProfile(text,out,ctrl,action=intent(text)){
   if(!action)return false;
   const {kind,name}=action,signal=ctrl.signal;
   const profile=kind==='profile',work=kind==='work';
   if(!name||(!profile&&!work&&!pages.has(name)))return false;
   const label=profile?name+' 的个人主页':work?'《'+name+'》':name;
   guiding=ctrl;
   let layer,hide,highlight;
   const cancel=()=>ctrl.abort();
   const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms)).then(()=>signal.throwIfAborted());
   try{
     out.textContent='正在查找 '+label+'…';
     const ids=new Set(),authors=new Map();
     if(work){
       const res=await fetch('/static/data/recworks.json',{signal,redirect:'error',cache:'no-cache'});
       if(!res.ok)throw Error();
       const data=await res.json();
       const norm=s=>String(s).normalize('NFKC').trim().toLowerCase();
       for(const item of data.items||data){
         if(norm(item.work_name)===norm(name)&&/^[1-9]\d*$/.test(String(item.id))){
           ids.add(String(item.id));authors.set(String(item.id),item.qq_name||'');
         }
       }
     }else if(!profile)ids.add('page');
     else for(let i=1;;i++){
       const res=await fetch('/api/users/list?page='+i+'&per_page=60',{signal,redirect:'error',credentials:'same-origin'});
       if(!res.ok)throw Error();
       const data=await res.json();
       for(const u of data.users){
         if(u.nickname?.trim()===name&&/^[1-9]\d*$/.test(String(u.id)))ids.add(String(u.id));
       }
       if(i>=Number(data.pages||1))break;
       if(i>=10)throw Error();
     }
     signal.throwIfAborted();
     if(!ids.size&&action.guess)return false;
     if(!ids.size){out.textContent='没找到「'+name+'」，请确认完整名称。';return true}
     const url=id=>location.origin+(profile?'/u/'+id:work?'/works/'+id:pages.get(name));
     function choice(id){
       const a=document.createElement('a');
       a.href=url(id);a.textContent=label+(id==='page'?'':' · '+(authors.get(id)||'')+' #'+id)+' ↗';
       a.style.cssText='display:block;color:#0866cf;padding:9px 6px;overflow-wrap:anywhere;font-weight:bold';
       out.append(a);return a;
     }
     if(ids.size>1){
       out.textContent='找到多个结果，请选一个：';
       ids.forEach(choice);return true;
     }
     const id=[...ids][0],dest=url(id);
     if(location.origin+location.pathname===dest){out.textContent='这里就是'+label+'啦。';return true}
     const card=[...document.querySelectorAll(profile?'#member-grid a.member':work?'#cards .work a.title':'a[href]')].find(a=>
       a.href===dest&&getComputedStyle(a).visibility==='visible'&&!a.closest('[inert],dialog,form')&&a.getBoundingClientRect().width&&(!a.target||a.target==='_self')&&!a.hasAttribute('download'));
     out.textContent='找到 '+name+' 啦！';
     const target=card||choice(id);
     log.scrollTop=log.scrollHeight;
     input.blur();
     const start=talk.getBoundingClientRect(),quiet=matchMedia('(prefers-reduced-motion: reduce)').matches;
     layer=document.createElement('div');
     layer.style.cssText='position:fixed;inset:0;pointer-events:none;z-index:2147483647';
     const ui=layer.attachShadow({mode:'open'});
     ui.innerHTML='<button style="position:absolute;top:14px;left:50%;transform:translateX(-50%);background:#183960;color:white;border:2px solid white;border-radius:25px;padding:11px 17px;box-shadow:0 5px 22px #1234;pointer-events:auto;cursor:pointer;max-width:95%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font:600 14px sans-serif"></button><svg width="34" height="40" style="position:absolute;left:0;top:0;filter:drop-shadow(1px 2px 3px #1245)" viewBox="0 0 34 40"><path d="M3 3L29 21L18 22L24 34L17 37L11 24L3 32Z" fill="#1678ed" stroke="white" stroke-width="3" stroke-linejoin="round"/></svg>';
     const stop=ui.querySelector('button'),cursor=ui.querySelector('svg');
     stop.textContent='正在打开 '+label+'　× 取消';
     stop.onclick=cancel;
     document.body.append(layer);
     signal.addEventListener('abort',()=>{layer.remove();hide?.remove();highlight?.cancel()},{once:true});
     if(card){
       hide=document.createElement('style');hide.textContent=':host{opacity:0!important;pointer-events:none!important} *{pointer-events:none!important}';root.append(hide);
       card.scrollIntoView({block:'center',behavior:quiet?'instant':'smooth'});
     }
     const at=(x,y)=>'translate('+x+'px,'+y+'px)';
     cursor.style.transform=at(start.x+14,start.y+14);
     if(quiet)cursor.style.display='none';
     await pause(card&&!quiet?700:180);
     function point(){
       const r=target.getBoundingClientRect();return [r.left+r.width*.57,r.top+r.height*.54];
     }
     const [x,y]=point();
     if(y<85){stop.style.top='auto';stop.style.bottom='14px'}
     highlight=target.animate([{outline:'3px solid #248aff',outlineOffset:'3px'},{outline:'3px solid #ff85a7',outlineOffset:'5px'}],{duration:1100,fill:'both'});
     if(!quiet){
       cursor.animate([{transform:cursor.style.transform},{transform:at(x,y)}],{duration:660,easing:'ease-in-out',fill:'forwards'});
       await pause(670);
       cursor.animate([{transform:at(x,y)},{transform:at(x,y)+' scale(.73)'},{transform:at(x,y)}],{duration:260});
     }
     await pause(quiet?800:280);
     const [cx,cy]=point();
     if(!target.isConnected||target.href!==dest||target.hasAttribute('download')||(target.target&&target.target!=='_self')||
       document.hidden||Math.hypot(cx-x,cy-y)>6||!target.contains(target.getRootNode().elementFromPoint(cx,cy))){
       out.textContent='页面位置变了，点这里打开：';choice(id);return true;
     }
     if(card)out.textContent='正在打开 '+label+'。';
     target.click();
   }catch{
     out.textContent=signal.aborted?'已取消导航。':'暂时查不到站内内容，请稍后再试。';
   }finally{
     highlight?.cancel();hide?.remove();layer?.remove();
     if(guiding===ctrl)guiding=null;
   }
   return true;
 }



 function closeChat(){stopVoice();guiding?.abort();
   dialog.close();side='';host.removeAttribute('talking');talk.setAttribute('aria-expanded','false');
 }
 talk.setAttribute('aria-expanded','false');
 talk.onclick=()=>{
   if(dialog.open){closeChat();return}
   host.setAttribute('talking','');talk.setAttribute('aria-expanded','true');
   dialog.show();dock();log.scrollTop=log.scrollHeight;
   if(!matchMedia('(pointer:coarse)').matches)input.focus({preventScroll:true});
 };
 q('.close-ai').onclick=closeChat;
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&dialog.open)closeChat()});
 window.addEventListener('pagehide',()=>{closeChat();reset()});
 window.visualViewport?.addEventListener('resize',dock);
 window.visualViewport?.addEventListener('scroll',dock);
 new ResizeObserver(dock).observe(host);
 input.oninput=count;
 input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229&&!matchMedia('(pointer:coarse)').matches){e.preventDefault();q('form').requestSubmit()}};
 q('form').onsubmit=async e=>{
   e.preventDefault();const text=input.value.trim();if(!text||pending)return;
   stopVoice();const ctrl=pending=new AbortController(),timer=setTimeout(()=>ctrl.abort(),24000);
   const messages=[...turns.slice(-6),text];
   q('.welcome')?.remove();bubble(text,'mine');const out=bubble('正在回复…');
   input.value='';count();send.disabled=true;input.focus();
   try{
     if(await guideProfile(text,out,ctrl))return;
     const res=await fetch('/api/fox/chat',{method:'POST',credentials:'same-origin',cache:'no-store',redirect:'error',signal:ctrl.signal,headers:{'Content-Type':'application/json','X-Fox-Chat':'1'},body:JSON.stringify({messages})});
     const data=await res.json();
     if(ctrl!==pending)return;
     if(!res.ok||!data.reply){
       out.className='error';out.textContent=data.error||'暂时无法回复，请稍后重试。';
       if(res.status===401){const a=document.createElement('a');a.href='/login';a.textContent=' 去登录';out.append(a)}
       if(!input.value)input.value=text;
     }else{
       turns=[...messages,data.reply].slice(-6);out.textContent=data.reply;react(data.emotion);voiceButton(out,data);
       const nav=data.navigation;
       if(nav&&typeof nav.name==='string'&&['work','profile','page'].includes(nav.kind)&&
          (nav.kind!=='page'||pages.has(nav.name))){
         const go=document.createElement('button');go.type='button';go.className='send';
         go.textContent='打开'+({page:'页面',work:'作品',profile:'个人主页'})[nav.kind]+' · '+nav.name+' ↗';
         go.style.cssText='display:block;margin-top:8px;max-width:100%;overflow-wrap:anywhere';
         go.onclick=async()=>{
           if(pending)return;
           const run=pending=new AbortController();
           send.disabled=true;
           const timeout=setTimeout(()=>run.abort(),15000);
           try{await guideProfile('',out,run,nav)}
           finally{clearTimeout(timeout);if(pending===run){pending=null;send.disabled=false;count()}}
         };
         out.append(go);
       }

     }
   }catch{
     if(ctrl!==pending)return;
     out.className='error';out.textContent='连接超时或中断，请稍后再试。';if(!input.value)input.value=text;
   }finally{
     clearTimeout(timer);
     if(ctrl===pending){pending=null;send.disabled=false;count();log.scrollTop=log.scrollHeight}
   }
 };
 return {dock,closeChat,stopVoice};
}


async function mountFox(host,source,preview=false){
  const root=host.attachShadow({mode:'open'});
  root.innerHTML=`<style>
    :host{display:block;position:fixed;z-index:6;pointer-events:none;right:max(5px,env(safe-area-inset-right));bottom:max(10px,env(safe-area-inset-bottom));width:calc(min(39vh,clamp(154px,15.515vw,270px))*var(--magnify,1));aspect-ratio:2/3;isolation:isolate;user-select:none;color:#193a62;font:600 14px/1.6 system-ui,"Microsoft YaHei",sans-serif;transform-origin:right bottom}
    :host([hidden]),[hidden]{display:none!important}
    button{cursor:pointer;pointer-events:auto;display:block;background:none;padding:0;border:0;font:inherit;color:inherit;-webkit-tap-highlight-color:transparent}
    .figure{width:100%;height:100%;cursor:grab;position:absolute;inset:0;touch-action:none;clip-path:polygon(23% 0,75% 0,71% 25%,88% 29%,99% 46%,92% 61%,69% 72%,55% 68%,51% 100%,35% 100%,31% 69%,10% 67%,6% 54%,20% 36%,22% 22%)}
    .figure:active{cursor:grabbing}
    .figure:focus-visible{outline:none;filter:drop-shadow(0 0 3px #208aff)}
    canvas{position:absolute;width:115.625%;height:111.45833%;left:-7.8125%;top:-7.421875%;pointer-events:none;filter:drop-shadow(0 5px 6px #27346523)}
    .base{position:absolute;left:17%;bottom:-2%;width:55%;height:6%;background:radial-gradient(ellipse,#63376547,transparent 69%);border-radius:50%}
    .ctrl,.mini{position:absolute;width:32px;height:32px;right:0;top:0;border-radius:50%;display:grid;place-items:center;box-shadow:0 3px 11px #2535521a;border:1px solid #dfe6f6;background:#fff;color:#487298}
    .ctrl:hover{color:#0d74d7;background:#f6faff}
    .mini{width:48px;height:48px;border:2px solid white;background:#fde9ee center 2% / 224% auto no-repeat}
    :host([folded]){width:48px;height:48px;right:12px}
    .note{display:flex;max-width:calc(100vw - 36px);width:max-content;gap:7px;border-radius:18px 18px 5px 18px;border:1px solid #f3dfe9;box-shadow:0 4px 19px #64446717;position:absolute;bottom:calc(100% + 13px);right:0;background:#fffffff7;padding:9px 14px;text-align:left;align-items:center}
    .note span{max-width:min(15em,70vw);text-wrap:pretty}
    .note:before{content:'✦';color:#ff809b;font-size:18px}
    .note.under{bottom:auto;top:calc(100% + 10px)}
    .mark{position:absolute;left:71%;top:9%;font:900 clamp(16px,2vw,28px)/1 system-ui,sans-serif;color:#f35a7b;text-shadow:1px 1px 0 white,-1px -1px 0 white,0 2px 9px #b4526533;transform:rotate(9deg);white-space:nowrap}
    .adjust{top:auto;bottom:2px}
    .ctrl:disabled{opacity:.4}
    :host([stage]) .ctrl{display:none}
    :host([stage]) .figure{clip-path:polygon(22% -5%,78% -6%,73% 24%,92% 30%,103% 44%,91% 62%,69% 72%,56% 68%,54% 100%,34% 100%,30% 69%,7% 68%,3% 54%,17% 35%,22% 22%)}
    :host([stage]) .note{right:73%;bottom:76%;border-radius:20px 20px 4px 20px}
    :host([chat]:not([stage])){bottom:max(155px,23vh)}
    @media(max-width:1100px){:host{width:calc(156px * var(--magnify,1))}}
    @media(max-width:760px),(max-height:520px){:host{width:calc(96px * var(--magnify,1));right:max(4px,env(safe-area-inset-right));bottom:max(9px,env(safe-area-inset-bottom))}.ctrl{right:-1px;width:28px;height:28px}.ctrl:not(.adjust){top:-6px}.note{font-size:13px;padding:7px 11px}:host([stage]) .note{bottom:8%;right:78%;left:auto;border-radius:16px 16px 4px 16px;padding:7px 10px;font-size:12px;gap:5px}:host([stage]) .note span{max-width:22vw}}

    .note:not(.intro) .guide-only,.note.intro::before{display:none}
    .note.intro{display:block;width:min(286px,calc(100vw - 36px));box-sizing:border-box;padding:14px 16px;pointer-events:auto;box-shadow:0 8px 30px #244d8720;background:linear-gradient(140deg,#fff6fa,#fff 45%,#f6fbff)}
    .note.intro .guide-head{display:flex;align-items:center;justify-content:space-between;color:#1767ba;margin-bottom:6px;gap:6px}
    .guide-title{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .guide-title:before{content:'✦';color:#ff7596;margin-right:7px}
    .note.intro span{display:block;max-width:none;font-weight:500;line-height:1.75;color:#254868}
    .guide-buttons{display:flex;align-items:center;gap:6px;margin-top:10px}
    .guide-buttons button,.skip-guide{font-size:12px;color:#5b718d;padding:4px}
    .guide-buttons .listen-guide{background:#e7f2ff;color:#1067c6;border-radius:20px;padding:5px 12px}
    .guide-buttons .disable-guide{margin-left:auto}
    .skip-guide{font-size:20px;line-height:1}
    @media print{:host{display:none!important}}
  </style>
  <div class="base"></div><canvas width="592" height="856" aria-hidden="true"></canvas>
  <button class="figure" type="button" aria-label="和秋月雾雪打招呼，可拖动位置"></button>
  <button class="ctrl" type="button" aria-label="收起秋月雾雪" title="收起秋月雾雪"><svg width="18" height="18" viewBox="0 0 20 20"><path d="M4 10H16" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></button>
<button type="button" class="ctrl touch-sound" style="top:auto;bottom:42px"><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9h4l5-4v14l-5-4H3z"/><path class="waves" d="M15.5 8.5q3 3.5 0 7M18.5 5q6 7 0 14"/><path class="off" d="M16 10l5 5m0-5-5 5"/></svg></button>
  <button class="ctrl adjust" type="button" title="切换立绘大小" aria-label="切换立绘大小"><svg width="17" height="17" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12v5h5M12 3h5v5M4 16 16 4"/></svg></button>
  <button class="mini" type="button" aria-label="展开秋月雾雪" hidden></button>
  <div class="note" role="status" aria-live="polite" hidden><div class="guide-head guide-only"><b class="guide-title"></b><button class="skip-guide" aria-label="关闭讲解">×</button></div><span></span><div class="guide-buttons guide-only"><button class="listen-guide">▷ 听讲解</button><button class="disable-guide">不再自动介绍</button></div></div><div class="mark" aria-hidden="true"></div>`;
  const $=s=>root.querySelector(s),figure=$('.figure'),ctrl=$('.ctrl'),mini=$('.mini'),note=$('.note'),mark=$('.mark');
  let canvas=$('canvas');
  let asset=new Image();asset.src=source;await asset.decode();asset=wearBinPin(asset);
  const icon=document.createElement('canvas');icon.width=154;icon.height=231;
  icon.getContext('2d').drawImage(asset,0,0,154,231);
  mini.style.backgroundImage='url("'+icon.toDataURL('image/png')+'")';
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const key='qiu.fox.folded.v1',read=k=>{try{return localStorage.getItem(k)==='1'}catch{return false}};
  let rig,raf=0,prev=0,tx=0,ty=0,gx=0,gy=0,lastTouch=performance.now(),blinkAt=lastTouch+2900;
  const weights={happy:0,shy:0,sleep:0,angry:0};
  let smileLid=0;
  let mode='normal',began=-5000,deadline=0,part='',speechUntil=0,moved=false,drag=null,idle=false,quiet=false,folded=false,suspend=false,manualPause=false;
  let stage=preview,scale=1,frameCount=0;
  const zoomKey='qiu.fox.size.v2';
  if(!preview)try{scale=[.75,1.15].includes(+localStorage.getItem(zoomKey))?+localStorage.getItem(zoomKey):1}catch{}
  let pageDoc=null, pending=false;
  function clearSpace(){
    pending=false;
    if(!pageDoc||stage)return;
    const fox=host.getBoundingClientRect();
    for(const bar of pageDoc.querySelectorAll('.links .heading,#members .heading')){
      const a=bar.querySelector('a');if(!a)continue;
      const box=bar.getBoundingClientRect();
      const shift=!folded&&!host.hidden&&box.bottom>fox.top-8&&box.top<fox.bottom&&fox.left>innerWidth*.46
         ?clamp(box.right-fox.left+4,0,box.width-a.offsetWidth-75):0;
      bar.style.flexWrap=shift>0&&box.width-shift<a.offsetWidth+(bar.querySelector('h2')?.offsetWidth||0)?'wrap':'';const value=shift>0?Math.ceil(shift)+'px':'';
      if(a.style.marginRight!==value)a.style.marginRight=value
    }
  }
  function later(){if(!pending){pending=true;requestAnimationFrame(clearSpace)}}
  function observe(doc){
    if(!doc||doc===pageDoc)return;
    pageDoc=doc;doc.addEventListener('scroll',later,{passive:true});
    if(window.ResizeObserver){const ro=new ResizeObserver(later);ro.observe(doc.body)}
    later()
  }
  const duration=45000;
  const names=['normal','happy','shy','angry','sleep'];
  const clamp=(v,l=0,h=1)=>Math.min(h,Math.max(l,v)),sin=Math.sin,cos=Math.cos;
  const sayList={
    head:['耳朵会痒啦！','再摸一下，就一下哦。','嘘，听见风吹过樱花了吗？'],
    tail:['呜，尾巴要被你摸乱啦！','不许揪尾巴！','哼，先哄哄我再说。'],
    hand:['嗨！今天也来啦。','击掌！说好明天也要见哦。'],
    flower:['这朵樱花，送给你。','春天的颜色，很像你的笑容。'],
    body:['我是秋月雾雪，垃圾站的看板娘！','要一起去看画展吗？','听说群里又有新安利了。'],
    normal:['我在听呢。'],happy:['见到你真好！'],shy:['别一直看着我嘛…'],angry:['哼，才没有生气呢！'],sleep:['唔…让我再睡五分钟…'],wake:['早呀，我刚刚做了个好梦。']
  };
  const counts={};
  const voice={id:'new'};
  try{if(localStorage.getItem(foxVoiceKey)==='original')voice.id='original'}catch{}
  const sound=$('.touch-sound'),silentKey='qiu.fox.silent.v1';
  let silent=read(silentKey),clip=null;
  function stopTouch(){
    if(!clip)return;
    clip.pause();clip=null;
  }
  function paintSound(){
    sound.setAttribute('aria-pressed',String(!silent));
    sound.title=silent?'开启触碰配音':'关闭触碰配音';
    sound.setAttribute('aria-label',sound.title);
    sound.querySelector('.waves').style.display=silent?'none':'';
    sound.querySelector('.off').style.display=silent?'':'none';
  }
  paintSound();
  sound.onclick=()=>{
    silent=!silent;paintSound();stopGuide();listen.hidden=silent;if(silent)stopTouch();
    try{localStorage.setItem(silentKey,silent?'1':'0')}catch{}
  };
  function playTouch(k,i){
    stopTouch();
    if(silent||document.hidden)return;
    chatPanel?.stopVoice();
    const audio=clip=new Audio('/static/audio/'+(voice.id==='original'?'touch-v1':'touch-v2')+'/'+k+i+'.mp3');
    audio.onloadedmetadata=()=>{
      if(audio===clip&&Number.isFinite(audio.duration))
        speechUntil=Math.max(speechUntil,performance.now()+audio.duration*1000+200);
    };
    audio.onended=()=>{if(clip===audio)clip=null};
    audio.play().catch(()=>{if(clip===audio)clip=null});
  }
  window.addEventListener('pagehide',stopTouch);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stopTouch()});

  function setup(force){
    try{rig=FoxRig(canvas,asset,force)}catch(e){
      if(force)throw e;
      const other=canvas.cloneNode();canvas.replaceWith(other);canvas=other;setup(true)
    }
    host.dataset.engine=rig.type
  }
  setup(false);
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();const other=canvas.cloneNode();canvas.replaceWith(other);canvas=other;setup(true);schedule()});
  function layoutNote(){
    if(note.hidden)return;
    note.style.transform='';note.classList.toggle('under',!stage&&host.getBoundingClientRect().top<note.offsetHeight+23);
    let b=note.getBoundingClientRect();
    const x=Math.max(0,9-b.left)-Math.max(0,b.right-innerWidth+9);
    const y=Math.max(0,9-b.top)-Math.max(0,b.bottom-innerHeight+8);
    note.style.transform='translate('+x+'px,'+y+'px)'
  }
  const summaries={"home":"欢迎回到小秋的垃圾桶！想找群友，往下翻翻群友名册吧。","works":"这里是群友的作品推荐。搜作品名或推荐人，点开卡片就能看大家的感受啦。","work":"这里是作品详情。先看看推荐语，再往下读推荐人的个人感受吧。","profile":"这里是群友的个人主页。点一下作品推荐、评论或留言，就能看看对方分享过什么。","art":"这里是画家专区。挑一幅喜欢的画点进去，给画师留句话吧！","painting":"这里是画作详情。看完画，去评论区告诉画师你最喜欢哪个细节吧。","fanwork":"这里是二创专区。点开感兴趣的作品，就能和大家聊聊创作啦。","fan":"这里是二创作品详情。看完作品，别忘了去评论区和作者打个招呼哦。","chat":"这里是聊天室。想和群友聊两句？从一句问好开始吧！","guestbook":"这里是留言板。写下想对大家说的话，过几天再回来看看有没有新回复吧。","checkin":"这里是每日签到。签到能领经验，日历上还能查看哪天漏签了。","weekly":"本周乐色王揭榜啦！来看看哪三位群友上榜了，给他们撒个花吧！","devs":"这里是开发人员页。来认识一下把小站搭起来的伙伴们吧！","nav":"这里收齐了小站的入口。想看画、找作品还是去聊天？选一个就出发吧！","sponsor":"这里记录了大家对小站的支持。谢谢每一位帮小站走到今天的朋友！","commissions":"这里是约稿专区。想找画师画画，先点开看看各位画师的约稿说明吧。","commission":"这里是画师的约稿详情。联系画师之前，先看看约稿要求是否合适吧。"};
  const path=location.pathname.replace(/\/+$/,'')||'/';
  const routes={'/':'home','/index.html':'home','/RecWorks.html':'works','/art':'art','/fanwork':'fanwork','/guestbook':'guestbook','/chat':'chat','/devs.html':'devs','/checkin':'checkin','/ew.html':'weekly','/nav':'nav','/nav.html':'nav','/sponsor.html':'sponsor','/commissions':'commissions'};
  const detail=path.match(/^\/(works|u|art|fanwork|commissions)\/\d+$/);
  const page=detail?({works:'work',u:'profile',art:'painting',fanwork:'fan',commissions:'commission'})[detail[1]]:routes[path];
  const guideKey=(page==='profile'?'fox.profile.2.':'fox.guide.1.')+(detail?path:page);
  const guideTitle=$('.guide-title'),listen=$('.listen-guide');
  let reading=null,rev='',guideJob=null,audioJob=null;
  async function personal(data,job,ms){
    const timeout=setTimeout(()=>job.abort(),ms);
    try{
      const result=await fetch('/api/fox/profile/'+path.split('/').pop(),{method:'POST',cache:'no-store',redirect:'error',
        signal:job.signal,headers:{'Content-Type':'application/json','X-Fox-Chat':'1'},body:JSON.stringify(data)});
      if(!result.ok)throw Error(String(result.status));
      return await (data.voice?result.blob():result.json());
    }finally{clearTimeout(timeout)}
  }
  async function explain(){
    const job=guideJob=new AbortController();
    rev='';listen.hidden=true;
    speechUntil=performance.now()+23500;
    $('.note span').textContent='让我看看这位群友在小站分享了什么…';
    try{
      const intro=await personal({},job,21000);
      if(guideJob!==job)return;
      rev=intro.rev;listen.hidden=silent;try{sessionStorage.setItem(guideKey,'1')}catch{}
      $('.note span').textContent=intro.text;
    }catch{
      if(guideJob!==job)return;
      const role=document.querySelector('.name .role')?.textContent||'群友';
      const work=document.querySelector('#p-rec .work h3')?.textContent;
      $('.note span').textContent='这是'+guideTitle.textContent+'的主页，站内身份是'+role+'。'+(work?'推荐过《'+work.slice(0,30)+'》。':'');
    }
    speechUntil=performance.now()+22000;layoutNote();schedule();
  }
  function stopGuide(){
    audioJob?.abort();audioJob=null;
    if(reading){reading.pause();if(reading.src.startsWith('blob:'))URL.revokeObjectURL(reading.src);reading=null}
    listen.textContent='▷ 听讲解';
  }
  function clearGuide(){guideJob?.abort();guideJob=null;
    stopGuide();note.classList.remove('intro');
  }
  function showGuide(manual=false){
    if(!page||preview||stage||folded||drag||host.hidden||document.hidden||host.hasAttribute('talking'))return;
    if(!manual){
      if(!note.hidden||mode!=='normal'||read('fox.guide.off'))return;
      try{if(sessionStorage.getItem(guideKey))return}catch{}
    }
    hush();
    const title=detail?document.querySelector('#work-title span,.name h1,main h1,h1')?.textContent.trim():'';
    guideTitle.textContent=title?(title.length>22?title.slice(0,22)+'…':title):'雾雪带你逛';
    $('.note span').textContent=summaries[page];
    listen.hidden=silent;
    note.classList.add('intro');note.hidden=false;
    speechUntil=performance.now()+9200;if(page==='profile')explain();
    layoutNote();schedule();
    if(page!=='profile')try{sessionStorage.setItem(guideKey,'1')}catch{}
  }
  $('.skip-guide').onclick=hush;
  $('.disable-guide').onclick=()=>{
    try{localStorage.setItem('fox.guide.off','1')}catch{}
    hush();
  };
  listen.onclick=async()=>{
    if(reading){stopGuide();speechUntil=performance.now()+4000;return}
    if(silent||!page||(page==='profile'&&!rev))return;
    chatPanel?.stopVoice();
    const a=reading=new Audio();
    listen.textContent='Ⅱ 停止';speechUntil=performance.now()+25000;
    const done=()=>{if(reading===a){stopGuide();speechUntil=performance.now()+3000}};
    a.onended=done;
    try{
        if(page==='profile'){
          listen.textContent='合成中 · 取消';
          speechUntil=performance.now()+45000;
          const clip=await personal({voice:voice.id,rev},audioJob=new AbortController(),32000);
          if(a!==reading)return;
          a.src=URL.createObjectURL(clip);listen.textContent='Ⅱ 停止';
        }else a.src='/static/audio/guide-v1/'+page+'-'+voice.id+'.mp3';
        await a.play();
      if(reading===a){began=performance.now();schedule()}
    }catch(e){if(reading===a){done();if(e.message==='409')explain();else listen.textContent='重新播放'}}
  };
  root.addEventListener('click',e=>{
    if(e.target.closest('.guide-again')){
      chatPanel?.closeChat();showGuide(true);
    }else if(e.target.closest('.guide-enable')){
      try{localStorage.removeItem('fox.guide.off')}catch{}
      e.target.hidden=true;
    }else if(e.target.closest('.fox-talk')){
      if(note.classList.contains('intro'))hush();
      $('.guide-enable').hidden=!page||!read('fox.guide.off');
      $('.guide-again').hidden=!page;
    }
  });
  window.addEventListener('pagehide',stopGuide);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stopGuide()});


  function hush(){clearGuide();stopTouch();note.hidden=true;mark.textContent='';speechUntil=0}
  function speak(k){clearGuide();
    const lines=sayList[k],n=counts[k]||0;counts[k]=n+1;
    $('.note span').textContent=lines[n%lines.length];note.hidden=false;layoutNote();
    speechUntil=performance.now()+2850
  }
  function set(name,zone='',talk=true,auto=false){
    const t=performance.now();mode=name;part=zone;began=t;idle=auto;
    lastTouch=t;deadline=name==='sleep'?Infinity:t+4300;
    if(zone&&(name==='happy'||name==='shy'))blinkAt=Math.max(blinkAt,t+2000);
    host.dataset.mood=name;host.dataset.hit=zone;
    mark.textContent=({happy:'♥',shy:'♡',sleep:'z Z',angry:'',normal:''})[name];
    if(name==='angry'){
      mark.innerHTML='<svg aria-hidden="true" viewBox="0 0 40 40" width="1.18em" height="1.18em" style="display:block;filter:drop-shadow(0 2px 1px #fff)"><g stroke="#ee5268" fill="none" stroke-linecap="round" stroke-width="4.2"><path d="M4 15 Q15 16 15 4 M25 4 Q25 16 36 15 M36 25 Q25 24 25 36 M15 36 Q15 24 4 25"/></g></svg>';
    }
    if(talk){const k=zone||name;speak(k);playTouch(k,(counts[k]-1)%sayList[k].length)}else note.hidden=true;
    host.dispatchEvent(new CustomEvent('foxmood',{detail:name}));
    schedule()
  }
  // A short downstroke, a real closed interval, then a softer reopening.
  function blinkAtAge(ms){
    const smooth=x=>x*x*(3-2*x);
    if(ms<0||ms>=292)return 0;
    if(ms<96)return smooth(ms/96);
    if(ms<=134)return 1;
    const q=(ms-134)/158;
    return 1-smooth(q+.18*q*(1-q))
  }
  function frame(t){
    const dt=Math.max(1,Math.min(70,t-prev));prev=t;
    if(!note.hidden&&t>=speechUntil){clearGuide();note.hidden=true}
    if(!quiet&&mode==='normal'&&t-lastTouch>duration)set('sleep','',false,true);
    if(mode!=='normal'&&t>deadline)set('normal','',false);
    const s=t*.001,a=Math.max(0,(t-began)*.001),r=quiet?1:clamp(a*4);
    for(const k of Object.keys(weights)){
      const to=k===mode?r:0;
      weights[k]+= (to-weights[k])*(quiet?1:1-Math.exp(-dt/(k==='sleep'?155:60)))
    }
    const {sleep:sl,happy,shy,angry}=weights;
    // A greeting is a quick smile, not a four-second eyes-closed hold.
    // Explicit expression previews and sleep keep their own durations.
    const hold=part?clamp((1.12-a)/.24):1;
    const targetLid=mode==='happy'?r*hold:0;
    smileLid+=(targetLid-smileLid)*(quiet?1:1-Math.exp(-dt/60));
    const damp=1-Math.exp(-dt*.009);
    gx+=((1-sl)*tx-gx)*damp;gy+=((1-sl)*ty-gy)*damp;
    if(t-blinkAt>=292)blinkAt=t+2750+Math.random()*3150;
    const blink=blinkAtAge(t-blinkAt);
    const t0=quiet?0:s;
    const tap=quiet||mode==='normal'||mode==='sleep'?0:Math.exp(-a*2.3)*sin(a*13);
    const wave=quiet||mode==='normal'||mode==='sleep'?0:sin(a*16)*Math.exp(-a*1.3);
    const ear=quiet||mode==='normal'||mode==='sleep'?0:sin(a*22)*Math.exp(-a*2.6);
    const wind=sin(t0*1.95)*.5+sin(t0*3.63)*.16;
    const fluster=quiet?0:angry* Math.sin(10.8*a)*Math.exp(-1.65*a);
    const flick=quiet?0:angry*Math.sin(9.2*a)*clamp(1-a/1.55);
    let v={
      gx:quiet?0:gx,gy:quiet?0:gy,
      tilt:(quiet?0:.023*sin(s*1.37)+.061*gx+.032*tap)+.105*shy-.083*angry+.075*fluster+.106*sl,
      wind:wind+.38*tap,breath:sin(t0*(sl?1.67:2.1))*(1+.24*sl),
      wag:quiet?0:(.45*sin(s*2.25)+.11*sin(s*3.4))*(1-.72*sl)+wave*.14+flick*1.04+.35*happy*sin(s*5.6),
      earL:sl*.68+shy*.23+angry*.64+.32*fluster+(quiet?0:.1*sin(s*2.2)+.34*Math.pow(Math.max(0,sin(s*1.84)),22)+ear*(part==='head'?1.26:.46)),
      earR:sl*.67+shy*.18+angry*.43-.28*fluster+(quiet?0:.09*sin(s*2.5)+.39*Math.pow(Math.max(0,sin(s*1.63+.69)),24)+ear*(part==='head'?-.8:.41)),
      wave:wave*(part==='hand'||mode==='happy'?1:.11),
      bounce:fluster*8+tap*(part==='head'?-18:24),happy,angry,shy,sleep:sl,
      lid:Math.max(quiet?0:blink,sl,smileLid,shy*clamp((1.32-a)*7)),
      talk:!quiet&&!note.hidden&&mode!=='sleep'&&a<1.72 ? .15+.75*Math.abs(sin(a*12)):0
    };
    rig.draw(v);frameCount++;
    if(!quiet&&mode==='angry')mark.style.transform='rotate('+(12+fluster*20)+'deg) scale('+(1+.32*fluster+.06*sin(7*a))+')';
    else if(!quiet&&mode==='sleep')mark.style.transform='translateY('+(4*sin(s*2))+'px)';else mark.style.transform=''
  }
  function run(t){
    raf=0;if(document.hidden||folded||host.hidden||suspend)return;
    const closing=t>=blinkAt-35&&t<blinkAt+325;
    const reacting=t-began<440||(mode==='shy'||mode==='happy'&&part)&&t-began<1420;
    if(t-prev>=(quiet?160:closing||reacting?12:stage?23:32))frame(t);
    if(!raf&&(!quiet||!note.hidden||(mode!=='normal'&&mode!=='sleep')))raf=requestAnimationFrame(run)
  }
  function schedule(){prev=-100;if(!raf)raf=requestAnimationFrame(run)}
  let chatPanel;
  function toggle(value,fromUser){
    if(value)chatPanel?.closeChat();
    folded=value;host.toggleAttribute('folded',folded);
    for(const el of [canvas,ctrl,sound,figure,$('.base'),$('.adjust')])el.hidden=folded;
    mini.hidden=!folded;hush();reset();schedule();
    if(fromUser){
      if(!preview)try{localStorage.setItem(key,folded?'1':'0')}catch{}
      (value?mini:figure).focus({preventScroll:true});
      if(!value)set('happy','wake')
    }
  }
  function reset(){
    drag=null;host.style.left=host.style.top=host.style.bottom=host.style.right='';
    host.style.setProperty('--magnify',stage||folded?1:scale);later();
    layoutNote();chatPanel?.dock()
  }
  function follow(x,y,type='mouse'){
    if(drag||folded||quiet||suspend)return;
    if(idle)set('normal','wake',false);lastTouch=performance.now();
    if(mode==='sleep'||type==='touch')return;
    const r=host.getBoundingClientRect();
    tx=clamp((x-r.left-.5*r.width)/Math.max(155,r.width*.87),-1,1);
    ty=clamp((y-r.top-.18*r.height)/Math.max(145,r.height*.47),-1,1)
  }
  function click(e){
    if(moved&&e.detail){moved=false;return}
    if(mode==='sleep'){set('happy','wake');return}
    const b=host.getBoundingClientRect(),x=(e.clientX-b.left)/b.width,y=(e.clientY-b.top)/b.height;
    if(!e.detail)set('happy','hand');
    else if(y<.235)set('shy','head');
    else if(x>.66&&y<.66)set('angry','tail');
    else if(x<.38&&y<.365)set('happy','hand');
    else if(y<.37&&x>.4&&x<.61)set('shy','flower');
    else set('happy','body')
  }
  figure.onpointerdown=e=>{
    if(e.button!==0||!e.isPrimary)return;
    e.preventDefault();moved=false;const b=host.getBoundingClientRect();
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,b};figure.setPointerCapture(e.pointerId)
  };
  figure.onpointermove=e=>{
    if(!drag||e.pointerId!==drag.id)return;
    const x=e.clientX-drag.x,y=e.clientY-drag.y,b=drag.b;
    if(Math.hypot(x,y)<7&&!moved)return;
    moved=true;hush();
    const dx=clamp(b.x+x,0,innerWidth-b.width),dy=clamp(b.y+y,8,innerHeight-b.height-6);
    const cur=host.getBoundingClientRect();
    host.style.left=(host.offsetLeft+dx-cur.left)+'px';host.style.top=(host.offsetTop+dy-cur.top)+'px';
    host.style.bottom=host.style.right='auto';chatPanel?.dock()
  };
  figure.onlostpointercapture=()=>{drag=null;later()};
  $('.adjust').onclick=()=>{
    scale=scale===1?1.15:scale===1.15 ? .75 : 1;
    if(!preview)try{localStorage.setItem(zoomKey,String(scale))}catch{}
    stopTouch();reset();speak('normal');$('.note span').textContent='立绘大小 · '+Math.round(scale*100)+'%';layoutNote();schedule()
  };
  figure.onclick=click;ctrl.onclick=()=>toggle(true,true);mini.onclick=()=>toggle(false,true);
  window.addEventListener('pointermove',e=>follow(e.clientX,e.clientY,e.pointerType),{passive:true});
  document.addEventListener('pointerleave',()=>{tx=ty=0});
  function motion(){quiet=reduced.matches||manualPause||(!preview&&(read('qiu.hero.still')||!!document.querySelector('.hero.still')));schedule()}
  function avoid(){
    host.hidden=!stage&&!!document.querySelector('dialog[open],:fullscreen,textarea:focus,input:focus:not([type=range]),select:focus,[contenteditable=true]:focus');
    chatPanel?.dock();schedule()
  }
  reduced.addEventListener('change',motion);document.addEventListener('visibilitychange',schedule);
  document.addEventListener('focusin',avoid);document.addEventListener('focusout',()=>setTimeout(avoid,0));
  document.addEventListener('fullscreenchange',avoid);
  document.querySelectorAll('dialog').forEach(d=>new MutationObserver(avoid).observe(d,{attributes:true,attributeFilter:['open']}));
  document.addEventListener('keydown',e=>{if(e.key==='Escape')hush()});
  window.addEventListener('resize',reset);
  if(!preview){
    const faceIcon=document.createElement('canvas');
    faceIcon.width=faceIcon.height=192;
    const side=asset.width*0.47;
    faceIcon.getContext('2d').drawImage(asset,(asset.width-side)/2,0,side,side,0,0,192,192);
    chatPanel=attachFoxChat(root,faceIcon.toDataURL('image/png'),m=>{const face=({angry:'angry',sad:'shy',shy:'shy',calm:'normal'})[m]||'happy';set(face,face==='happy'?'hand':face==='angry'?'tail':'',false)},stopTouch,voice);
    observe(document);
    const hero=document.querySelector('.hero');
    if(hero)new MutationObserver(motion).observe(hero,{attributes:true,attributeFilter:['class']});
    host.toggleAttribute('chat',!!document.querySelector('.room #sendBtn'));
    addEventListener('storage',e=>{if(e.key===key)toggle(read(key),false);if(e.key==='qiu.hero.still')motion()})
  }
  toggle(!preview&&read(key),false);motion();avoid();set('normal','',false);
    if(!preview&&page==='profile'){
    const heading=document.querySelector('.name h1');
    if(heading&&!document.getElementById('fox-profile-guide')){
      const replay=document.createElement('button');
      replay.type='button';replay.id='fox-profile-guide';
      replay.style.cssText='display:inline-flex;gap:5px;align-items:center;background:#f3f7ff;border:1px solid #cddfff;color:#165fb7;padding:5px 10px;border-radius:16px;font-family:inherit;line-height:1.4;cursor:pointer;white-space:nowrap';
      replay.style.fontSize='13px';replay.style.fontWeight='600';
      replay.innerHTML='<svg aria-hidden="true" width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M2 9v2m4-6v10m4-13v16m4-12v8m4-6v4"/></svg>雾雪讲解';
      heading.parentElement.style.flexWrap='wrap';
      heading.parentElement.append(replay);
      replay.onclick=()=>{
        chatPanel?.closeChat();
        if(folded)toggle(false,false);
        avoid();showGuide(true);
      };
    }
  }
  if(!preview&&page){
    const welcome=()=>setTimeout(()=>showGuide(),850);
    if(document.hidden){
      const activate=()=>{if(!document.hidden){document.removeEventListener('visibilitychange',activate);welcome()}};
      document.addEventListener('visibilitychange',activate);
    }else welcome();
  }

  return {
    express:name=>{if(names.includes(name))set(name)},follow,reset,observe,
    setStage(value){stage=value;host.toggleAttribute('stage',stage);scale=1;toggle(false,false);set('normal','',false);avoid()},
    pause(value){manualPause=value;motion()},zoom(value){scale=value;reset()},
    get frames(){return frameCount}
  }
}

if(window.top!==window.self||document.querySelector('qiu-fox'))return;
const host=document.createElement('qiu-fox');
document.body.append(host);
mountFox(host,'/static/img/qiu-fox-v2.webp').catch(e=>{host.remove();console.error(e)});
})();