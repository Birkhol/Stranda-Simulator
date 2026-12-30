import * as THREE from 'three';
export const BASE = import.meta.env.BASE_URL + 'world/';
export const progress = { total: 0, done: 0, on: (_: number, __: string) => {} };
export async function track<T>(label: string, p: Promise<T>): Promise<T> { progress.total++; const r = await p; progress.done++; progress.on(progress.done / progress.total, label); return r; }
export const json = <T = any>(f: string): Promise<T> => track(f, fetch(BASE + f).then((r) => { if (!r.ok) throw new Error(f); return r.json(); }));
export const bin = (f: string): Promise<ArrayBuffer> => track(f, fetch(BASE + f).then((r) => { if (!r.ok) throw new Error(f); return r.arrayBuffer(); }));
export async function bitmap(url: string): Promise<ImageBitmap> {
  const r = await fetch(url); if (!r.ok) throw new Error(url);
  return createImageBitmap(await r.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
}
/** Raw RGBA bytes read back through WebGL, which (unlike canvas 2D) never alters values. */
export async function pixels(url: string, gl: WebGL2RenderingContext) {
  const b = await bitmap(url), t = gl.createTexture(), f = gl.createFramebuffer(), d = new Uint8Array(b.width * b.height * 4);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
  gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, b); gl.bindFramebuffer(gl.FRAMEBUFFER, f);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); gl.readPixels(0, 0, b.width, b.height, gl.RGBA, gl.UNSIGNED_BYTE, d);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.deleteFramebuffer(f); gl.deleteTexture(t); const w = b.width, h = b.height; b.close(); return { d, w, h };
}
export async function tex(url: string, o: { srgb?: boolean; repeat?: boolean; aniso?: number; mips?: boolean } = {}) {
  const t = new THREE.Texture(await bitmap(url)); t.flipY = false; t.colorSpace = o.srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  if (o.repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = o.aniso ?? 8; t.generateMipmaps = o.mips !== false; t.minFilter = o.mips === false ? THREE.LinearFilter : THREE.LinearMipmapLinearFilter; t.needsUpdate = true; return t;
}
/** Maps of the same size stacked in one texture, sent straight to the graphics card without a copy in memory. */
export async function mapStack(files: string[], r: THREE.WebGLRenderer, o: { mips?: boolean } = {}) {
  const b = await Promise.all(files.map((f) => track(f, bitmap(BASE + f)))), n = b[0].width, gl = r.getContext() as WebGL2RenderingContext, t = new THREE.DataArrayTexture(null, n, n, b.length); t.colorSpace = THREE.NoColorSpace; t.minFilter = o.mips === false ? THREE.LinearFilter : THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = o.mips !== false; t.anisotropy = 8; t.source.dataReady = false; t.needsUpdate = true; r.initTexture(t);
  r.state.activeTexture(gl.TEXTURE0); r.state.bindTexture(gl.TEXTURE_2D_ARRAY, (r.properties.get(t) as any).__webglTexture); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
  b.forEach((m, i) => { if (m.width !== n || m.height !== n) throw new Error(files[i]); gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, i, n, n, 1, gl.RGBA, gl.UNSIGNED_BYTE, m); m.close(); }); if (o.mips !== false) gl.generateMipmap(gl.TEXTURE_2D_ARRAY); r.state.unbindTexture(); return t;
}
/** Stack equally sized images into an array texture. */
export async function texArray(urls: string[], size: number, srgb: boolean, alphaFrom?: string[]) {
  const c = document.createElement('canvas'); c.width = c.height = size; const g = c.getContext('2d', { willReadFrequently: true })!, d = new Uint8Array(size * size * 4 * urls.length);
  const im = await Promise.all(urls.map(bitmap)); im.forEach((b, i) => { g.drawImage(b, 0, 0, size, size); d.set(g.getImageData(0, 0, size, size).data, i * size * size * 4); b.close(); });
  if (alphaFrom) (await Promise.all(alphaFrom.map(bitmap))).forEach((b, i) => { g.drawImage(b, 0, 0, size, size); const q = g.getImageData(0, 0, size, size).data, o = i * size * size * 4; for (let k = 0; k < q.length; k += 4) d[o + k + 3] = q[k + 1]; b.close(); });
  const t = new THREE.DataArrayTexture(d, size, size, urls.length); t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t;
}
