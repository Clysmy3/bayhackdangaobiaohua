import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';

const $=id=>document.getElementById(id);
const unpack=(s,type=Float32Array)=>new type(Uint8Array.from(atob(s),ch=>ch.charCodeAt(0)).buffer);
const mm=s=>Float32Array.from(unpack(s,Int16Array),v=>v*.01);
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
    controls.minPolarAngle=.00001;controls.maxPolarAngle=1.58;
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
    const sleeve=group(tool,0,0,97);
    sleeve.rotation.y=data.pitch*rad;
    box(sleeve,46,32,58,dust,0,0,25);
    box(sleeve,46,40,6,wine,0,0,57);
    cylinder(sleeve,11,15,metal,66);
    cylinder(sleeve,7.5,12,wine,75);
    cylinder(tool,11.9,66,white,64);
    for(const [z,h,r,m] of [[33,4,12.8,brass],[39,9,13.5,wine],[44,1,13.2,brass],[77,12,13.3,dust],[84,3,13.1,brass]]){
        cylinder(tool,r,h,m,z);
    }
    for(let j=0;j<4;j++){
        const a=j*Math.PI/2;
        tube(tool,[46,58,70].map(z=>[11.9*Math.cos(a),11.9*Math.sin(a),z]),.72,dust);
    }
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
    const noz=data.nozzle,teeth=noz[0].length;
    put(tool,loft(noz.length,teeth,new Float32Array(noz.flat(2))),metal);
    const slit=new T.BufferGeometry();
    slit.setAttribute('position',new T.Float32BufferAttribute([[0,0,.55],...noz[0]].flat(),3));
    const face=[];for(let i=0;i<teeth;i++)face.push(0,1+i,1+(i+1)%teeth);
    slit.setIndex(face);slit.computeVertexNormals();put(tool,slit,rose);
    for(const side of [0,Math.PI]){
        for(const [off,m,r] of [[-1.57,brass,.41],[-1.71,dust,.31]]){
            const a=side+off;
            tube(tool,[[7.7,9],[11.35,28],[11.9,33]].map(([w,z])=>[w*Math.cos(a),w*Math.sin(a),z]),r,m);
        }
    }
    const cake=group(scene,x0,0),flower=group(cake,0,0,top);
    cylinder(cake,94,8,wine,4);
    cylinder(cake,100,10,white,12);
    cylinder(cake,100.25,1.3,brass,14);
    put(cake,new T.TorusGeometry(87,.5,8,120),brass,0,0,17);
    lathe(cake,[[0,17],[72,17],[74,18],[75,20],[75,73],[74.8,75],[74.2,76.2],[73,76.75],[71,77],[0,77]],icing,144);
    for(let j=0;j<8;j++)put(cake,new T.TorusGeometry(74.68,.47,8,124),icing,0,0,23+j*6.3);
    for(let j=0;j<70;j++){
        const g=group(cake);g.rotation.z=j*Math.PI/35;
        const bob=put(g,new T.SphereGeometry(1,14,9),peach,75.5,0,20);bob.scale.set(2.9,4.8,3.3);
        if(j%5===0)put(g,new T.SphereGeometry(1.1,12,8),brass,75.5,0,24);
    }
    const motifs=data.motifs.map((arr,j)=>{
        const [formed,raw,pad]=arr.map(mm),n=data.sides,len=formed.length/(n*3);
        const g=loft(len,n,formed.slice());
        const o=put(flower,g,rose);o.frustumCulled=false;
        return {o,g,n,len,formed,raw,pad};
    });
    const smooth=x=>{const v=clamp(x,0,1);return v*v*(3-2*v)};
    const surface=put(scene,new T.PlaneGeometry(1120,1280),material(0xeadac6,.72),240,0,-.2);
    surface.castShadow=false;
    const pump=group(scene,207,305);pump.rotation.z=-.25;
    box(pump,138,225,45,wine,0,0,23);box(pump,135,214,21,ivory,0,0,43);
    for(const x of [-37,37])cylinder(pump,5,258,metal,174,x);
    const piston=cylinder(pump,8,102,metal,239);cylinder(pump,26,115,peach,147);
    box(pump,106,72,47,wine,0,0,301);box(pump,101,58,12,brass,0,0,201);
    cylinder(pump,14,14,dust,59,-33,-69);
    tube(pump,[[16,0,108],[36,0,108],[57,0,108]],7,metal);
    const hoseMat=material(0xe5a490,.51);
    let hose;
    // For a top view, draw the projected outline instead of hiding the
    // working area behind the elbow. In 3-D views, show the solid rig again.
    const planView=group(scene);
    const dieXY=new T.LineLoop(new T.BufferGeometry().setFromPoints(
        noz[0].map(()=>new T.Vector3())),
        new T.LineBasicMaterial({color:0x296f65,depthTest:false,transparent:true,opacity:.95}));
    dieXY.renderOrder=4;planView.add(dieXY);
    const routeMat=new T.LineDashedMaterial({color:0x356d62,dashSize:2,gapSize:1.5,transparent:true,depthTest:false,opacity:.7});
    const routes=spans.map(e=>{
        const pts=records.slice(e.a,e.b+1).map(q=>new T.Vector3(x0+q[2],q[3],top+1));
        const line=new T.Line(new T.BufferGeometry().setFromPoints(pts),routeMat);
        line.computeLineDistances();line.renderOrder=2;planView.add(line);return line;
    });
    const feed=[];let total=0;
    for(const r of records){total+=r[8];feed.push(total*.04)}
    const pressureHead=cylinder(pump,28,21,white,219);
    let frame=554,playing=false,period='one',active=7,view=0,dirty=true,baseFrame=0,startMs=0,lastRow=-1;
    function geometry(i){
        for(const [g,m] of rig){
            g.matrix.fromArray(m,i*16).transpose();g.matrixWorldNeedsUpdate=true;
        }
        planView.visible=view===2 && frame<spans.at(-1).b+17;
        for(const [g] of rig)g.visible=view!==2;
        if(planView.visible){
            const pos=dieXY.geometry.attributes.position;
            const m=tool.matrix.elements;
            for(let k=0;k<teeth;k++){
                const [x,y,z]=noz[0][k];
                pos.setXYZ(k,m[0]*x+m[4]*y+m[8]*z+m[12],m[1]*x+m[5]*y+m[9]*z+m[13],top+1);
            }
            pos.needsUpdate=true;dieXY.frustumCulled=false;
            routes.forEach((obj,j)=>{obj.visible=j===active&&spans[j].row!==0});
        }
        if(hose){hose.geometry.dispose();scene.remove(hose);hose=null}
        if(view===3 || view===1){
            const p=rad*data.pitch;
            const a=new T.Vector3(81*Math.sin(p),0,97+81*Math.cos(p));
            const b=a.clone().add(new T.Vector3(40,18,142));
            a.applyMatrix4(tool.matrix);b.applyMatrix4(tool.matrix);
            const end=new T.Vector3(207+57*Math.cos(.25),305-57*Math.sin(.25),108);
            const guide=end.clone().add(new T.Vector3(120,0,272));
            hose=put(scene,new T.TubeGeometry(new T.CubicBezierCurve3(a,b,guide,end),40,4,10),hoseMat);
        }
        pressureHead.position.z=219-feed[i];piston.position.z=239-feed[i];
        for(const [j,p] of motifs.entries()){
            const e=spans[j],count=clamp(i-e.a+1,0,p.len);
            p.o.visible=count>=2;
            if(!p.o.visible || (p.static && i>=e.b+data.settle))continue;
            const pos=p.g.attributes.position,a=pos.array;
            a.set(p.formed);
            p.static=i>=e.b+data.settle;
            const push=5.25*(1-smooth((i-e.a-15)/13));
            if(!p.static)for(let k=0;k<count;k++){
                const age=i-e.a-k,relax=[4,5,data.settle][e.row];
                const w=Math.max(smooth(age/relax),smooth((.045-records[e.a+k][8])/.045));
                if(w===1&&(!p.pad||push===0))continue;
                for(let z=0;z<p.n*3;z++){
                    const a0=k*p.n*3+z;
                    const settled=p.formed[a0]+(p.pad?push*p.pad[a0]:0);
                    a[a0]=p.raw[a0]*(1-w)+settled*w;
                }
            }
            pos.needsUpdate=true;p.g.setDrawRange(0,(count-1)*p.n*6);p.g.computeVertexNormals();
        }
        dirty=true;
    }
    function setup(index,selected){
        const item=spans[selected];
        const s=records[item.a],q=records[item.b];
        const x=(s[2]+q[2])*.5,y=(s[3]+q[3])*.5;
        const shellAngle=Math.atan2(y,x)/rad;
        const close=[
            [24,30,92,x,y,12],
            [shellAngle-23,35,103,x,y,13],
            [-74,28,126,0,0,18]
        ][item.row];
        return [close,[-67,22,515,-22,0,92],[0,89.999,332,0,0,0],[-51,23,1080,-216,42,108]][index];
    }
    let framed=-1;
    function setCamera(index){
        view=index;
        $('flag').textContent=view===2?'俯视投影 · 滚动缩放':'拖动换角度 · 滚动缩放';
        controls.enableRotate=view!==2;
        framed=active;mark('views',view);
        const [a,h,width,x,y,z]=setup(view,active);
        const dist=width/(2*Math.tan(cam.fov*rad/2)*clamp(cam.aspect,.92,1.74));
        const target=new T.Vector3(x0+x,y,z+top);
        controls.target.copy(target);
        cam.position.set(Math.cos(rad*a)*Math.cos(h*rad),Math.sin(rad*a)*Math.cos(h*rad),Math.sin(h*rad)).multiplyScalar(dist).add(target);
        controls.update();
        const radius=[104,310,122,620][view];
        Object.assign(sun.shadow.camera,{left:-radius,right:radius,bottom:-radius,top:radius});
        sun.shadow.camera.updateProjectionMatrix();
        geometry(frame);
    }
    controls.addEventListener('change',()=>{dirty=true});
    function windowFor(id){
        const e=spans[id];
        return [e.a-(id===0?21:10),e.b+(id===spans.length-1?16:10)];
    }
    function action(i,e){
        if(i<e.a){
            if(i<40)return ['从高处接近','底托不动。机械臂从蛋糕外侧接近，挤压保持为零，双色线标明花嘴的朝向。',0];
            return ['停压落嘴',['对准落点，保持花嘴竖直。先靠近表面，再开始挤。',e.k===1?'手腕前倾，让花嘴朝后，留出花头展开的空间。':'对准上一枚的细尾，先把花嘴压低，准备搭接。','落在外圈起点。等花嘴到位后再挤，底托保持静止。'][e.row],0];
        }
        if(i>=e.b){
            if(e.id===10&&i>e.b+35)return ['三种手法已完成','同一只开星嘴留下五颗星花、五枚相接的贝壳和一朵旋花。选择任意一种手法重新练习。',3];
            return ['停压离嘴',e.row===1?'挤压已归零。抬高、移到下一处，再压低。检查两枚之间有没有拖出长丝。':'保持停压，向上提嘴。对照挤压曲线，分辨带料提腕和离开时的空移。',3];
        }
        const u=(i-e.a)/(e.b-e.a);
        if(e.row===0){
            if(u<.21)return ['定点起挤','保持花嘴垂直，水平坐标不变，让奶油沿六个齿口向外展开。',0];
            if(u<.61)return ['蓄料提腕','底部逐渐饱满。定住水平位置，手腕缓缓抬起，保留放射状的棱纹。',1];
            return ['松压收尖','慢慢放松挤压，保持花嘴垂直。让六道棱收拢成一个短尖。',2];
        }
        if(e.row===1){
            if(u<.18)return ['斜嘴起挤','先挤、少移动。让奶油在落点铺开，手腕同时微微抬起。',0];
            if(u<.41)return ['抬起花嘴，堆出鼓头','起挤后抬高花嘴，让花头变厚。倾角从 34° 收到约 25°，水平只走很短一段。',1];
            return ['压低花嘴，带出细尾','花嘴越过最高点，边压低边往前带。逐渐放松挤压，把鼓头拉成细尾。',2];
        }
        if(u<.09)return ['外圈起挤','从半径约 20 毫米处开始，低位蓄料。先铺稳底部，再绕圈。',0];
        if(u<.87)return ['向内绕，边绕边提','花嘴中心围绕蛋糕转，双色标记只跟着手腕转一小段。两种角度可以分别看。',1];
        return ['中心收尖','缩小半径，放松挤压。继续向上提嘴，把旋花的最后一圈收成尖。',2];
    }
    function chart(){
        const [a,b]=windowFor(active),c=$('plots'),w=c.clientWidth,h=c.clientHeight,ratio=Math.min(2,devicePixelRatio);
        if(c.width!==Math.round(w*ratio)||c.height!==Math.round(h*ratio)){c.width=Math.round(w*ratio);c.height=Math.round(h*ratio)}
        const ctx=c.getContext('2d');ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,w,h);
        const x=f=>5+(w-10)*(f-a)/(b-a);
        const e=spans[active];
        const clamped=clamp(frame,a,b);
        const levels=[4,5,8],cols=['#a33355','#437d71','#b37338'];
        const v=levels.map(k=>records.slice(a,b+1).map(q=>q[k]));
        const vals=v.map((vs,j)=>{
            const bottom=0,high=j===0?Math.max(13,Math.max(...vs)):j===1?(e.row===2?6:40):1;
            return vs.map((n,i)=>[x(a+i),h/3*(j+1)-9-(n-bottom)/(high-bottom)*(h/3-20)]);
        });
        for(let j=0;j<3;j++){
            const y0=h/3*(j+1)-9;
            ctx.strokeStyle='#e4dbd5';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(5,y0);ctx.lineTo(w-5,y0);ctx.stroke();
            ctx.fillStyle='#f9eee97a';ctx.fillRect(x(e.a),y0-h/3+18,x(e.b)-x(e.a),h/3-18);
            ctx.beginPath();vals[j].forEach(([x,y])=>ctx.lineTo(x,y));
            ctx.lineWidth=2;ctx.strokeStyle=cols[j];ctx.stroke();
        }
        if(frame<a || frame>b)return;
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
        show(begin?windowFor(id)[0]:Math.round(e.a+(e.b-e.a)*[.52,.38,.68][e.row]),true);
    }
    function show(i,manual=false){
        if(manual)play(false);
        frame=clamp(Math.round(i),0,END);
        const [id,,,,h,open,,roll,p]=records[frame];
        if(period!=='one' || frame<windowFor(active)[0] || frame>windowFor(active)[1])active=id;
        const e=spans[active];
        if(lastRow!==e.row){
            $('pick').replaceChildren();
            const label=document.createElement('span');
            label.textContent=['星花','贝壳','中心'][e.row];$('pick').append(label);
            for(const item of spans.filter(m=>m.row===e.row)){
                const b=document.createElement('button');
                b.textContent=item.k;
                b.setAttribute('aria-label',e.name+'第'+item.k+'个');
                b.onclick=()=>{period='one';pick(item.id)};
                $('pick').append(b);
            }
            const tip=document.createElement('span');tip.id='modeHint';
            tip.textContent=['垂直挤提','斜挤压尾','外圈向内'][e.row];$('pick').append(tip);
            lastRow=e.row;
        }
        mark('rows',e.row);mark('pick',e.k-1);
        const [title,hint,segment]=action(frame,e);
        mark('step',segment);
        set('phase',title);set('hint',hint);
        const label=e.row===2?'旋花':e.name+' '+e.k+' / '+e.n;
        const done=frame>spans.at(-1).b+35;
        const info=done?'三种花形已完成':label+'　·　'+(p>.0001?'出料':'停压');
        set('status',info+(view===2&&!done?'　·　投影':''));
        $('led').classList.toggle('on',p>.0001);
        set('charttitle',label+' 的动作');
        set('height',h.toFixed(1)+' mm');set('opening',open.toFixed(1)+'°');
        set('pressure',Math.round(100*p)+'%');
        const current=records[clamp(frame,e.a,e.b)];
        const travel=e.row===2?current[6]-records[e.a][6]:
            e.row===1?(current[6]-records[e.a][6])*55*rad:0;
        set('travelLabel',['水平位移','前移弧长','绕中心'][e.row]);
        set('travel',travel.toFixed(1)+(e.row===2?'°':' mm'));
        set('roll',roll.toFixed(1)+'°');
        if(view===0&&framed!==active)setCamera(0);
        const m=tool.matrix.elements;
        geometry(frame);
        let gap=Infinity;
        for(const ring of noz)for(const [u,v,w] of ring)
            gap=Math.min(gap,m[2]*u+m[6]*v+m[10]*w+m[14]-top);
        set('gap',gap.toFixed(2)+' mm');
        $('scrub').value=frame;
        set('clock',(frame/fps).toFixed(2)+' / '+((END+1)/fps).toFixed(2)+' s');
        $('prev').disabled=frame===0;$('next').disabled=frame===END;
        $('cycle').setAttribute('aria-pressed',String(period==='one'));
        chart();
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
    $('all').onclick=()=>{period='all';setCamera(3);show(0);$('rate').value='1';play(true)};
    $('cycle').onclick=()=>{
        if(period==='one'){period='all';show(frame);if(playing)play(true)}
        else{period='one';pick(active,true);play(true)}
    };
    $('rate').onchange=()=>{if(playing)play(true)};
    buttons('views',index=>{setCamera(index);show(frame)});
    $('finish').onclick=()=>{period='all';show(END,true);setCamera(2);show(END)};
    buttons('rows',i=>{period='one';pick(spans.find(x=>x.row===i).id);if(view!==2)setCamera(0)});
    buttons('step',k=>{
        period='one';
        const e=spans[active];
        show([e.a-3,Math.round(e.a+(e.b-e.a)*[.52,.38,.68][e.row]),Math.round(e.a+(e.b-e.a)*[.81,.80,.95][e.row]),e.b+7][k],true);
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
    $('loading').innerHTML='当前浏览器无法打开三维视图，请使用支持 WebGL 2 的新版浏览器。<br><a href="演示/一嘴三花-标准版.mp4">直接观看影片</a>';
});
