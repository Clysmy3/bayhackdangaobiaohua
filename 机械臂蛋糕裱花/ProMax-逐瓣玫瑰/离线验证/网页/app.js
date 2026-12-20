import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';

const $=id=>document.getElementById(id);
const unpack=(s,type=Float32Array)=>new type(Uint8Array.from(atob(s),ch=>ch.charCodeAt(0)).buffer);
const mm=s=>Float32Array.from(unpack(s,Int16Array),v=>v/1000);
const clamp=(n,a,b)=>Math.min(b,Math.max(a,n));
const rad=Math.PI/180;
const pad=n=>String(n).padStart(2,'0');
const set=(id,value)=>{if($(id).textContent!==value)$(id).textContent=value};
const mark=(id,idx)=>Array.from($(id).querySelectorAll('button')).forEach((b,i)=>{
    if(b.getAttribute('aria-pressed')!==String(i===idx))b.setAttribute('aria-pressed',String(i===idx))
});
const buttons=(id,cb)=>Array.from($(id).querySelectorAll('button')).forEach((b,i)=>b.addEventListener('click',()=>cb(i)));

async function start(){
    const compressed=new Blob([unpack($('payload').textContent,Uint8Array)]);
    const data=await new Response(compressed.stream().pipeThrough(new DecompressionStream('gzip'))).json();
    $('payload').remove();
    const {steps,spans,fps,top,x0,indicators:records}=data;
    const END=records.length-1;
    const scene=new T.Scene(),cam=new T.PerspectiveCamera(33,1,.45,3300);
    cam.up.set(0,0,1);
    const renderer=new T.WebGLRenderer({canvas:$('scene'),alpha:true,antialias:true,preserveDrawingBuffer:true});
    renderer.setPixelRatio(Math.min(devicePixelRatio,2));
    renderer.shadowMap.enabled=true;
    renderer.shadowMap.type=T.PCFSoftShadowMap;
    renderer.toneMapping=T.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1.02;
    const pm=new T.PMREMGenerator(renderer), room=new RoomEnvironment();
    scene.environment=pm.fromScene(room,.045).texture;
    room.dispose();pm.dispose();
    scene.environmentIntensity=.62;
    const controls=new OrbitControls(cam,renderer.domElement);
    controls.enablePan=false;
    controls.minDistance=68;controls.maxDistance=1730;
    controls.minPolarAngle=.015;controls.maxPolarAngle=1.58;
    controls.zoomSpeed=.77;
    const sun=new T.DirectionalLight(0xffeddc,2.1);
    sun.position.set(x0+160,-105,300);sun.castShadow=true;
    sun.target.position.set(x0,0,top+8);
    sun.shadow.mapSize.set(1024,1024);
    Object.assign(sun.shadow.camera,{near:2,far:900});
    sun.shadow.normalBias=.065;
    sun.shadow.bias=-.00018;sun.shadow.radius=3;
    const rim=new T.DirectionalLight(0xffe8db,1.26);
    rim.position.set(-20,70,75);
    scene.add(sun,sun.target,rim,new T.HemisphereLight(0xfff6ee,0xd9bbbf,.63));
    const group=(parent,x=0,y=0,z=0)=>{
        const g=new T.Group();g.position.set(x,y,z);parent.add(g);return g;
    };
    const material=(c,rough=.53,metal=.01)=>new T.MeshStandardMaterial({color:c,roughness:rough,metalness:metal,side:T.DoubleSide});
    const ivory=material(0xfff1de),wine=material(0x782543,.29,.08),dust=material(0xce506a,.28),
        brass=material(0xd49543,.28,.79),black=material(0x353445,.45,.13),
        metal=material(0xbebfc4,.28,.82),white=material(0xfffaf0,.28),
        icing=material(0xffe9d4,.84),rose=material(0xd65470,.56),peach=material(0xf39390,.65);
    function put(g,geo,m,x=0,y=0,z=0){
        const o=new T.Mesh(geo,m);o.position.set(x,y,z);o.castShadow=o.receiveShadow=true;g.add(o);return o;
    }
    function cylinder(g,r,h,m,z,x=0,y=0,n=72){
        const geo=new T.CylinderGeometry(r,r,h,n);geo.rotateX(Math.PI/2);return put(g,geo,m,x,y,z);
    }
    function box(g,w,h,d,m,x,y,z){return put(g,new T.BoxGeometry(w,h,d),m,x,y,z)}
    function lathe(g,rings,m,n=96){
        const geo=new T.LatheGeometry(rings.map(([r,z])=>new T.Vector2(r,z)),n);
        geo.rotateX(Math.PI/2);return put(g,geo,m);
    }
    function tube(g,points,r,m){
        const path=new T.CatmullRomCurve3(points.map(p=>new T.Vector3(...p)));
        return put(g,new T.TubeGeometry(path,28,r,18,false),m);
    }
    const rig=[];
    for(const [name,[transform,stls]] of Object.entries(data.arm)){
        const g=group(scene);g.matrixAutoUpdate=false;rig.push([g,unpack(transform)]);
        for(const [part,vertices,indices] of stls){
            const mesh=new T.BufferGeometry();
            mesh.setAttribute('position',new T.BufferAttribute(Float32Array.from(unpack(vertices,Int16Array),v=>v*.01),3));
            mesh.setIndex(new T.BufferAttribute(unpack(indices,Uint16Array),1));
            mesh.computeVertexNormals();
            const m=/motor|black|base_link/.test(part)?wine:(part.includes('green')||part.includes('badge_with_counters'))?dust:/pla/.test(part)?black:/cnc_(left|right)/.test(part)?metal:ivory;
            put(g,mesh,m);
        }
    }
    const tool=group(scene);tool.matrixAutoUpdate=false;rig.push([tool,unpack(data.tool)]);
    const sleeve=group(tool,-33,0,17);
    box(sleeve,46,32,58,dust,0,0,111);
    box(sleeve,46,40,6,wine,0,0,143);
    cylinder(sleeve,12.8,29,white,71);
    for(const [z,h,m] of [[79,5,brass],[60,9,wine],[55,3,brass],[151,10,metal],[160,7,wine]])cylinder(sleeve,13,h,m,z);
    const base=new T.Vector3(-40,0,21),axis=new T.Vector3(-.95,0,.312).normalize();
    for(const [offset,r,h,m] of [[1,11.9,3,brass],[6,12.2,8,wine],[10,12.6,1.6,brass]]){
        const c=cylinder(tool,r,h,m,0);c.position.copy(base).addScaledVector(axis,offset);
        c.quaternion.setFromUnitVectors(new T.Vector3(0,0,1),axis);
    }
    tube(tool,[[-48,0,24],[-53,0,28],[-54,0,34],[-48,0,43],[-37,0,55],[-33,0,68],[-33,0,77]],9.28,white);
    function loft(rows,n,positions){
        const geo=new T.BufferGeometry();
        geo.setAttribute('position',new T.BufferAttribute(positions,3).setUsage(T.DynamicDrawUsage));
        const indices=[];
        for(let k=1;k<rows;k++)for(let j=0;j<n;j++){
            const a=(k-1)*n+j,b=(k-1)*n+(j+1)%n;
            indices.push(a,a+n,b+n,a,b+n,b);
        }
        geo.setIndex(indices);geo.computeVertexNormals();return geo;
    }
    const noz=data.nozzle;
    put(tool,loft(noz.length,64,new Float32Array(noz.flat(2))),metal);
    const slit=new T.BufferGeometry();slit.setAttribute('position',new T.Float32BufferAttribute(noz[0].flat(),3));
    const face=[];for(let i=1;i<63;i++)face.push(0,i,i+1);
    slit.setIndex(face);slit.computeVertexNormals();put(tool,slit,wine);
    for(const j of [16,48])tube(tool,noz.slice(2).map(q=>q[j]),.24,brass);
    for(const j of [7,57])tube(tool,noz.slice(4).map(q=>q[j]),.4,dust);
    const stand=group(scene,x0,0),cake=group(stand),flower=group(cake,0,0,top);
    cylinder(stand,99,10,wine,5);cylinder(stand,96,5,white,12);
    cylinder(stand,72,6,black,16);
    cylinder(cake,93,8,white,21);
    cylinder(cake,93.35,1.1,brass,20.5);
    for(let j=0;j<72;j++){
        const g=group(cake);g.rotation.z=Math.PI*j/36;
        box(g,j%6?3:6,j===0?4:.8,.16,!j?dust:j%6?brass:wine,84,0,25);
    }
    lathe(cake,[[0,25],[57,25],[59,26],[60,28],[60,83],[59.8,85],[59.2,86],[58,86.75],[56,87],[0,87]],icing,128);
    for(let j=0;j<8;j++)put(cake,new T.TorusGeometry(59.76,.44,8,100),icing,0,0,31+j*6.1);
    for(let j=0;j<56;j++){
        const g=group(cake);g.rotation.z=j*Math.PI/28;
        const bob=put(g,new T.SphereGeometry(1,14,9),peach,60.5,0,28.3);bob.scale.set(2.9,4.8,3.3);
        if(j%4===0)put(g,new T.SphereGeometry(1.1,12,8),brass,60.5,0,32);
    }
    for(const [x,y,z,r,k] of data.beads)put(cake,new T.SphereGeometry(r,20,12),[rose,brass,peach][k],x,y,z);
    lathe(flower,data.mound,rose);
    const petals=data.petals.map((arr,j)=>{
        const [formed,raw,jet]=arr.map(mm);
        const n=20,len=formed.length/(n*3),g=loft(len,n,formed.slice());
        const colors=[];
        for(let k=0;k<len;k++)for(let h=0;h<n;h++){
            const col=new T.Color([0xbb234b,0xc72951,0xda4666,0xd7576e][spans[j].row]);
            col.lerp(new T.Color([0xfe8e9d,0xff9ea8,0xffb6b0,0xffc5ba][spans[j].row]),(1-Math.cos(h*Math.PI/10))*.5);
            colors.push(col.r,col.g,col.b);
        }
        g.setAttribute('color',new T.Float32BufferAttribute(colors,3));
        const m=material(0xffffff,.65);m.vertexColors=true;
        const o=put(flower,g,m);o.frustumCulled=false;
        return {o,g,n,len,formed,raw,jet};
    });
    const surface=put(scene,new T.PlaneGeometry(1120,1280),material(0xeadac6,.72),240,0,-.2);
    surface.castShadow=false;
    const pump=group(scene,207,305);
    box(pump,138,225,45,wine,0,0,23);box(pump,135,214,21,ivory,0,0,43);
    for(const x of [-37,37])cylinder(pump,5,258,metal,174,x);
    cylinder(pump,8,102,metal,239);cylinder(pump,26,115,peach,147);
    box(pump,106,72,47,wine,0,0,301);box(pump,101,58,12,brass,0,0,201);
    cylinder(pump,14,14,dust,59,-33,-69);
    tube(pump,[[16,0,108],[36,0,108],[57,0,108]],7,metal);
    const hoseMat=material(0xe5a490,.51);
    let hose;
    let frame=793,playing=false,period='one',active=11,view=0,dirty=true,baseFrame=0,startMs=0,lastRow=-1;
    function geometry(i){
        for(const [g,m] of rig){
            g.matrix.fromArray(m,i*16).transpose();g.matrixWorldNeedsUpdate=true;
        }
        if(hose){hose.geometry.dispose();scene.remove(hose);hose=null}
        if(view===3 || view===1){
            const a=new T.Vector3(-33,0,183).applyMatrix4(tool.matrix);
            const b=new T.Vector3(-11,18,325).applyMatrix4(tool.matrix);
            hose=put(scene,new T.TubeGeometry(new T.CubicBezierCurve3(a,b,new T.Vector3(384,305,380),new T.Vector3(264,305,108)),30,4,10),hoseMat);
        }
        cake.rotation.z=-records[i][7]*rad;
        for(const [j,p] of petals.entries()){
            const e=spans[j],count=clamp((i-e.a)*2+1,0,p.len);
            p.o.visible=count>=2;
            if(!p.o.visible || (p.static && i>=e.b+data.settle))continue;
            const pos=p.g.attributes.position,a=pos.array;
            a.set(p.formed);
            p.static=i>=e.b+data.settle;
            if(!p.static)for(let k=Math.max(0,Math.floor((i-e.a-data.settle)*2));k<count;k++){
                const age=i-e.a-k*.5,u=clamp(age/data.settle,0,1),w=u*u*(3-2*u),j=Math.max(0,1-age/2.75)**1.45;
                for(let z=0;z<p.n*3;z++){
                    const a0=k*p.n*3+z;
                    a[a0]=p.raw[a0]*(1-w)+p.formed[a0]*w+p.jet[k*3+z%3]*j;
                }
            }
            pos.needsUpdate=true;p.g.setDrawRange(0,(count-1)*p.n*6);p.g.computeVertexNormals();
        }
        dirty=true;
    }
    function setCamera(index){
        view=index;mark('views',view);
        const [a,h,width,x,y,z]=[[-82,36,102,-5,0,14],[-99,18,456,-55,0,84],
                                     [-90,85,108,-4,0,10],[-50,24,1050,-225,40,88]][view];
        const dist=width/(2*Math.tan(cam.fov*rad/2)*clamp(cam.aspect,.96,1.74));
        const target=new T.Vector3(x0+x,y,z+top);
        controls.target.copy(target);
        cam.position.set(Math.cos(rad*a)*Math.cos(h*rad),Math.sin(rad*a)*Math.cos(h*rad),Math.sin(h*rad)).multiplyScalar(dist).add(target);
        controls.update();
        const radius=[95,300,105,620][view];
        Object.assign(sun.shadow.camera,{left:-radius,right:radius,bottom:-radius,top:radius});
        sun.shadow.camera.updateProjectionMatrix();
        geometry(frame);
    }
    controls.addEventListener('change',()=>{dirty=true});
    function windowFor(id){
        const e=spans[id];
        // Include both touchdown and retraction when looping one petal.
        return [e.a-(id===0?23:10),e.b+(id===15?22:12)];
    }
    function action(i,e){
        if(i<e.a)return i<40?['准备花托','蛋糕中央已有一枚锥形花托。先把花嘴移到上方，再对准花托下降。',0]:
            ['落嘴定位','让扁口的宽端靠近花根，窄端朝上。先对准搭口，再开始挤压。',0];
        if(i>e.b){
            if(e.id===15&&i>e.b+34)return ['完成收尾','十五片花瓣已经合拢。机械臂退开，转台慢转，观察各层的接缝。',3];
            return i>e.b+7?['空程回腕','挤压保持为零。花嘴在空中回摆，等下一瓣的起点对准后才落嘴。',3]:
                ['停压离花','第二次提腕只为离开瓣尾。此时已经停止挤压，花嘴向外、向上退开。',3];
        }
        const u=(i-e.a)/(e.b-e.a);
        if(u<.16)return ['起瓣贴根',e.row?'从上一瓣旁边起手，逐步加力。贴着根部，让两瓣压住接缝。':'宽端贴近花托，窄端向内收。随着转台启动，轻轻增加挤压。',0];
        if(u>=.76)return ['落腕收压',e.row?'宽端落回瓣根。手腕轻轻往外带，先松压、后提起，留下收细的尾端。':'包住花托后再多转一点，让花心的两端相叠。慢慢松压收口。',2];
        if(!e.row)return ['绕出花心','花嘴向内倾，转台转过一整圈再多一点。留出一道窄缝，花心看起来更紧。',1];
        if(u<.54)return ['带料提腕',['','转台转动，花嘴贴着花心往上提。内层窄端稍向心收，围紧花心。','打开一点倾角，边挤边提。窄端画过弧顶，宽端把花瓣托稳。','第一次提腕时持续挤压，同时向外翻开花嘴，让薄边离开内层。'][e.row],1];
        return ['翻腕落瓣',e.k===e.n?'这是这一层的最后一瓣。花嘴往外让出空间，绕到第一瓣外侧合拢。':'越过最高点后，花嘴边转边降。转台继续向前，把花瓣的末端带到根部。',1];
    }
    function chart(){
        const [a,b]=windowFor(active),c=$('plots'),w=c.clientWidth,h=c.clientHeight,ratio=Math.min(2,devicePixelRatio);
        if(c.width!==Math.round(w*ratio)||c.height!==Math.round(h*ratio)){c.width=Math.round(w*ratio);c.height=Math.round(h*ratio)}
        const ctx=c.getContext('2d');ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,w,h);
        const x=f=>5+(w-10)*(f-a)/(b-a);
        const e=spans[active];
        const clamped=clamp(frame,a,b);
        const levels=[3,5,8],cols=['#a33355','#437d71','#b37338'];
        const v=levels.map(k=>records.slice(a,b+1).map(q=>q[k]));
        const vals=v.map((vs,j)=>{
            const bottom=j===1?-16:0,high=j===0?Math.max(13,Math.max(...vs)):j===1?40:1;
            return vs.map((n,i)=>[x(a+i),h/3*(j+1)-9-(n-bottom)/(high-bottom)*(h/3-20)]);
        });
        for(let j=0;j<3;j++){
            const y0=h/3*(j+1)-9;
            ctx.strokeStyle='#e4dbd5';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(5,y0);ctx.lineTo(w-5,y0);ctx.stroke();
            ctx.fillStyle='#f9eee97a';ctx.fillRect(x(e.a),y0-h/3+18,x(e.b)-x(e.a),h/3-18);
            ctx.beginPath();vals[j].forEach(([x,y])=>ctx.lineTo(x,y));
            ctx.lineWidth=2;ctx.strokeStyle=cols[j];ctx.stroke();
        }
        ctx.lineWidth=1.1;ctx.strokeStyle='#7c666a';ctx.setLineDash([3,3]);
        ctx.beginPath();ctx.moveTo(x(clamped),3);ctx.lineTo(x(clamped),h-6);ctx.stroke();ctx.setLineDash([]);
        vals.forEach((row,k)=>{
            ctx.fillStyle=cols[k];ctx.lineWidth=1.3;ctx.strokeStyle='white';
            ctx.beginPath();ctx.arc(...row[clamped-a],4.5,0,Math.PI*2);ctx.fill();ctx.stroke()
        });
    }
    function pick(id,begin=false){
        active=id;
        const e=spans[id];
        show(begin?windowFor(id)[0]:Math.round((e.a+e.b)/2),true);
    }
    function show(i,manual=false){
        if(manual)play(false);
        frame=clamp(Math.round(i),0,END);
        const [id,code,r,h,yaw,open,roll,ang,p]=records[frame];
        if(period!=='one' || frame<windowFor(active)[0] || frame>windowFor(active)[1])active=id;
        const e=spans[active];
        if(lastRow!==e.row){
            $('pick').replaceChildren();
            const label=document.createElement('span');
            label.textContent=e.row?'花瓣':'绕心';$('pick').append(label);
            for(const item of spans.filter(m=>m.row===e.row)){
                const b=document.createElement('button');
                b.textContent=e.row?item.k:'1';
                b.setAttribute('aria-label',e.row?e.name+'第'+item.k+'瓣':'卷花心');
                b.onclick=()=>{period='one';pick(item.id)};
                $('pick').append(b);
            }
            lastRow=e.row;
        }
        mark('rows',e.row);mark('pick',e.k-1);
        const [title,hint,segment]=action(frame,e);
        mark('step',segment);
        set('phase',title);set('hint',hint);
        const label=e.row?e.name+' '+e.k+' / '+e.n:'卷花心';
        set('status',label+'　·　'+(p>.0001?'出料':'停压'));
        $('led').classList.toggle('on',p>.0001);
        set('charttitle',label+' 的动作');
        set('height',h.toFixed(1)+' mm');set('opening',open.toFixed(1)+'°');
        set('pressure',Math.round(100*p)+'%');
        set('yaw',yaw.toFixed(1)+'°');set('roll',roll.toFixed(1)+'°');
        set('table',clamp(ang-e.angle,0,e.turn).toFixed(1)+'°');
        $('scrub').value=frame;
        set('clock',(frame/fps).toFixed(2)+' / '+((END+1)/fps).toFixed(2)+' s');
        $('prev').disabled=frame===0;$('next').disabled=frame===END;
        $('cycle').setAttribute('aria-pressed',String(period==='one'));
        geometry(frame);chart();
    }
    function play(on){
        if(on){
            if(period==='one'){
                const [a,b]=windowFor(active);if(frame>=b||frame<a)show(a);
            }else if(frame===END)show(0);
            startMs=performance.now();baseFrame=frame;
        }
        playing=on;$('play').setAttribute('aria-label',on?'暂停':'播放');
        $('play').querySelector('path').setAttribute('d',on?'M5 4h5v16H5zM14 4h5v16h-5Z':'M6 3L21 12 6 21Z');
    }
    function tick(now){
        if(playing){
            const [a,b]=period==='one'?windowFor(active):[0,END];
            const next=baseFrame+Math.max(0,Math.floor((now-startMs)*fps*Number($('rate').value)/1000));
            if(next>b&&period!=='one'){play(false);show(END)}
            else if(next!==frame)show(a+(next-a)%(b-a+1));
        }
        if(dirty){renderer.render(scene,cam);dirty=false}
        requestAnimationFrame(tick);
    }
    function nudge(n){
        if(period==='one'&&(frame+n>windowFor(active)[1]||frame+n<windowFor(active)[0]))period='all';
        show(frame+n,true);
    }
    $('prev').onclick=()=>nudge(-1);
    $('next').onclick=()=>nudge(1);
    $('reset').onclick=()=>setCamera(view);
    $('scrub').oninput=e=>{period='all';show(+e.target.value,true)};
    $('play').onclick=()=>play(!playing);
    $('all').onclick=()=>{period='all';show(0);$('rate').value='1';play(true)};
    $('cycle').onclick=()=>{
        if(period==='one'){period='all';show(frame);if(playing)play(true)}
        else{period='one';pick(active,true);play(true)}
    };
    $('rate').onchange=()=>{if(playing)play(true)};
    buttons('views',setCamera);
    buttons('rows',i=>{period='one';pick(spans.find(x=>x.row===i).id)});
    buttons('step',k=>{
        period='one';
        const e=spans[active];
        show([e.a-3,Math.floor((e.a+e.b)/2),Math.floor(.1*e.a+.9*e.b),e.b+7][k],true);
    });
    $('scrub').max=END;
    const plotSeek=e=>{
        const rect=$('plots').getBoundingClientRect(),[a,b]=windowFor(active);
        period='one';show(a+clamp((e.clientX-rect.left-5)/(rect.width-10),0,1)*(b-a),true);
    };
    $('plots').onpointerdown=e=>{$('plots').setPointerCapture(e.pointerId);plotSeek(e)};
    $('plots').onpointermove=e=>{if($('plots').hasPointerCapture(e.pointerId))plotSeek(e)};
    document.addEventListener('keydown',e=>{
        if(['INPUT','SELECT'].includes(e.target.tagName)||e.altKey||e.ctrlKey||e.metaKey)return;
        if(e.code==='Space'&&e.target.tagName!=='BUTTON'){e.preventDefault();play(!playing)}
        else if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();nudge(e.key==='ArrowLeft'?-1:1)}
    });
    document.addEventListener('visibilitychange',()=>{if(document.hidden)play(false)});
    function resize(){
        const w=$('stage').clientWidth,h=$('stage').clientHeight;
        renderer.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();
        setCamera(view);chart();
    }
    $('loading').hidden=true;
    show(frame);resize();new ResizeObserver(resize).observe($('stage'));
    requestAnimationFrame(tick);
}
start().catch(err=>{
    console.error(err);$('loading').hidden=false;
    $('loading').innerHTML='当前浏览器无法打开三维视图，请使用支持 WebGL 2 的新版浏览器。<br><a href="演示/逐瓣裱花-玫瑰.mp4">直接观看影片</a>';
});
