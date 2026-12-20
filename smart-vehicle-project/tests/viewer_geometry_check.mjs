import fs from 'node:fs';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {JSDOM} from 'jsdom';
globalThis.self=globalThis;
globalThis.ProgressEvent=class {constructor(type,fields){Object.assign(this,{type},fields);}};
globalThis.createImageBitmap=async()=>({width:1024,height:1024,close(){}});
const root=process.cwd();
const source=fs.readFileSync(`${root}/frontend/viewer.js`,'utf8').replace(/^import .*;\n/gm,'');
const threeURL=pathToFileURL(`${root}/node_modules/three/build/three.module.js`);
const {finishCarMaterial,batchStaticMeshes}=await import('data:text/javascript;base64,'+Buffer.from(`import * as THREE from '${threeURL}'; import {mergeGeometries} from '${pathToFileURL(`${root}/node_modules/three/examples/jsm/utils/BufferGeometryUtils.js`)}';\n${source}`).toString('base64'));
const catalog=JSON.parse(fs.readFileSync(`${root}/catalog.json`));
for(const config of catalog){
 const bytes=fs.readFileSync(`${root}/frontend${config.asset}`);
 const gltf=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
 const materials=new Map();let meshCount=0;
 gltf.scene.traverse(obj=>{if(obj.isMesh){meshCount++;for(const m of (Array.isArray(obj.material)?obj.material:[obj.material]))materials.set(m.name,m);}});
 for(const name of config.paint_materials){
  assert(materials.has(name),'Actual paint material exists: '+config.id);
  const original=materials.get(name),before=original.color.clone(),originalMap=original.map;
  const painted=finishCarMaterial(original,config,'#991e2b');
  assert.equal(painted.color.getHexString(),'991e2b');assert(painted.clearcoat>0);
  assert(original.color.equals(before));assert.strictEqual(original.map,originalMap);
 }
 for(const name of config.glass_materials){assert(materials.has(name));assert(finishCarMaterial(materials.get(name),config).transmission>.8);}
 const group=new THREE.Group();group.add(gltf.scene);
 for(const name of config.exclude_nodes||[])group.getObjectByName(name)?.removeFromParent();
 const beforeBox=new THREE.Box3().setFromObject(group,true);let beforeIndices=0;
 group.traverse(o=>{if(o.isMesh)beforeIndices+=o.geometry.index?.count||o.geometry.attributes.position.count;});
 batchStaticMeshes(group);
 let afterIndices=0,afterMeshes=0;group.traverse(o=>{if(o.isMesh){afterIndices+=o.geometry.index?.count||o.geometry.attributes.position.count;afterMeshes++;}});
 assert.equal(beforeIndices,afterIndices,'Geometry preserved by batching');
 const afterBox=new THREE.Box3().setFromObject(group,true);
 assert(beforeBox.min.distanceTo(afterBox.min)<.0001&&beforeBox.max.distanceTo(afterBox.max)<.0001,'Bounds preserved by batching');
 console.log('Batching',config.id,meshCount,'→',afterMeshes,'meshes');
 const box=new THREE.Box3().setFromObject(group,true),size=box.getSize(new THREE.Vector3()),center=box.getCenter(new THREE.Vector3());
 const scale=4.7/Math.max(size.x,size.z);group.scale.setScalar(scale);group.position.set(-center.x*scale,-box.min.y*scale,-center.z*scale);
 const normalized=new THREE.Box3().setFromObject(group,true),dimensions=normalized.getSize(new THREE.Vector3());
 assert(Math.abs(normalized.min.y)<.001);assert(Math.abs(Math.max(dimensions.x,dimensions.z)-4.7)<.001);
 assert(dimensions.y>.8&&dimensions.y<2.2,'Upright model: '+config.id);
 console.log('PASS',config.id,meshCount,'meshes; actual body colour assignment; glass; upright normalized dimensions',dimensions.toArray().map(x=>x.toFixed(2)).join(' × '));
}
const dom=new JSDOM('<canvas></canvas>');globalThis.document=dom.window.document;
const canvas=dom.window.document.querySelector('canvas'),camera=new THREE.PerspectiveCamera(32,2,0.1,100);
camera.position.set(6,2,7);
const controls=new OrbitControls(camera,canvas);controls.autoRotate=true;controls.autoRotateSpeed=1.2;
const quadrants=new Set();
for(let i=0;i<1100;i++){controls.update(.05);quadrants.add(`${Math.sign(camera.position.x)},${Math.sign(camera.position.z)}`);}
assert.equal(quadrants.size,4);controls.dispose();dom.window.close();
console.log('PASS actual OrbitControls automatic orbit traverses all four quadrants in a full 360-degree cycle. No GPU rendering is performed in this check.');
