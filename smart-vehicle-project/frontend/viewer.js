import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

// Batch opaque static leaves by material/attribute layout. Keep transparent,
// skinned and mirrored meshes separate so sorting and winding are preserved.
export function batchStaticMeshes(group){
 group.updateMatrixWorld(true);
 const buckets=new Map();
 group.traverse(mesh=>{
  if(!mesh.isMesh||mesh.isSkinnedMesh||mesh.isInstancedMesh||mesh.children.length||Array.isArray(mesh.material)||mesh.material.transparent||mesh.material.transmission>0||mesh.matrixWorld.determinant()<0||mesh.geometry.groups.length||Object.values(mesh.geometry.morphAttributes).some(a=>a.length))return;
  const layout=Object.entries(mesh.geometry.attributes).sort().map(([name,a])=>`${name}:${a.itemSize}:${a.normalized}:${a.array.constructor.name}`).join('|');
  const key=mesh.material.uuid+layout+Boolean(mesh.geometry.index);
  if(!buckets.has(key))buckets.set(key,[]);buckets.get(key).push(mesh);
 });
 const unused=new Set();
 for(const meshes of buckets.values()){
  if(meshes.length<2)continue;
  const geometries=meshes.map(mesh=>mesh.geometry.clone().applyMatrix4(mesh.matrixWorld));
  const geometry=mergeGeometries(geometries,false);
  geometries.forEach(g=>g.dispose());
  if(!geometry)continue;
  const merged=new THREE.Mesh(geometry,meshes[0].material);
  merged.name='batch-'+merged.material.name;merged.castShadow=meshes[0].castShadow;merged.receiveShadow=true;
  group.add(merged);
  meshes.forEach(mesh=>{unused.add(mesh.geometry);mesh.removeFromParent();});
 }
 unused.forEach(geometry=>geometry.dispose());
}

// BMW material names are embedded in the bundled model. Clone the complete
// original material first so texture atlases, alpha and interior details survive.
export function finishCarMaterial(source, config=null, color="#245673"){
 const surfaces={
  Meshesbody151Mtl:{color:0x245673,map:null,metalness:.4,roughness:.32,clearcoat:.85,clearcoatRoughness:.16},
  Meshesblack161Mtl:{color:0x13171b,metalness:0,roughness:.72},
  Meshesblack151Mtl:{metalness:0,roughness:.78},
  Meshespiggrill1Mtl:{metalness:.18,roughness:.48},
  Mesheszx1Mtl:{color:0x20262d,metalness:.65,roughness:.35},
  Meshespillars1Mtl:{metalness:0,roughness:.8},
  Mesheswindows1Mtl:{color:0xb8c9d5,metalness:0,roughness:.08,transmission:.85,thickness:.03,ior:1.5,transparent:false,opacity:1,depthWrite:true,side:THREE.FrontSide},
  Meshesheadlight51Mtl:{color:0xe3edf5,metalness:0,roughness:.07,transmission:.9,thickness:.015,ior:1.5,transparent:false,opacity:1,depthWrite:true,side:THREE.FrontSide},
  Mesheschrome51Mtl:{color:0x969fa9,metalness:.85,roughness:.28},
  Meshesredlight1Mtl:{color:0x8f101a,metalness:0,roughness:.25,clearcoat:.8},
  Meshesinterior71Mtl:{metalness:0,roughness:.8},
  Meshesinterior231Mtl:{metalness:0,roughness:.85},
  Meshesinterior181Mtl:{metalness:0,roughness:.85},
  Meshesdash11Mtl:{metalness:0,roughness:.65},
  Mesheslogo11Mtl:{metalness:.15,roughness:.3},
  Mesheslogo31Mtl:{metalness:.15,roughness:.3},
  Mesheslight51Mtl:{metalness:.15,roughness:.3},
  Meshesled11Mtl:{metalness:.1,roughness:.35},
  Meshesled111Mtl:{metalness:0,roughness:.35},
  Meshesff41Mtl:{metalness:0,roughness:.65},
  Meshesm8rim1Mtl:{metalness:.7,roughness:.32},
  Meshesm8rim0011Mtl:{metalness:0,roughness:.95},
  Caliper1Mtl:{color:0x1b547e,metalness:.3,roughness:.4},
  Mesheswhite41Mtl:{color:0x30363c,metalness:.25,roughness:.65},
  Meshesraidiator1Mtl:{color:0x1b2025,metalness:.3,roughness:.65}
 };
 let finish=config?.id==='bmw-m4'||!config?surfaces[source.name]:null;
 if(config?.paint_materials.includes(source.name))finish={color,map:null,metalness:.4,roughness:.32,clearcoat:.85,clearcoatRoughness:.16};
 if(config?.glass_materials.includes(source.name))finish={color:0xb8c9d5,metalness:0,roughness:.08,transmission:.85,thickness:.03,ior:1.5,transparent:false,opacity:1,depthWrite:true,side:THREE.FrontSide};
 if(config?.id!=='bmw-m4'&&/^(tires|tyres)$/i.test(source.name))finish={metalness:0,roughness:.95};
 if(!finish)return source;
 const material=new THREE.MeshPhysicalMaterial();
 if(source.isMeshPhysicalMaterial)material.copy(source);else THREE.MeshStandardMaterial.prototype.copy.call(material,source);
 material.setValues(finish);
 return material;
}

export async function mountViewer(element,icon,vehicle=null,config=null){
 let disposed=false,renderer,model,environment,animation;
 const loading=element.querySelector('.viewer-loading');
 const parent=element.closest('.car-stage');
 const buttons={left:parent.querySelector('#rotate-left'),right:parent.querySelector('#rotate-right'),toggle:parent.querySelector('#rotation-toggle'),reset:parent.querySelector('#rotation-reset')};
 const setEnabled=enabled=>Object.values(buttons).forEach(button=>{button.disabled=!enabled;});
 setEnabled(false);
 if(!config){element.classList.add('viewer-unavailable');loading.textContent=vehicle?'An exact 3D asset is not available for this model.':'Loading vehicle catalog…';return {dispose(){disposed=true;}};}
 const title=config.brand+' '+config.model;
 if(config.id!=='bmw-m4'||(vehicle?.color&&vehicle.color.toLowerCase()!=='#245673'))element.classList.add('viewer-no-image');
 try{renderer=new THREE.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'});}
 catch(error){element.classList.add('viewer-fallback');loading.textContent=`${title} · Enable WebGL2 for interactive 360° rotation.`;return {dispose(){disposed=true;}};}
 renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
 renderer.setClearColor(0x0d1823,0);
 renderer.shadowMap.enabled=true;
 renderer.shadowMap.type=THREE.PCFShadowMap;
 renderer.toneMapping=THREE.ACESFilmicToneMapping;
 renderer.toneMappingExposure=.9;
 renderer.outputColorSpace=THREE.SRGBColorSpace;
 renderer.domElement.className='vehicle-canvas';
 renderer.domElement.tabIndex=0;
 renderer.domElement.setAttribute('aria-label',`${title}: drag to rotate 360 degrees, or use left and right arrow keys.`);
 element.append(renderer.domElement);
 const scene=new THREE.Scene();
 const camera=new THREE.PerspectiveCamera(32,1,.1,100);
 const homeDirection=new THREE.Vector3(6,2.05,7).normalize();
 let homeDistance=9,frameRadius=2.55;
 camera.position.copy(homeDirection).multiplyScalar(homeDistance).add(new THREE.Vector3(0,.65,0));
 const controls=new OrbitControls(camera,renderer.domElement);
 controls.enableDamping=true;controls.dampingFactor=.07;
 controls.enablePan=false;controls.minDistance=5;controls.maxDistance=18;
 controls.minPolarAngle=.45;controls.maxPolarAngle=Math.PI*.49;
 controls.target.set(0,.65,0);controls.autoRotate=!matchMedia('(prefers-reduced-motion: reduce)').matches;
 controls.autoRotateSpeed=1.2;
 const pmrem=new THREE.PMREMGenerator(renderer);
 const room=new RoomEnvironment();
 environment=pmrem.fromScene(room,.025).texture;
 scene.environment=environment;
 scene.environmentIntensity=.75;
 room.dispose();pmrem.dispose();
 const key=new THREE.DirectionalLight(0xfff8ef,1.7);key.position.set(3,7,5);key.castShadow=true;
 key.shadow.mapSize.set(1024,1024);key.shadow.radius=4;key.shadow.camera.left=-4;key.shadow.camera.right=4;
 key.shadow.camera.top=4;key.shadow.camera.bottom=-4;key.shadow.camera.near=.5;key.shadow.camera.far=20;
 key.shadow.bias=-.0002;key.shadow.normalBias=.015;
 scene.add(key,new THREE.HemisphereLight(0xe4edf7,0x35404a,.3));
 const rim=new THREE.DirectionalLight(0xe6f0ff,.9);rim.position.set(-5,3,-4);scene.add(rim);
 const ground=new THREE.Mesh(new THREE.PlaneGeometry(200,200),new THREE.ShadowMaterial({opacity:.14}));
 ground.rotation.x=-Math.PI/2;ground.position.y=-.008;ground.receiveShadow=true;scene.add(ground);
 // A soft contact shadow anchors the tires without a visible turntable.
 const shadowCanvas=document.createElement('canvas');shadowCanvas.width=256;shadowCanvas.height=256;
 const context=shadowCanvas.getContext('2d');
 const gradient=context.createRadialGradient(128,128,15,128,128,128);
 gradient.addColorStop(0,'rgba(0,0,0,.6)');gradient.addColorStop(.55,'rgba(0,0,0,.3)');gradient.addColorStop(1,'rgba(0,0,0,0)');
 context.fillStyle=gradient;context.fillRect(0,0,256,256);
 const contactTexture=new THREE.CanvasTexture(shadowCanvas);
 const contact=new THREE.Mesh(new THREE.PlaneGeometry(5.1,2.6),new THREE.MeshBasicMaterial({map:contactTexture,transparent:true,depthWrite:false,opacity:.25}));
 contact.rotation.x=-Math.PI/2;contact.position.y=-.004;scene.add(contact);
 const draco=new DRACOLoader().setDecoderPath('/vendor/three/draco/');
 const loader=new GLTFLoader().setDRACOLoader(draco);
 const showFallback=(message)=>{if(disposed)return;element.classList.remove('viewer-ready');element.classList.add('viewer-fallback');loading.textContent=message;if(!loading.isConnected)element.append(loading);setEnabled(false);};
 loader.load(config.asset,gltf=>{
  if(disposed){gltf.scene.traverse(obj=>{obj.geometry?.dispose();if(obj.material){(Array.isArray(obj.material)?obj.material:[obj.material]).forEach(m=>m.dispose());}});return;}
  // A wrapper preserves each imported asset's own scale/orientation transforms.
  model=new THREE.Group();model.add(gltf.scene);
  for(const name of config.exclude_nodes||[]){const node=model.getObjectByName(name);if(node){node.geometry?.dispose();if(node.material&&!Array.isArray(node.material))node.material.dispose();node.removeFromParent();}}
  const finishes=new Map();
  model.traverse(obj=>{if(obj.isMesh){
   const replace=source=>{if(!finishes.has(source))finishes.set(source,finishCarMaterial(source,config,vehicle?.color||"#245673"));return finishes.get(source);};
   obj.material=Array.isArray(obj.material)?obj.material.map(replace):replace(obj.material);
   const materials=Array.isArray(obj.material)?obj.material:[obj.material];
   obj.castShadow=!materials.every(material=>material.transmission>.5);obj.receiveShadow=true;
  }});
  finishes.forEach((replacement,original)=>{if(replacement!==original)original.dispose();});
  // Bake imported transforms before scaling the wrapper to showroom size.
  batchStaticMeshes(model);
  const box=new THREE.Box3().setFromObject(model,true),size=box.getSize(new THREE.Vector3()),center=box.getCenter(new THREE.Vector3());
  const scale=4.7/Math.max(size.x,size.z);model.scale.setScalar(scale);model.position.set(-center.x*scale,-box.min.y*scale,-center.z*scale);
  // Align the ellipse with the model's long axis.
  if(size.z>size.x)contact.rotation.z=Math.PI/2;
  scene.add(model);
  const framedBox=new THREE.Box3().setFromObject(model,true);
  frameRadius=framedBox.getBoundingSphere(new THREE.Sphere()).radius*1.05;
  const offset=camera.position.clone().sub(controls.target);
  controls.target.set(0,framedBox.getSize(new THREE.Vector3()).y*.48,0);
  camera.position.copy(controls.target).add(offset);resize();
  element.classList.remove('viewer-fallback');element.classList.add('viewer-ready');loading.remove();setEnabled(true);
  element.dispatchEvent(new CustomEvent('viewer-ready',{bubbles:true}));
 },progress=>{if(disposed||!loading.isConnected)return;loading.textContent=progress.total?`Loading ${title} · ${Math.round(progress.loaded/progress.total*100)}%`:`Loading ${title}…`;},()=>showFallback(`${title} · 3D could not load. Refresh to retry.`));
 const resize=()=>{
  if(disposed)return;const width=element.clientWidth,height=element.clientHeight;if(!width||!height)return;
  renderer.setSize(width,height);camera.aspect=width/height;camera.updateProjectionMatrix();
  const limitingFov=2*Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov)/2)*Math.min(camera.aspect,1));
  const previousDistance=homeDistance;homeDistance=frameRadius/Math.sin(limitingFov/2);
  const offset=camera.position.clone().sub(controls.target).multiplyScalar(homeDistance/previousDistance);
  camera.position.copy(controls.target).add(offset);controls.maxDistance=homeDistance*1.7;controls.update();
 };
 const observer=new ResizeObserver(resize);observer.observe(element);resize();
 function sync(){buttons.toggle.innerHTML=icon(controls.autoRotate?'pause':'play');buttons.toggle.setAttribute('aria-label',controls.autoRotate?'Pause automatic rotation':'Start automatic rotation');buttons.toggle.setAttribute('aria-pressed',String(controls.autoRotate));}
 function rotate(direction){controls.autoRotate=false;const offset=camera.position.clone().sub(controls.target);offset.applyAxisAngle(new THREE.Vector3(0,1,0),direction*Math.PI/8);camera.position.copy(controls.target).add(offset);controls.update();sync();}
 buttons.left.onclick=()=>rotate(-1);buttons.right.onclick=()=>rotate(1);
 buttons.toggle.onclick=()=>{controls.autoRotate=!controls.autoRotate;sync();};
 buttons.reset.onclick=()=>{camera.position.copy(homeDirection).multiplyScalar(homeDistance).add(controls.target);controls.update();};
 renderer.domElement.addEventListener('keydown',event=>{if(event.key==='ArrowLeft'||event.key==='ArrowRight'){event.preventDefault();rotate(event.key==='ArrowLeft'?-1:1);}});
 controls.addEventListener('start',()=>{controls.autoRotate=false;sync();});sync();
 const clock=new THREE.Clock();
 function loop(){if(disposed)return;animation=requestAnimationFrame(loop);const delta=Math.min(clock.getDelta(),.05);if(!document.hidden&&!element.classList.contains('viewer-fallback')){controls.update(delta);renderer.render(scene,camera);}}
 loop();
 renderer.domElement.addEventListener('webglcontextlost',event=>{event.preventDefault();showFallback('3D view paused by your browser. Refresh to restore it.');});
 return {dispose(){if(disposed)return;disposed=true;cancelAnimationFrame(animation);observer.disconnect();controls.dispose();draco.dispose();const materials=new Set(),textures=new Set([contactTexture]);scene.traverse(obj=>{obj.geometry?.dispose();if(obj.material)(Array.isArray(obj.material)?obj.material:[obj.material]).forEach(material=>materials.add(material));});materials.forEach(material=>{Object.values(material).forEach(value=>{if(value?.isTexture)textures.add(value);});material.dispose();});textures.forEach(texture=>texture.dispose());environment?.dispose();renderer.dispose();renderer.forceContextLoss();renderer.domElement.remove();}};
}
