// Original meter-scale comparison fixture. The public provider has no dependency on it.
import {createWaterProvider} from './water.mjs';
export const basin={units:'m',up:'Z',waterZ:0,
  footprint:[[-3.5,-1.24],[-2.94,-1.89],[1.7,-1.89],[3.22,-1.23],[3.58,-.25],[3.28,1.21],[2.31,1.83],[-1.82,1.9],[-3.05,1.35],[-3.57,.35]],
  island:[[-.84,.65],[-.63,.96],[-.20,1.03],[.04,.84],[-.04,.53],[-.55,.45]],
  floor:'z = -(0.28 + (x + 3.58) * 0.113) m', waterIOR:1.333};

export function createBasinDemo(T,canvas,{width=800,height=520}={}){
  const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:false,preserveDrawingBuffer:true});
  renderer.setPixelRatio(1);renderer.setSize(width,height,false);
  renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1;
  renderer.info.autoReset=false;
  const scene=new T.Scene();scene.background=new T.Color('#dadfd3');
  const near=new T.PerspectiveCamera(38,width/height,.05,65);
  near.up.set(0,0,1);near.position.set(5.5,-7.6,7.6);near.lookAt(0,0,-.14);near.updateMatrixWorld();
  const map=new T.OrthographicCamera(-4.15,4.15,4.15*height/width,-4.15*height/width,.05,45);
  map.up.set(0,1,0);map.position.set(0,0,12);map.lookAt(0,0,0);map.updateMatrixWorld();
  const sun=new T.DirectionalLight(0xfff0cd,2.1);sun.position.set(-2.5,3,7);scene.add(sun,new T.HemisphereLight(0xe6f5ff,0xb8b4a3,1.6));
  const mat=color=>new T.MeshStandardMaterial({color,roughness:.84});
  const mesh=(geom,material)=>{const ob=new T.Mesh(geom,material);scene.add(ob);return ob;};
  const shape=a=>new T.Shape(a.map(x=>new T.Vector2(...x)));
  const hole=a=>new T.Path(a.map(x=>new T.Vector2(...x)));
  const polygon=(a,inner)=>{const s=shape(a);if(inner)s.holes.push(hole(inner));return s;};
  const larger=basin.footprint.map(([x,y])=>[x*1.058,y*1.097]);
  const shore=mesh(new T.ShapeGeometry(polygon([[-18,-18],[18,-18],[18,18],[-18,18]],larger)),mat('#c0c1a5'));shore.position.z=.072;
  const poolBed=new T.ShaderMaterial({uniforms:{mark:{value:0}},vertexShader:`
    varying vec2 p;void main(){p=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:`varying vec2 p;uniform float mark;
    vec2 noise2(vec2 v){return fract(sin(vec2(dot(v,vec2(127.1,311.7)),dot(v,vec2(269.5,183.3))))*43758.5453);}
    void main(){
      vec2 s=p*vec2(3.1,4.1),i=floor(s),f=fract(s);float a=99.,b=99.;vec2 best=vec2(0.);
      for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){vec2 o=vec2(float(x),float(y));vec2 n=noise2(i+o);
        vec2 d=o+.23+.54*n-f;float v=dot(d,d);if(v<a){b=a;a=v;best=n;}else{b=min(b,v);}}
      float edge=smoothstep(.008,.18,b-a);
      vec3 stone=mix(vec3(.19,.174,.125),vec3(.53,.49,.35),best.x*.79+best.y*.21);
      vec3 raw=mix(vec3(.12,.14,.107),stone,edge);
      float stripe=1.-smoothstep(.01,.024,abs(p.y+.68+.13*sin(2.8*p.x)));
      raw=mix(raw,vec3(.65,.56,.33),stripe*.74);
      if(mark>.5){float tag=1.-smoothstep(.36,.39,length((p-vec2(.7,-.48))*vec2(1.,.85)));raw=mix(raw,vec3(.88,.07,.28),tag);}
      gl_FragColor=vec4(raw,1.);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`});
  const floorGeo=new T.PlaneGeometry(9,6,1,1),floorAttr=floorGeo.getAttribute('position');
  for(let i=0;i<floorAttr.count;i++)floorAttr.setZ(i,-.28-(floorAttr.getX(i)+3.58)*.113);
  floorGeo.computeVertexNormals();mesh(floorGeo,poolBed);
  const shade=(index)=>['#b5b3a0','#aaa892','#bcb7a3','#aaa495','#c3beac'][index%5];
  // Segmented coping and separate wet wall. The submerged side descends past the slope.
  for(let i=0;i<larger.length;i++){
    const point=(ring,t)=>new T.Vector2(...ring[i]).lerp(new T.Vector2(...ring[(i+1)%ring.length]),t).toArray();
    const length=new T.Vector2(...larger[i]).distanceTo(new T.Vector2(...larger[(i+1)%larger.length]));
    const count=Math.max(1,Math.round(length/.56));
    for(let j=0;j<count;j++){
      const l=(j+.009)/count,r=(j+.991)/count;
      const ring=[point(larger,l),point(larger,r),point(basin.footprint,r),point(basin.footprint,l)];
      const ob=mesh(new T.ExtrudeGeometry(shape(ring),{depth:1.24,bevelEnabled:false}),mat(shade(i+2*j)));ob.position.z=-1.12;
    }
  }
  const island=mesh(new T.ExtrudeGeometry(shape(basin.island),{depth:1.4,bevelEnabled:false}),mat('#8c8f77'));island.position.z=-1.20;
  let seed=7711;const random=()=>{seed=(1664525*seed+1013904223)>>>0;return seed/4294967296;};
  for(const [x,y,n] of [[-.42,.75,13],[-3.55,1.4,32],[2.9,1.84,22],[-2.7,-2.16,18]]){
    for(let i=0;i<n;i++){
      const a=random()*6.283,r=random()*(n===13?.20:.32),h=.17+random()*.36,stem=new T.ConeGeometry(.018+random()*.022,h,3);
      stem.rotateX(Math.PI/2);stem.rotateY(random()*.36-.18);stem.rotateX(random()*.36-.18);
      const ob=mesh(stem,mat(['#7d8b61','#74825d','#a6a078'][i%3]));ob.position.set(x+Math.cos(a)*r,y+Math.sin(a)*r,.12+h*.44);
    }
  }
  for(const [x,y,k] of [[-2.8,.42,.27],[-2.48,.28,.18],[1.72,.75,.31],[2.14,.83,.18],[-.4,.75,.22],[3.29,1.40,.30]]){
    const ob=mesh(new T.IcosahedronGeometry(1,0),mat('#8d907a'));ob.scale.set(k,k*.76,k*.62);
    ob.position.set(x,y,x>3||x===-.4?.18:-.28-(x+3.58)*.113+.08);ob.rotation.z=random()*5;
  }
  const source=new T.MeshPhongMaterial({color:'#559f9a',transparent:true,opacity:.46,shininess:28,depthWrite:false,side:T.DoubleSide});
  const surf=mesh(new T.ShapeGeometry(polygon(basin.footprint,basin.island)),source);
  const water=createWaterProvider(T,{renderer,scene,surface:surf,up:[0,0,1],axisU:[1,0,0],metersPerUnit:1});
  const half=createWaterProvider(T,{renderer,scene,surface:surf,up:[0,0,1],axisU:[1,0,0],metersPerUnit:1,captureScale:.5});
  let mark=false;
  const rgbBlack=new T.MeshBasicMaterial({color:0,toneMapped:false});
  function frame({view='near',mode='lowpoly',timeSeconds=0,waveTimeSeconds=timeSeconds,causticTimeSeconds=timeSeconds,layers={},ripple={},diagnostic='lit',scale=1,marker=false,onlyMask=false,bedOnly=false}={}){
    poolBed.uniforms.mark.value=Number(marker);mark=marker;
    const camera=view==='map'?map:near, provider=scale===1?water:half;
    renderer.info.reset();
    const result=provider.prepare(camera,{timeSeconds,waveTimeSeconds,causticTimeSeconds,mode,layers,ripple,diagnostic:onlyMask?'mask':diagnostic});
    const replaced=[];
    const bg=scene.background;
    if(onlyMask){
      scene.background=new T.Color(0);scene.traverse(o=>{if(o.isMesh&&o!==surf){replaced.push([o,o.material]);o.material=rgbBlack;}});
    }
    const wasVisible=surf.visible;
    if(bedOnly)surf.visible=false;
    try{renderer.render(scene,camera);}finally{surf.visible=wasVisible;scene.background=bg;for(const [o,m] of replaced)o.material=m;}
    const gl=renderer.getContext();
    return {settings:result,stats:{...renderer.info.render},glError:gl.getError(),exactSourceSlot:surf.material===source,marker:mark,
      projection:camera.projectionMatrix.toArray(),matrixWorld:camera.matrixWorld.toArray()};
  }
  function pin(x,y,view='map',z=0){const v=new T.Vector3(x,y,z).project(view==='map'?map:near);return [(v.x+1)*width/2,(-v.y+1)*height/2];}
  return {scene,surface:surf,frame,renderer,pin,cameras:{near,map},basin};
}
