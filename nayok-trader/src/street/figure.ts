import { cross, unit, type M4, type V3 } from './mat.ts';

/** Bones per figure; the order is fixed by art/rig.py. */
export const BONES = 16;
/** Same light as art/kit.py. */
const SUN = unit([-0.78, -0.34, 1]);
const EYE = unit([-1, -1, Math.SQRT2 * Math.tan(Math.PI / 6)]);
const RIGHT: V3 = [Math.SQRT1_2, -Math.SQRT1_2, 0];
const UP = cross(EYE, RIGHT);
const SHADOW = 512;

export interface Mesh { data: ArrayBuffer; skin: TexImageSource | { width: number; height: number; pixels: Uint8Array } }
/** Picture box in scene pixels around the figure's feet. */
export const BOX = { x: -110, y: -300, w: 260, h: 340 };

const SKIN = `
attribute vec3 p; attribute vec3 n; attribute vec4 b; attribute vec2 u;
uniform mat4 bones[${BONES}]; uniform vec3 vx, vy, vz; uniform vec4 fit;
varying vec3 at, nor, ax, ay, az; varying vec2 uv;
void main() {
  vec3 q = p * ${(32767 / 12000).toFixed(7)};
  mat4 m = bones[int(b.x + .5)] * (1. - b.z / 255.) + bones[int(b.y + .5)] * (b.z / 255.);
  at = (m * vec4(q, 1.)).xyz; nor = mat3(m[0].xyz, m[1].xyz, m[2].xyz) * n; ax = m[0].xyz; ay = m[1].xyz; az = m[2].xyz; uv = u;
  gl_Position = vec4(dot(at, vx) * fit.x + fit.z, dot(at, vy) * fit.y + fit.w, -dot(at, vz) * .25, 1.);
}`;
const PACK = `precision highp float; varying vec3 at, nor; varying vec2 uv;
void main() { float d = clamp(gl_FragCoord.z, 0., .9999); vec4 e = fract(d * vec4(1., 255., 65025., 0.)); e -= e.yzww * vec4(1. / 255., 1. / 255., 0., 0.); gl_FragColor = vec4(e.xyz, 1.); }`;
const LIGHT = `precision highp float; const vec3 eye = vec3(${EYE.map((v) => v.toFixed(5)).join()}); varying vec3 at, nor, ax, ay, az; varying vec2 uv;
uniform sampler2D skin, dark; uniform vec3 sx, sy, sz; uniform vec4 sfit; uniform float ground;
float shade(vec3 w, float bias, float r) {
  vec3 q = vec3(dot(w, sx) * sfit.x + sfit.z, dot(w, sy) * sfit.y + sfit.w, -dot(w, sz) * .25) * .5 + .5; float s = 0.;
  for (int i = 0; i < 16; i++) {
    float a = float(i) * 2.39996, k = sqrt((float(i) + .5) / 16.) * r;
    vec3 c = texture2D(dark, q.xy + vec2(cos(a), sin(a)) * k).rgb;
    s += step(q.z - bias, dot(c, vec3(1., 1. / 255., 1. / 65025.)));
  }
  return s / 16.;
}
void main() {
  if (ground > .5) { gl_FragColor = vec4(0., 0., 0., (1. - shade(at, .002, .012)) * .58); return; }
  float u = uv.x / 3.; vec3 t = texture2D(skin, vec2(u + 2. / 3., uv.y)).rgb * 2. - 1., base = pow(texture2D(skin, vec2(u, uv.y)).rgb, vec3(2.2));
  vec3 smoothed = normalize(nor), n = normalize(ax * t.x + ay * t.y + az * t.z);
  smoothed *= sign(dot(smoothed, eye) + 1e-4); n *= sign(dot(n, smoothed) + 1e-4); n = normalize(n + smoothed * .15); float open = texture2D(skin, vec2(u + 1. / 3., uv.y)).r;
  open = .3 + .7 * open;
  float sun = max(dot(n, sz), 0.) * shade(at + smoothed * .012, .003, .005);
  vec3 sky = .75 * vec3(.62, .72, .82) * open * (.86 + .14 * n.z), c = base * (1.273 * sun * vec3(1., .91, .76) + sky) + .05 * sky + .012 * sun;
  gl_FragColor = vec4(pow(c * .933, vec3(1. / 2.2)), 1.);
}`;
const NORMAL = `precision highp float; varying vec3 nor; const vec3 eye = vec3(${EYE.map((v) => v.toFixed(5)).join()});
void main() { vec3 n = normalize(nor); gl_FragColor = vec4(n * sign(dot(n, eye) + 1e-4) * .5 + .5, 1.); }`;
const FULL = 'attribute vec2 p; varying vec2 uv; void main() { uv = p * .5 + .5; gl_Position = vec4(p, 0., 1.); }';
/** The soft dark edges and slight fading that art/post.py gives every other picture. */
const POST = `precision highp float; varying vec2 uv; uniform sampler2D colour, normal; uniform vec2 px;
vec3 g(vec2 o) { return texture2D(normal, uv + o * px).rgb; }
vec3 soft(vec2 o) { return g(o) * .4 + (g(o + vec2(.7, 0.)) + g(o - vec2(.7, 0.)) + g(o + vec2(0., .7)) + g(o - vec2(0., .7))) * .15; }
void main() {
  vec3 a = abs(soft(vec2(1., 0.)) - soft(vec2(-1., 0.))), b = abs(soft(vec2(0., 1.)) - soft(vec2(0., -1.)));
  float gx = max(a.r, max(a.g, a.b)), gy = max(b.r, max(b.g, b.b)), e = clamp((length(vec2(gx, gy)) - .12) * 1.5, 0., 1.) * .55;
  vec4 c = texture2D(colour, uv); vec3 q = c.a > 0. ? c.rgb / c.a : vec3(0.);
  q = mix(q, vec3(.1, .08, .06), e); float m = (q.r + q.g + q.b) / 3.; q = clamp(m + (q - m) * .92, 0., 1.);
  gl_FragColor = vec4(q * c.a, c.a);
}`;

/** Draws one posed figure with its shadow on a small transparent canvas that the street then uses like any other picture. */
export class FigurePainter {
  private readonly gl: WebGLRenderingContext;
  private readonly programs: Record<'dark' | 'light' | 'normal' | 'post', WebGLProgram>;
  private readonly count: number;
  private readonly mesh: WebGLBuffer;
  private readonly index: WebGLBuffer;
  private readonly quad: WebGLBuffer;
  private readonly floor: WebGLBuffer;
  private readonly skin: WebGLTexture;
  private readonly dark: Target;
  private colour: Target | null = null;
  private normal: Target | null = null;

  constructor(gl: WebGLRenderingContext, mesh: Mesh) {
    this.gl = gl;
    this.programs = { dark: this.link(SKIN, PACK), light: this.link(SKIN, LIGHT), normal: this.link(SKIN, NORMAL), post: this.link(FULL, POST) };
    const head = new Uint32Array(mesh.data, 0, 2), verts = head[0]!;
    this.count = head[1]!;
    this.mesh = this.buffer(gl.ARRAY_BUFFER, new Uint8Array(mesh.data, 8, verts * STRIDE));
    this.index = this.buffer(gl.ELEMENT_ARRAY_BUFFER, new Uint8Array(mesh.data, 8 + verts * STRIDE, this.count * 2));
    this.quad = this.buffer(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]));
    const f = new DataView(new ArrayBuffer(4 * STRIDE));
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([x, y], i) => { f.setInt16(i * STRIDE, x! * 32767, true); f.setInt16(i * STRIDE + 2, y! * 32767, true); f.setInt8(i * STRIDE + 8, 127); });
    this.floor = this.buffer(gl.ARRAY_BUFFER, new Uint8Array(f.buffer));
    this.skin = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, this.skin);
    const s = mesh.skin;
    if ('pixels' in s) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, s.width, s.height, 0, gl.RGBA, gl.UNSIGNED_BYTE, s.pixels);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, s);
    this.filter(gl.LINEAR);
    this.dark = this.target(SHADOW, SHADOW, gl.NEAREST);
  }

  /** `density` is output pixels per scene pixel. Returns the size drawn, bottom-left aligned in the drawing buffer. */
  paint(bones: readonly M4[], density: number): { w: number; h: number } {
    const gl = this.gl, w = Math.round(BOX.w * density), h = Math.round(BOX.h * density), W = w * 2, H = h * 2;
    if (this.colour?.w !== W || this.colour.h !== H) {
      for (const t of [this.colour, this.normal]) if (t) { gl.deleteTexture(t.texture); gl.deleteFramebuffer(t.frame); gl.deleteRenderbuffer(t.depth); }
      this.colour = this.target(W, H, gl.LINEAR);
      this.normal = this.target(W, H, gl.LINEAR);
    }
    const all = new Float32Array(BONES * 16);
    bones.forEach((b, i) => all.set(b, i * 16));
    const still = new Float32Array(BONES * 16);
    // The floor plate reuses the figure shader: one bone, 2.4 m to each side.
    const k = (2.4 * 12000) / 32767;
    for (let i = 0; i < BONES; i++) still.set([k, 0, 0, 0, 0, k, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], i * 16);
    const sx = unit(cross([0, 0, 1], SUN)), sy = cross(SUN, sx), sfit = [0.72, 0.72, 0, -0.72 * 1.05 * sy[2]] as const;
    const ppu = 150, fit = [(2 * ppu) / BOX.w, (2 * ppu) / BOX.h, (-2 * (BOX.x + BOX.w / 2)) / BOX.w, (2 * (BOX.y + BOX.h / 2)) / BOX.h] as const;

    gl.enable(gl.DEPTH_TEST);
    gl.disable(gl.BLEND);
    this.begin(this.dark, 1);
    this.figure(this.programs.dark, all, sx, sy, SUN, sfit);
    this.begin(this.colour, 0);
    const p = this.programs.light;
    gl.useProgram(p);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.dark.texture);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.skin);
    gl.uniform1i(gl.getUniformLocation(p, 'skin'), 0);
    gl.uniform1i(gl.getUniformLocation(p, 'dark'), 1);
    gl.uniform3fv(gl.getUniformLocation(p, 'sx'), sx); gl.uniform3fv(gl.getUniformLocation(p, 'sy'), sy); gl.uniform3fv(gl.getUniformLocation(p, 'sz'), SUN);
    gl.uniform4fv(gl.getUniformLocation(p, 'sfit'), sfit);
    gl.uniform1f(gl.getUniformLocation(p, 'ground'), 1);
    this.figure(p, still, RIGHT, UP, EYE, fit, this.floor);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.uniform1f(gl.getUniformLocation(p, 'ground'), 0);
    this.figure(p, all, RIGHT, UP, EYE, fit);
    this.begin(this.normal!, 0);
    this.figure(this.programs.normal, all, RIGHT, UP, EYE, fit);

    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, w, h);
    gl.disable(gl.DEPTH_TEST);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    const q = this.programs.post;
    gl.useProgram(q);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.normal!.texture);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.colour.texture);
    gl.uniform1i(gl.getUniformLocation(q, 'colour'), 0);
    gl.uniform1i(gl.getUniformLocation(q, 'normal'), 1);
    gl.uniform2f(gl.getUniformLocation(q, 'px'), 1 / BOX.w, 1 / BOX.h);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    for (let i = 0; i < 4; i++) gl.disableVertexAttribArray(i);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    return { w, h };
  }

  private begin(t: Target, clear: number): void {
    const gl = this.gl;
    gl.bindFramebuffer(gl.FRAMEBUFFER, t.frame);
    gl.viewport(0, 0, t.w, t.h);
    gl.clearColor(clear, clear, clear, clear);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  }

  private figure(p: WebGLProgram, bones: Float32Array, x: V3, y: V3, z: V3, fit: readonly number[], floor?: WebGLBuffer): void {
    const gl = this.gl;
    gl.useProgram(p);
    gl.uniformMatrix4fv(gl.getUniformLocation(p, 'bones[0]'), false, bones);
    gl.uniform3fv(gl.getUniformLocation(p, 'vx'), x); gl.uniform3fv(gl.getUniformLocation(p, 'vy'), y); gl.uniform3fv(gl.getUniformLocation(p, 'vz'), z);
    gl.uniform4fv(gl.getUniformLocation(p, 'fit'), fit);
    gl.bindBuffer(gl.ARRAY_BUFFER, floor ?? this.mesh);
    for (let i = 0; i < 4; i++) gl.enableVertexAttribArray(i);
    gl.vertexAttribPointer(0, 3, gl.SHORT, true, STRIDE, 0);
    gl.vertexAttribPointer(1, 3, gl.BYTE, true, STRIDE, 6);
    gl.vertexAttribPointer(2, 4, gl.UNSIGNED_BYTE, false, STRIDE, 9);
    gl.vertexAttribPointer(3, 2, gl.UNSIGNED_SHORT, true, STRIDE, 14);
    if (floor) return gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.index);
    gl.drawElements(gl.TRIANGLES, this.count, gl.UNSIGNED_SHORT, 0);
  }

  private link(vertex: string, fragment: string): WebGLProgram {
    const gl = this.gl, p = gl.createProgram()!;
    for (const [kind, src] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]] as const) {
      const s = gl.createShader(kind)!;
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) ?? 'shader');
      gl.attachShader(p, s);
    }
    ['p', 'n', 'b', 'u'].forEach((name, i) => gl.bindAttribLocation(p, i, name));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) ?? 'link');
    return p;
  }

  private buffer(kind: number, data: ArrayBufferView<ArrayBuffer>): WebGLBuffer {
    const b = this.gl.createBuffer()!;
    this.gl.bindBuffer(kind, b);
    this.gl.bufferData(kind, data, this.gl.STATIC_DRAW);
    return b;
  }

  private filter(f: number): void {
    const gl = this.gl;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, f);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, f);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  }

  private target(w: number, h: number, f: number): Target {
    const gl = this.gl, texture = gl.createTexture()!, frame = gl.createFramebuffer()!, depth = gl.createRenderbuffer()!;
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    this.filter(f);
    gl.bindRenderbuffer(gl.RENDERBUFFER, depth);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, w, h);
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, depth);
    return { w, h, texture, frame, depth };
  }
}

const STRIDE = 18;
interface Target { w: number; h: number; texture: WebGLTexture; frame: WebGLFramebuffer; depth: WebGLRenderbuffer }
