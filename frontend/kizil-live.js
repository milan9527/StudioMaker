'use strict';

// Metres, +Z into the chamber. Each stop is [seconds, x, y, z, yaw, pitch, magnification].
const tourDuration = 84;
const halfPi = Math.PI / 2;
function route([radius, depth, height, eye, aim, base, tx, tz, size]) {
  const z = Math.max(.12*depth, Math.min(depth*.37, tz-size*.86));
  const near = Math.max(z, Math.min(depth*.47, tz-size*.68));
  const center = depth * .5;
  const standing = aim > 1.1*size;
  const side = Math.min(radius * .32, .56);
  const face = (at, distance, scale) => [
    at, 0, eye, distance, Math.atan2(tx, tz - distance),
    Math.atan2(aim - eye + size * (at >= 15 ? (standing ? .33 : .23) : standing ? -.08 : 0), Math.hypot(tz - distance, tx)), scale
  ];
  const wide = size ? Math.min(1.12, Math.max(.78, (tz - z) / size * .83)) : 1.03;
  const detail = size ? Math.min(2.7, Math.max(1.08, (tz - near) / size * 1.96)) : 1.48;
  const wall = Math.atan2(base * .46 - eye, radius - side);
  const wallZoom = Math.max(.9, Math.min(1.64, Math.hypot(radius - side, base * .46 - eye) / base * 1.7));
  const tilt = Math.min(.68, Math.atan2(base * .74 - eye, radius));
  return [
    face(0, -.95, 1), face(8, z, wide), face(10, z, wide),
    face(15, near, detail), face(18, near, detail),
    [25, 0, eye, z, -1.33, tilt * .45, 1],
    [30, -side, eye, center, -halfPi, wall, wallZoom],
    [34, -side, eye, center, -1.73, wall + .05, 1.62],
    [39, 0, eye, z, -1.51, tilt + .34, 1.02],
    [46, 0, eye, z, 0, halfPi, 1.14],
    [49, 0, eye, center, 0, halfPi, 1.35],
    [56, 0, eye, center, 1.4, tilt + .25, 1],
    [61, side, eye, center, halfPi, wall, wallZoom],
    [65, side, eye, center, 1.73, wall + .05, 1.62],
    [72, 0, eye, z, Math.PI, 0, 1],
    [75, 0, eye, z, Math.PI, 0, 1],
    [80, 0, eye, z, Math.PI, -halfPi, 1],
    [84, 0, eye, center, Math.PI, 0, 1]
  ];
}

function interpolate(a, b, t) {
  const s = t * t * (3 - 2 * t);
  return a.map((v, i) => v + (b[i] - v) * s);
}

function guided(path, time) {
  let i = 1;
  while (i < path.length - 1 && path[i][0] < time) i++;
  const a = path[i-1], b = path[i];
  const pose = interpolate(a.slice(1), b.slice(1), (time - a[0]) / (b[0] - a[0]));
  if (time < 8) {
    const step = .013 * Math.sin(Math.PI * time / 8);
    pose[0] += step * Math.sin(time * 4);
    pose[1] += step * Math.sin(time * 8);
  }
  return pose;
}

const tourRoot = '/media/jobs/kizil-reborn-v3/';
const vertexSource = `#version 300 es
layout(location=0) in vec3 position;
layout(location=1) in vec2 st;
layout(location=2) in vec3 light;
uniform vec3 eye;
uniform vec4 angle;
uniform vec2 scale;
out vec2 uv;
out vec3 lighting;
out vec3 world;
void main(){
  vec3 d = position-eye;
  float z = dot(d.zx,angle.xy);
  vec3 q = vec3(d.x*angle.x-d.z*angle.y, d.y*angle.z-z*angle.w, d.y*angle.w+z*angle.z);
  gl_Position = vec4(q.xy*scale, q.z*1.0002-.020, q.z);
  uv=st; lighting=light; world=position;
}`;

const fragmentSource = `#version 300 es
precision highp float;
uniform sampler2D surface;
uniform vec2 screen;
uniform float gain;
uniform float time;
uniform vec3 lamps[4];
uniform int lampCount;
in vec2 uv;
in vec3 lighting;
in vec3 world;
out vec4 result;
void main(){
  vec4 paint=texture(surface,uv);
  if(paint.a<.5) discard;
  vec2 d=gl_FragCoord.xy*screen-1.;
  vec3 rgb=paint.rgb*lighting*gain*(1.09-.18*dot(d,d));
  for(int i=0;i<lampCount;i++){
    vec3 v=world-lamps[i];
    float f=.06*sin(time*11.+float(i))+.04*sin(time*17.);
    float r=dot(v,v);
    rgb*=1.+f/(1.+9.*r);
    rgb+=vec3(1.,.47,.09)*(.6+f)/(1.+550.*r);
  }
  result=vec4(mix(rgb,1.-.0775/max(rgb-.443,vec3(.277)),greaterThan(rgb,vec3(.72))),1.);
}`;

// See walk.cpp LIVE export. Each material has a delta-encoded index stream.
function unpack(data) {
  const header = new Float32Array(data, 0, 12);
  const [, , , , , , , , , vertices, count, lampCount] = header;
  const lamps = new Float32Array(data, 48, lampCount*3);
  const points = new Float32Array(data, 48 + lamps.byteLength, vertices*8);
  let offset = points.byteOffset + points.byteLength;
  const groups = [];
  for (let j = 0; j < count; j++) {
    const [id, length] = new Int32Array(data, offset, 2);
    const indices = new Uint32Array(data, offset + 8, length);
    for (let k = 1; k < length; k++) indices[k] += indices[k-1];
    groups.push({id, indices});
    offset += 8 + indices.byteLength;
  }
  return {path:route(header), lamps, points, groups};
}

async function asset(name, signal) {
  const response = await fetch(tourRoot + name, {signal});
  if (!response.ok) throw new Error(name + ' HTTP ' + response.status);
  return response;
}

class Chamber {
  constructor(canvas) {
    const gl = this.gl = canvas.getContext('webgl2', {alpha:false, antialias:true});
    if (!gl) throw new Error('WebGL 2 unavailable');
    const program = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER,vertexSource],[gl.FRAGMENT_SHADER,fragmentSource]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, src);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
      gl.deleteShader(shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      throw new Error(gl.getProgramInfoLog(program));
    }
    gl.useProgram(program);
    this.u = {};
    for (const name of ['eye','angle','scale','screen','gain','time','lamps','lampCount']) {
      this.u[name] = gl.getUniformLocation(program,name);
    }
    this.aniso = gl.getExtension('EXT_texture_filter_anisotropic');
    this.textures = new Map();
    gl.enable(gl.DEPTH_TEST);
    gl.clearColor(.79,.91,.97,1);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    [3,2,3].forEach((n,i) => {
      gl.vertexAttribPointer(i,n,gl.FLOAT,false,32,[0,12,20][i]);
      gl.enableVertexAttribArray(i);
    });
    this.buffers = [];
  }

  async texture(id, signal) {
    if (this.textures.has(id)) return;
    const gl = this.gl;
    let image;
    if (id >= 0) {
      const response = await asset('surfaces/'+id+'.webp',signal);
      image = await createImageBitmap(await response.blob());
    }
    if (signal.aborted) return image?.close();
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D,texture);
    if (image) {
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
      image.close();
    } else {
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4).fill(255));
    }
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
    const ext = this.aniso;
    if (ext) gl.texParameterf(gl.TEXTURE_2D,ext.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(4,gl.getParameter(ext.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
    this.textures.set(id,texture);
  }

  async load(index,signal) {
    const gl = this.gl;
    const response = await asset('mesh/'+index+'.bin',signal);
    let data = await response.arrayBuffer();
    // Static local servers may omit Content-Encoding.
    if (new DataView(data).getUint16(0) === 0x1f8b) {
      data = await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    }
    if (signal.aborted) return;
    const {points,groups,path,lamps} = unpack(data);
    for (const [id,texture] of this.textures) {
      if (!groups.some(g=>g.id===id)) {
        gl.deleteTexture(texture);
        this.textures.delete(id);
      }
    }
    await Promise.all(groups.map(g => this.texture(g.id,signal)));
    if (signal.aborted) return;
    gl.bufferData(gl.ARRAY_BUFFER,points,gl.STATIC_DRAW);
    this.groups = groups.map(({id,indices},i) => {
      const buffer = this.buffers[i] ||= gl.createBuffer();
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,buffer);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,indices,gl.STATIC_DRAW);
      return {id,buffer,count:indices.length};
    });
    gl.uniform1i(this.u.lampCount,Math.min(4,lamps.length/3));
    if (lamps.length) gl.uniform3fv(this.u.lamps,lamps.subarray(0,12));
    return path;
  }

  draw([x,y,z,heading,tilt,scale],time) {
    const {gl,u} = this;
    const canvas = gl.canvas;
    const ratio = Math.min(devicePixelRatio,2,Math.sqrt(3000000/(canvas.clientWidth*canvas.clientHeight)));
    const w = Math.round(canvas.clientWidth*ratio), h = Math.round(canvas.clientHeight*ratio);
    if (!(w && h)) return;
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width=w;
      canvas.height=h;
    }
    gl.viewport(0,0,w,h);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    const f = Math.max(w*.45,h*.54)*scale;
    gl.uniform3f(u.eye,x,y,z);
    gl.uniform4f(u.angle,Math.cos(heading),Math.sin(heading),Math.cos(tilt),Math.sin(tilt));
    gl.uniform2f(u.scale,2*f/w,2*f/h);
    gl.uniform2f(u.screen,2/w,2/h);
    gl.uniform1f(u.time,time);
    for (const {id,buffer,count} of this.groups) {
      gl.uniform1f(u.gain,id>=15 ? 1.38 : 1);
      gl.bindTexture(gl.TEXTURE_2D,this.textures.get(id));
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,buffer);
      gl.drawElements(gl.TRIANGLES,count,gl.UNSIGNED_INT,0);
    }
  }
}
