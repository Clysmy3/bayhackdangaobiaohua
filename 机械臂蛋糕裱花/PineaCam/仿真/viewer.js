    const views=[3,1,0,2]; // installed close-up, full arm, product, display
    let frame=0, view=views[0], active=0, dirty=true, playing=true, manual=null;
    let last=performance.now(), position=0, lastFrame=-1, lastSprite='';
    const lcd=$('lcd'), ctx=lcd.getContext('2d');
    const tex=new T.CanvasTexture(lcd);
    tex.colorSpace=T.SRGBColorSpace;
    tex.anisotropy=Math.min(4,renderer.capabilities.getMaxAnisotropy());
    const board=new T.Group();
    const colors={1:0x242329,2:0x14121a,3:0x123148,60:0x29282e,61:0xce3933,25:0xc73320,62:0x39383d,63:0x0d0e14};
    for(const [id,points,faces] of data.housing){
        const geo=new T.BufferGeometry();
        geo.setAttribute('position',new T.BufferAttribute(mm(points),3));
        geo.setIndex(new T.BufferAttribute(unpack(faces,Uint16Array),1));
        geo.computeVertexNormals();
        put(board,geo,material(colors[id],id===3?.13:.46,.15));
    }
    // The supplied display's active surface is 48.96 × 36.72 mm, facing local +Y.
    const screenMat=new T.MeshBasicMaterial({map:tex,toneMapped:false});
    const panel=put(board,new T.PlaneGeometry(48.96,36.72),screenMat,-2.14,13.77,0);
    panel.rotation.x=-Math.PI/2;
    panel.rotateZ(Math.PI);
    panel.castShadow=panel.receiveShadow=false;
    // Motor 5 has its four-screw cap at y = -103 mm in link4 coordinates.
    const link=rig[Object.keys(data.arm).indexOf('link4')][0];
    const mount=group(link,87,-103,-30.75);
    // The removable clamp, its hardware and pads share the exported STEP coordinates.
    // Its +Z points out of the lid (-Y of link4). Only the installed unit gets a bracket.
    const bracket=group(mount);
    bracket.rotation.x=Math.PI/2;
    for(const [id,color,points,faces] of data.bracket){
        const geo=new T.BufferGeometry();
        geo.setAttribute('position',new T.BufferAttribute(mm(points),3));
        geo.setIndex(new T.BufferAttribute(unpack(faces,Uint16Array),1));
        const metal=/^[MNW]/.test(id);
        const m=material(color,metal?.28:.51,metal?.65:.045);
        const part=put(bracket,geo.toNonIndexed(),m);
        part.geometry.computeVertexNormals();
        part.name=id;
        geo.dispose();
    }
    // Stand the LCD on its long edge. In link4, +X points towards the
    // gripper, -Y is up from the cap and +Z is screen-right.
    const installed=board.clone();
    installed.rotation.set(Math.PI/2,0,-Math.PI/2);
    // GLB case centre is at Y=3.225 mm; its bottom (Z=-24.86) rests on the 8 mm base.
    installed.position.set(-3.225,-(8+24.86),0);
    mount.add(installed);
    const focusPoint=()=>new T.Vector3(0,-23,0).applyMatrix4(mount.matrixWorld);
    const studio=new T.Scene();
    studio.environment=scene.environment;
    studio.environmentIntensity=1.2;
    studio.add(board);
    board.rotation.z=Math.PI;
    const key=new T.DirectionalLight(0xfff7e8,2.5);
    key.position.set(50,-95,75);
    studio.add(key,new T.HemisphereLight(0xfff6e8,0xefccda,1.35));
    const fill=new T.DirectionalLight(0xffdfcc,1.7);
    fill.position.set(-30,40,10);studio.add(fill);
    renderer.shadowMap.type=T.PCFSoftShadowMap;
    sun.shadow.mapSize.set(1024,1024);
    Object.assign(sun.shadow.camera,{left:-550,right:550,bottom:-550,top:550});
    sun.shadow.camera.updateProjectionMatrix();
    const entries=[
        ['idle','待机','轻轻眨眼，等下一朵花。'],
        ['look','瞄准','眼睛往下看，花嘴要落到蛋糕上了。'],
        ['focus','专注','压低眉毛，稳稳挤出饱满的花头。'],
        ['puff','憋气','鼓起脸颊，眯眼收住最后一点奶油。'],
        ['swirl','绕圈','视线跟着旋花转，越绕越靠近中心。'],
        ['smile','满意','花嘴提起，笑弯了眼睛。'],
        ['done','庆祝','最后一朵完成了！撒出一把彩糖。'],
        ['love','喜欢','两眼冒出爱心，送给一起做蛋糕的人。'],
        ['wow','惊喜','睁大眼睛，发现一朵新花。'],
        ['pause','暂停','闭上眼睛歇一会儿，等候继续。'],
        ['fault','异常','眉头皱起，提醒操作员检查设备。'],
        ['lost','断联','等候新的状态信号，三个小点依次跳动。']
    ];
    const sheets={};
    function paint(c,mode,i){
        c.drawImage(sheets[mode],i%8*640,Math.floor(i/8)*480,640,480,0,0,c.canvas.width,c.canvas.height);
    }
    for(const [mode,title] of entries){
        const img=sheets[mode]=new Image();
        img.src='data:image/webp;base64,'+data.sheets[mode];
        const b=document.createElement('button'), thumb=document.createElement('canvas');
        thumb.width=160;thumb.height=120;b.append(thumb,title);$('gallery').append(b);
        b.onclick=()=>{manual=mode;play(false);refresh()};
        img.onload=()=>{paint(thumb.getContext('2d'),mode,5);dirty=true};
    }
    await Promise.all(Object.values(sheets).map(img=>img.decode()));
    delete data.sheets;
    const clock=n=>pad(Math.floor(n/60))+':'+pad(Math.floor(n%60));
    function refresh(){
        const [id,phase]=records[frame],e=spans[id];
        active=id;
        const mood=manual || (frame<20?'idle':data.moods[frame]);
        const idx=entries.findIndex(v=>v[0]===mood);
        mark('gallery',idx);mark('views',views.indexOf(view));
        $('sync').setAttribute('aria-pressed',String(!manual));
        set('sync',manual?'恢复联动':'跟随动作');
        const label=phase===8?'裱花完成':e.name+' '+e.k+'/'+e.n+' · '+data.phases[phase];
        set('emotion',entries[idx][1]);set('desc',entries[idx][2]);
        set('phase',manual?'单独试播':data.phases[phase]);
        set('status',manual?'试播 · '+entries[idx][1]:label);
        set('time',clock(frame/fps)+' / '+clock(END/fps));
        $('scrub').value=frame;
        if((view===1||view===3) && lastFrame!==frame){
            geometry(frame);lastFrame=frame;
            mount.updateWorldMatrix(true,false);
            if(view===3){
                const target=focusPoint();
                cam.position.add(target.clone().sub(controls.target));
                controls.target.copy(target);
                controls.update();
            }
        }
        dirty=true;
        return mood;
    }
    function reset(){
        const close=view===0;
        const target=view===3?focusPoint():close?new T.Vector3(0,-3,0):new T.Vector3(240,0,220);
        const dir=view===3?new T.Vector3(1,-.41,-.22):close?new T.Vector3(.43,-1,.36):new T.Vector3(1,-.84,.26);
        const height=view===3?Math.max(129,157/cam.aspect):close?Math.max(97,124/cam.aspect):Math.max(745,925/cam.aspect);
        const distance=height/(2*Math.tan(cam.fov*rad/2));
        // The wrist pitches down while piping. Allow a view from below the LCD.
        controls.maxPolarAngle=view===3?Math.PI-.01:1.58;
        controls.minDistance=close?55:view===3?105:290;controls.maxDistance=distance*2;
        controls.target.copy(target);
        cam.position.copy(target).addScaledVector(dir.normalize(),distance);
        controls.update();dirty=true;
    }
    function resize(){
        const w=$('stage').clientWidth,h=$('stage').clientHeight;
        renderer.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();reset();
    }
    function play(on){
        playing=on;
        if(on){manual=null;if(frame===END)position=frame=0}
        last=performance.now();
        $('play').setAttribute('aria-label',on?'暂停':'播放');
        $('play').querySelector('path').setAttribute('d',on?'M5 4h5v16H5zM14 4h5v16h-5Z':'M6 3L21 12 6 21Z');
        refresh();
    }
    function seek(i,on){
        manual=null;position=frame=i;play(on);
    }
    controls.addEventListener('change',()=>{dirty=true});
    buttons('views',i=>{
        view=views[i];$('stage').className=['wrist','arm','macro','pure'][i];
        refresh();resize();
    });
    $('reset').onclick=reset;
    $('play').onclick=()=>play(!playing);
    $('sync').onclick=()=>play(true);
    $('scrub').max=END;
    $('scrub').oninput=e=>seek(+e.target.value,false);
    const jumps=[0,...[0,1,2].map(row=>spans.find(e=>e.row===row).a-6),data.moods.indexOf('done')];
    document.querySelectorAll('.sections button').forEach((b,i)=>{
        if(i<jumps.length)b.onclick=()=>seek(jumps[i],true);
    });
    $('expand').onclick=()=>$('stage').requestFullscreen();
    $('stage').ondblclick=()=>{if(document.fullscreenElement)document.exitFullscreen()};
    document.addEventListener('keydown',e=>{
        if(e.code==='Space'&&!['BUTTON','INPUT','SELECT'].includes(e.target.tagName)){
            e.preventDefault();play(!playing);
        }
    });
    function tick(now){
        if(playing){
            position+=clamp(now-last,0,150)*fps*Number($('rate').value)/1000;
            if(position>END+1)position=0;
            const next=Math.floor(position);
            if(next!==frame){frame=Math.min(next,END);refresh()}
        }
        last=now;
        const mode=manual || (frame<20?'idle':data.moods[frame]);
        const n=Math.floor(now%3700/3700*48);
        if(mode+n!==lastSprite){
            paint(ctx,mode,n);tex.needsUpdate=true;
            lastSprite=mode+n;dirty=true;
        }
        if(dirty && view!==2){renderer.render(view===0?studio:scene,cam);dirty=false}
        requestAnimationFrame(tick);
    }
    $('loading').hidden=true;
    new ResizeObserver(resize).observe($('stage'));
    resize();play(true);requestAnimationFrame(tick);
}
start().catch(e=>{
    console.error(e);
    $('loading').innerHTML='请使用支持 WebGL 2 的新版浏览器，或<a href="演示/腕部表情联动.mp4">观看仿真视频</a>。';
});
