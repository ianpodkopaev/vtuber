/** Offline avatar delivery. Dependencies are resolved in the caller's tools directory. */
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';

const args = JSON.parse(process.argv[2]);
const require = createRequire(path.join(args.modules,'package.json'));
const load = name => import(pathToFileURL(path.join(args.modules,'node_modules',name)));
const source = fs.readFileSync(args.source);
assert(source.toString('ascii',0,4)==='glTF' && source.readUInt32LE(4)===2 &&
       source.readUInt32LE(8)===source.length && source.toString('ascii',16,20)==='JSON','Invalid GLB');
const start = 20+source.readUInt32LE(12);
const doc = JSON.parse(source.toString('utf8',20,start));
assert(doc.buffers.length===1 && !doc.buffers[0].uri &&
       (doc.images??[]).every(im=>!im.uri || im.uri.startsWith('data:')), 'Embedded assets required');
assert(source.readUInt32LE(start+4)===0x004e4942 && start+8+source.readUInt32LE(start)===source.length,
       'Expected one binary chunk');
const bin = source.subarray(start+8);
const align = n => Math.ceil(n/4)*4;

function accessor(index) {
  const a=doc.accessors[index];
  const size={SCALAR:1,VEC2:2,VEC3:3,VEC4:4}[a.type];
  const out=new Float64Array(a.count*size);
  function read(part,component,width,n,set) {
    const v=doc.bufferViews[part.bufferView];
    assert(!v.extensions?.EXT_meshopt_compression,'Compressed view');
    const [method,bytes,unit]={
      5120:['readInt8',1,127],5121:['readUInt8',1,255],5122:['readInt16LE',2,32767],
      5123:['readUInt16LE',2,65535],5125:['readUInt32LE',4,4294967295],5126:['readFloatLE',4,1]
    }[component];
    const offset=(v.byteOffset??0)+(part.byteOffset??0);
    const stride=v.byteStride??width*bytes;
    for(let i=0;i<n;i++) for(let j=0;j<width;j++) {
      const x=bin[method](offset+i*stride+j*bytes);
      set(i,j,a.normalized && part!==a.sparse?.indices ? Math.max(-1,x/unit) : x);
    }
  }
  if(a.bufferView!==undefined) read(a,a.componentType,size,a.count,(i,j,x)=>out[i*size+j]=x);
  if(a.sparse){
    const s=a.sparse,ids=[];
    read(s.indices,s.indices.componentType,1,s.count,(i,j,x)=>ids.push(x));
    read(s.values,a.componentType,size,s.count,(i,j,x)=>out[ids[i]*size+j]=x);
  }
  return out;
}

async function reduce(){
  const {MeshoptSimplifier:sim}=await load('meshoptimizer/meshopt_simplifier.js');
  await sim.ready;
  assert(!(doc.extensionsUsed??[]).some(x=>/meshopt_compression|draco_mesh_compression/.test(x)),
         'Use an uncompressed input');
  for(const n of args.keep) assert(doc.meshes.some(m=>m.name===n),'Unknown mesh '+n);
  const blocks=[bin], primitives=[];
  let length=bin.length, original=0, triangles=0;
  for(const mesh of doc.meshes) for(const [slot,p] of mesh.primitives.entries()){
    assert((p.mode??4)===4 && p.indices!==undefined,'Expected indexed triangles');
    const attr=p.attributes, index=new Uint32Array(accessor(p.indices));
    const before=index.length/3;
    original+=before;
    const row={mesh:mesh.name,slot,before,after:before};
    primitives.push(row);
    if(!args.keep.includes(mesh.name) && before>1){
      const xyz=new Float32Array(accessor(attr.POSITION)), nv=xyz.length/3;
      const lock=new Uint8Array(nv);
      for(const target of p.targets??[]){
        if(target.POSITION===undefined) continue;
        const delta=accessor(target.POSITION);
        for(let i=0;i<delta.length;i++) if(Math.abs(delta[i])>1e-7) lock[Math.floor(i/3)]=1;
      }
      const channels=[], factors=[];
      for(const [k,w] of [['NORMAL',.5],['TEXCOORD_0',1],['TEXCOORD_1',1],['COLOR_0',.35]]){
        if(attr[k]===undefined) continue;
        const a=accessor(attr[k]), n=a.length/nv;
        for(let j=0;j<n;j++){channels.push(i=>a[i*n+j]);factors.push(w);}
      }
      // Skin weights have meaning only together with the joint ID. Keep each
      // joint as its own channel where possible, otherwise lock blended seams.
      if(attr.JOINTS_0!==undefined){
        const bones=new Map();
        for(const key of Object.keys(attr).filter(k=>k.startsWith('JOINTS_'))){
          const j=accessor(attr[key]), w=accessor(attr[key.replace('JOINTS','WEIGHTS')]);
          for(let k=0;k<w.length;k++) if(w[k]>0){
            if(!bones.has(j[k])) bones.set(j[k],new Map());
            bones.get(j[k]).set(Math.floor(k/4),w[k]);
          }
        }
        for(const [id,values] of [...bones].sort((a,b)=>b[1].size-a[1].size)){
          if(channels.length<32){
            channels.push(i=>values.get(i)??0); factors.push(1.5);
          }else for(const [i,w] of values) lock[i]=1;
        }
      }
      const na=channels.length, data=new Float32Array(nv*na);
      for(let i=0;i<nv;i++) for(let j=0;j<na;j++) data[i*na+j]=channels[j](i);
      const target=Math.max(1,Math.floor(before*args.ratio));
      const [out,error]=sim.simplifyWithAttributes(index,xyz,3,data,na,factors,lock,target*3,
                             args.error,['LockBorder','RegularizeLight','PreserveFolds']);
      Object.assign(row,{error,target,locked:lock.reduce((a,b)=>a+b,0)});
      if(out.length && out.length<index.length){
        const bytes=Buffer.from(out.buffer,out.byteOffset,out.byteLength);
        const view=doc.bufferViews.push({buffer:0,byteOffset:length,byteLength:bytes.length,target:34963})-1;
        let min=Infinity,max=0;
        for(const v of out){min=Math.min(min,v);max=Math.max(max,v);}
        assert(max<nv);
        p.indices=doc.accessors.push({bufferView:view,componentType:5125,count:out.length,
                                      type:'SCALAR',min:[min],max:[max]})-1;
        blocks.push(bytes);
        length+=bytes.length;
        row.after=out.length/3;
      }
    }
    if(row.target!==undefined) row.reached=row.after<=row.target;
    triangles+=row.after;
  }
  doc.buffers[0].byteLength=length;
  const json=Buffer.from(JSON.stringify(doc)), offset=align(json.length);
  const header=Buffer.alloc(28+offset,32);
  header.write('glTF'); header.writeUInt32LE(2,4); header.writeUInt32LE(header.length+length,8);
  header.writeUInt32LE(offset,12); header.write('JSON',16); json.copy(header,20);
  header.writeUInt32LE(length,20+offset); header.writeUInt32LE(0x004e4942,24+offset);
  fs.writeFileSync(args.out,Buffer.concat([header,...blocks]),{flag:'wx'});
  return {source:args.source,file:path.resolve(args.out),original,triangles,primitives,
          reduced:triangles<original,reached:primitives.every(p=>p.reached!==false)};
}

async function playback(){
  const meta=doc.extensions?.VRMC_vrm;
  assert(meta?.specVersion==='1.0','VRM 1.0 required');
  const {issues}=await require('gltf-validator').validateBytes(new Uint8Array(source),{maxIssues:512});
  const {PNG}=require('pngjs');
  const THREE=await load('three/build/three.module.js');
  const {GLTFLoader}=await load('three/examples/jsm/loaders/GLTFLoader.js');
  const {VRMLoaderPlugin}=await load('@pixiv/three-vrm/lib/three-vrm.module.js');
  globalThis.self=globalThis;
  globalThis.ProgressEvent=class {constructor(type,event){Object.assign(this,event,{type});}};
  let decoded=0;
  globalThis.createImageBitmap=async blob=>{
    let buf=Buffer.from(await blob.arrayBuffer());
    if(buf.readUInt32BE(0)!==0x89504e47){
      assert(args.ffmpeg,'Non-PNG textures require FFmpeg');
      buf=execFileSync(args.ffmpeg,['-v','error','-i','pipe:0','-frames:v','1','-c:v','png',
            '-f','image2pipe','pipe:1'],{input:buf,maxBuffer:128*1024*1024,windowsHide:true});
    }
    const img=PNG.sync.read(buf);
    decoded++;
    return {...img,close(){}};
  };
  const loader=new GLTFLoader();
  loader.register(parser=>new VRMLoaderPlugin(parser));
  const gltf=await loader.parseAsync(source.buffer.slice(source.byteOffset,source.byteOffset+source.byteLength),'');
  const vrm=gltf.userData.vrm, exp=vrm.expressionManager;
  const meshes=[];
  vrm.scene.traverse(o=>{if(o.isMesh)meshes.push(o);});
  const report={errors:issues.numErrors,warnings:issues.numWarnings,
    problems:issues.messages.filter(m=>m.severity===0).slice(0,8),images:decoded, meshes:meshes.length,
    bones:Object.keys(meta.humanoid.humanBones).length,expressions:{},frames:0};
  report.warningCodes={};
  for(const issue of issues.messages) if(issue.severity===1)
    report.warningCodes[issue.code]=(report.warningCodes[issue.code]??0)+1;
  const missing=[];
  if(doc.images?.length && !decoded) missing.push('textures');
  const springs=Array.from(vrm.springBoneManager?.joints??[],j=>[j.bone,j.bone.quaternion.clone()]);
  function tick(dt){
    vrm.scene.updateMatrixWorld(true);
    vrm.update(dt);
    vrm.scene.updateMatrixWorld(true);
    vrm.scene.traverse(o=>assert(o.matrixWorld.elements.every(Number.isFinite),'Non-finite transform '+o.name));
    for(const m of meshes) if(m.isSkinnedMesh){
      m.skeleton.update();
      assert(m.skeleton.boneMatrices.every(Number.isFinite),'Invalid skin '+m.name);
    }
  }
  let drift=0;
  for(let i=0;i<args.settle;i++){
    tick(1/60);
    for(const [bone,q] of springs) drift=Math.max(drift,bone.quaternion.angleTo(q)*180/Math.PI);
  }
  report.springs=springs.length;
  report.restDriftDeg=drift;
  if(args.max_drift!=null && drift>args.max_drift) missing.push('spring drift');
  const bindings=Object.assign({},...Object.values(meta.expressions??{}));
  const weights=()=>meshes.map(m=>[...(m.morphTargetInfluences??[])]);
  const initial=weights();
  for(const tag of new Set([...Object.keys(bindings),...args.require])){
    const expression=exp?.getExpression(tag);
    if(!expression){missing.push(tag);continue;}
    exp.setValue(tag,1);
    tick(1/60);
    let movement=0;
    meshes.forEach((mesh,i)=>{
      const geo=mesh.geometry;
      const changes=(mesh.morphTargetInfluences??[]).map((w,j)=>[geo.morphAttributes.position?.[j],w-initial[i][j]])
        .filter(([attr,w])=>attr && Math.abs(w)>1e-7);
      if(!changes.length) return;
      const base=geo.attributes.position;
      for(let k=0;k<(geo.index?.count??base.count);k++){
        const id=geo.index?geo.index.getX(k):k;
        const v=new THREE.Vector3();
        for(const [attr,w] of changes){
          const d=new THREE.Vector3().fromBufferAttribute(attr,id);
          if(!geo.morphTargetsRelative) d.sub(new THREE.Vector3().fromBufferAttribute(base,id));
          v.addScaledVector(d,w);
        }
        movement=Math.max(movement,v.length());
      }
    });
    exp.setValue(tag,0);
    tick(1/60);
    const reset=weights().every((ws,i)=>ws.every((w,j)=>Math.abs(w-initial[i][j])<1e-5));
    report.expressions[tag]={movement,reset};
    if(!reset || (!(movement>1e-7) && (args.require.includes(tag) || bindings[tag]?.morphTargetBinds?.length)))
      missing.push(tag);
  }
  const replay=args.poses ? JSON.parse(fs.readFileSync(args.poses,'utf8').replace(/^\uFEFF/,'')) :
    {fps:30,frames:[{bones:{head:[0,.1,0,.995]}},{bones:{head:[0,0,0,1]}}]};
  assert(Number.isFinite(replay.fps) && replay.fps>=1 && Array.isArray(replay.frames) && replay.frames.length);
  const head=vrm.humanoid.getRawBoneNode('head'), rest=head.quaternion.clone();
  report.headDegrees=0;
  for(const frame of replay.frames){
    const rotations=Object.entries(frame.bones??{}).map(([name,q])=>{
      const bone=vrm.humanoid.getNormalizedBoneNode(name);
      assert(bone && q.length===4 && q.every(Number.isFinite) && Math.hypot(...q)>0,name);
      return [bone,bone.quaternion.clone(),new THREE.Quaternion(...q).normalize()];
    });
    for(const [k,v] of Object.entries(frame.expressions??{})){
      assert(exp.getExpression(k) && v>=0 && v<=1,k);
      exp.setValue(k,v);
    }
    const steps=Math.max(1,Math.ceil(60/replay.fps));
    for(let i=1;i<=steps;i++){
      for(const [bone,a,b] of rotations) bone.quaternion.copy(a).slerp(b,i/steps);
      tick(1/(steps*replay.fps));
      report.headDegrees=Math.max(report.headDegrees,rest.angleTo(head.quaternion)*180/Math.PI);
    }
    report.frames++;
  }
  if(!args.poses && !(report.headDegrees>0.1)) missing.push('head');
  report.failed=missing;
  return {file:args.source,report,passed:!issues.numErrors && !missing.length && !!meshes.length};
}
console.log(JSON.stringify(await (args.command==='reduce'?reduce():playback())));
