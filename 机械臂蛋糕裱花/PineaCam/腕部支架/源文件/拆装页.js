import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';

const $=id=>document.getElementById(id);
const pages=[
    ['保留原盖的四颗螺钉','断电并支撑腕部，核对线缆固定盖、下方筒身和边缘台阶。原机四颗沉头螺钉留在原位。','参考外径为 63 / 57 mm，盖高 15 mm。先用双孔试片检查实物螺丝。'],
    ['箭头对着夹爪','把底托放到盖顶。内圈四个观察孔对准原盖沉头螺钉，后面两处 L 形侧耳留给压臂。','正对屏幕时，左前方有唯一的深沉孔。旁边刻着 12，只放 HM3 × 12。'],
    ['从两边扣住盖沿','两片夹脚相同，旋转半圈分列两边。螺纹端朝上，勾边朝内，从略低于原盖下沿的位置推入。','夹脚向内搭住下沿约 2 mm。避开前后插头，检查机身与线束。'],
    ['左前 12，另三处 26','金色 HM3 × 12 放进左前沉孔，另外三处用 M3 × 26。托住夹脚，四处都对上牙，再对角轻拧。','夹脚自带 M3 × 0.5 内螺纹。底托与夹脚间预留 0.60 mm，请勿强拧到贴死。'],
    ['屏幕朝向夹爪','把机身竖直落进底托两端的侧挡之间。正对屏幕看，左边是按键，右边是 USB 接口。','查看正面和背面，检查玻璃、屏幕、按键与插头。软垫只压机壳。'],
    ['从两侧锁住压臂','两根压臂垫好软垫，沿机身背面插到底槽。左右各用一颗蓝色 HM3 × 6，穿过 2 mm 侧耳，拧入压臂约 4 mm。','拆相机时先托住机身，退出两侧螺丝，向上拔出压臂。底托和原盖可留在原位。']
];
const unpack=(data,Type)=>new Type(Uint8Array.from(atob(data),v=>v.charCodeAt(0)).buffer);
const clamp=v=>Math.max(0,Math.min(1,v));
const ease=x=>{const t=clamp(x);return t*t*(3-2*t)};
const phase=(p,a,b)=>ease((p-a)/(b-a));
const stock=new Set(['Motor','Plug','Cover','Stock']);
const scene=new T.Scene(),camera=new T.OrthographicCamera(-1,1,1,-1,.1,2000);
camera.up.set(0,0,1);
let renderer,controls,progress=5,running=0,expanded=false,dirty=true;
const objects=[];
let lastIndex=-1,requestId=0,lastTime=0,pausedDirection=1;

function cameraTo(direction,span,mid){
    camera.position.copy(new T.Vector3(...direction).normalize().multiplyScalar(480));
    controls.target.set(0,0,mid);
    camera.position.add(controls.target);
    camera.userData.span=span;
    camera.userData.baseSpan=span;
    camera.zoom=1;
    resize();
}
function resize(){
    const w=$('stage').clientWidth,h=$('stage').clientHeight;
    renderer.setSize(w,h,false);
    const aspect=w/h,span=camera.userData.span;
    const v=Math.max(span,span*.94/aspect)*.5;
    camera.left=-v*aspect;camera.right=v*aspect;camera.top=v;camera.bottom=-v;
    camera.updateProjectionMatrix();
    controls.update();
    paint();
}
function reset(){
    cameraTo([1,-.65,.49],expanded?251:165,expanded?38:8);
}
function show(obj,t,x,y,z){
    obj.visible=t>0;
    if(!obj.visible)return;
    obj.position.set(x,y,z);
    // 在装入路径外淡入。相机玻璃和显示屏在全亮时才写入正常深度。
    obj.material.opacity=t;
    obj.material.transparent=t<1;
    obj.material.depthWrite=t===1;
}
// 网格使用装配坐标。绕头下中心转动，旋入一个螺距对应一整圈。
// 螺杆尖端到达内牙前只平移。夹脚在就位前还要上提 0.35 mm。
function screw(obj,id,t,side,distance,engagement,reach){
    const lateral=id.startsWith('M6_');
    const axis=lateral?new T.Vector3(0,side,0):new T.Vector3(0,0,1);
    const anchor=lateral?new T.Vector3(-16,side*30.25,15.6)
        :new T.Vector3(id.endsWith('F')?18.5:-18.5,side*34,id.startsWith('M12_')?3:8);
    show(obj,t,0,distance*axis.y,distance*axis.z);
    if(!obj.visible)return;
    const angle=2*Math.PI*Math.min(reach,engagement)/.50;
    obj.quaternion.setFromAxisAngle(axis,angle);
    obj.position.add(anchor).sub(anchor.applyQuaternion(obj.quaternion));
}
function update(){
    const p=progress;
    // 拉高相机和压臂时自动为上方留空。沿用用户旋转、缩放和水平平移。
    if(!expanded){
        const lift=Math.max(phase(p,2.85,3.10)*(1-phase(p,3.36,4.0)),phase(p,3.86,4.09)*(1-phase(p,4.19,4.66)));
        const span=camera.userData.baseSpan+62*lift;
        if(Math.abs(span-camera.userData.span)>.01){
            const dz=(span-camera.userData.span)*.24;
            camera.position.z+=dz;controls.target.z+=dz;
            camera.userData.span=span;
            resize();
        }
    }
    for(const [id,obj] of objects){
        if(stock.has(id))continue;
        const name=id.split('_')[0],side=id.includes('_R')?1:-1;
        if(expanded){
            obj.quaternion.identity();
            if(id==='A')show(obj,1,0,0,24);
            else if(name==='B')show(obj,1,0,38*side,-2);
            else if(name==='M26'||name==='M12')show(obj,1,0,0,name==='M26'?72:59);
            else if(name==='C')show(obj,1,0,0,78);
            else if(name==='M6')show(obj,1,0,24*side,24);
            else if(name==='Pad')show(obj,1,0,0,57);
            else show(obj,1,0,0,49);
            continue;
        }
        const drop=.35*(1-phase(p,2.91,3));
        if(name==='A')show(obj,phase(p,0,.20),0,0,39*(1-phase(p,.08,1)));
        else if(name==='B'){
            show(obj,phase(p,1,1.14),0,38*side*(1-phase(p,1.15,2)),-drop);
        }else if(name==='M26'||name==='M12'){
            const reach=name==='M26'?17.4:8.4;
            const dz=(reach-.35)*(1-phase(p,2.37,2.91))+(41-reach+.35)*(1-phase(p,2.11,2.37));
            screw(obj,id,phase(p,2,2.12),side,dz,dz+drop,reach);
        }else if(name==='C'||name==='Pad'){
            const settling=.16*(1-phase(p,4.55,4.66));
            const dz=64.84*(1-phase(p,4.09,4.55))+settling;
            show(obj,phase(p,4,4.1),0,-side*settling,dz);
        }else if(name==='M6'){
            const d=23*(1-phase(p,4.73,4.84))+4*(1-phase(p,4.84,5));
            screw(obj,id,phase(p,4.66,4.74),side,d,d,4);
        }else show(obj,phase(p,3,3.17),0,0,47*(1-phase(p,3.1,4)));
    }
    const at=expanded?6:Math.ceil(progress);
    if(at!==lastIndex){
        lastIndex=at;
        const article=expanded?['六颗螺丝分两组','银色 26 三颗，金色 12 一颗，分别从上方拧入绿色夹脚。蓝色 6 两颗，从左右两侧拧进橙色压臂。','图中用颜色区分长度。原盖的四颗沉头螺丝保留。点下方步骤可看安装位置。']:pages[at];
        $('number').textContent=expanded?'分解视图':at===0?'安装前':('0'+at+'  /  05');
        $('title').textContent=article[0];$('copy').textContent=article[1];$('tip').textContent=article[2];
        $('mode').textContent=expanded?'分解视图':$('steps').children[at].textContent;
        [...$('steps').children].forEach((b,i)=>b.setAttribute('aria-pressed',String(at===i)));
    }
    $('slider').value=Math.round(p*100);
    $('amount').textContent=expanded?'分解':Math.round(p*20)+'%';
    $('explode').setAttribute('aria-pressed',String(expanded));
    $('explode').textContent=expanded?'返回装配':'分解视图';
    $('play').textContent=running?'暂停':expanded||progress===5?'看拆卸':pausedDirection===-1?'继续拆':'看安装';
    paint();
}
function paint(){
    dirty=true;
    if(!requestId)requestId=requestAnimationFrame(tick);
}
function tick(t){
    requestId=0;
    if(running){
        const dt=Math.min(.065,(t-lastTime)*.001);lastTime=t;
        progress=Math.min(5,Math.max(0,progress+dt*running*.33));
        if(progress===0||progress===5){running=0;pausedDirection=progress===5?-1:1}
        update();
    }
    if(dirty){
        renderer.render(scene,camera);dirty=false;
    }
}
function assemble(value){
    running=0;pausedDirection=value===5?-1:1;
    if(expanded){expanded=false;reset()}
    progress=value;update();
}
async function main(){
    const packed=unpack($('parts').textContent,Uint8Array);
    const rows=await new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
    $('parts').remove();
    renderer=new T.WebGLRenderer({canvas:$('view'),alpha:true,antialias:true,preserveDrawingBuffer:true});
    renderer.setPixelRatio(Math.min(2,devicePixelRatio));
    renderer.toneMapping=T.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1.06;
    const pm=new T.PMREMGenerator(renderer),room=new RoomEnvironment();
    scene.environment=pm.fromScene(room,.04).texture;
    room.dispose();pm.dispose();scene.environmentIntensity=.8;
    const key=new T.DirectionalLight(0xfff3db,2.25);key.position.set(220,-150,305);
    const rim=new T.DirectionalLight(0xddf7ff,1.15);rim.position.set(-156,204,104);
    scene.add(key,rim,new T.HemisphereLight(0xffffff,0xdfeaf0,1));
    controls=new OrbitControls(camera,$('view'));
    controls.minZoom=.6;controls.maxZoom=12;controls.enablePan=true;
    controls.addEventListener('change',paint);
    for(const [id,color,v,f] of rows){
        const geometry=new T.BufferGeometry();
        geometry.setAttribute('position',new T.BufferAttribute(Float32Array.from(unpack(v,Int16Array),x=>x*.01),3));
        geometry.setIndex(new T.BufferAttribute(unpack(f,Uint16Array),1));
        const metal=/^M\d|Stock/.test(id);
        const smooth=id.startsWith('Cam')||stock.has(id);
        const geo=smooth?geometry:geometry.toNonIndexed();
        geo.computeVertexNormals();
        const mesh=new T.Mesh(geo,new T.MeshStandardMaterial({color,metalness:metal?.72:.055,roughness:metal?.31:.5,side:T.DoubleSide}));
        mesh.name=id;scene.add(mesh);objects.push([id,mesh]);
    }
    const face=await new T.TextureLoader().loadAsync($('face').textContent);
    face.colorSpace=T.SRGBColorSpace;
    const screen=new T.Mesh(new T.PlaneGeometry(48.96,36.72),new T.MeshBasicMaterial({map:face,toneMapped:false}));
    screen.geometry.rotateX(Math.PI/2);screen.geometry.rotateZ(Math.PI/2);
    screen.geometry.translate(10.56,2.14,32.86);
    scene.add(screen);objects.push(['LCD',screen]);
    $('explode').onclick=()=>{expanded=!expanded;running=0;reset();update()};
    $('play').onclick=()=>{
        if(expanded)assemble(5);
        if(running){pausedDirection=running;running=0}else running=progress===5?-1:pausedDirection;
        lastTime=performance.now();update();
    };
    $('slider').oninput=e=>assemble(Number(e.target.value)/100);
    [...$('steps').children].forEach((b,i)=>b.onclick=()=>{
        assemble(i);
        if(i===5||i===4)cameraTo(i===5?[1,-.65,.49]:[1,.65,.52],165,8);
        else if(i===3)cameraTo([1,-.23,2.05],140,-3);
        else cameraTo([1,-.54,.78],165,5);
    });
    $('front').onclick=()=>{cameraTo([1,0,.09],expanded?259:163,expanded?33:5);update()};
    $('back').onclick=()=>{cameraTo([-1,.52,.45],expanded?258:165,expanded?32:6);update()};
    $('top').onclick=()=>{cameraTo([.02,0,1],expanded?195:136,expanded?33:5);update()};
    $('under').onclick=()=>{cameraTo([.8,-1,-.71],expanded?265:171,expanded?37:5);update()};
    $('reset').onclick=()=>{reset();update()};
    const guides=Array.from(document.querySelectorAll('#guides button'));
    function guide(index){
        guides.forEach((b,i)=>{
            b.setAttribute('aria-pressed',String(i===index));
            $('guide'+i).hidden=i!==index;
        });
    }
    guides.forEach((button,i)=>button.onclick=()=>guide(i));
    $('cut').onclick=()=>{guide(0);$('detail').showModal();if(running)pausedDirection=running;running=0;update()};
    $('close').onclick=()=>$('detail').close();
    $('detail').onclick=e=>{if(e.target===$('detail'))$('detail').close()};
    reset();update();
    new ResizeObserver(resize).observe($('stage'));
    $('load').hidden=true;
}
main().catch(e=>{$('load').textContent='无法载入，请使用支持 WebGL 2 的新版浏览器。';console.error(e)});
