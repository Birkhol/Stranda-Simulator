export class Input {
  keys = new Set<string>(); private hit = new Set<string>(); mx = 0; my = 0; locked = false; enabled = true;
  constructor(private el: HTMLElement) {
    addEventListener('keydown', (e) => { if ((e.target as HTMLElement).matches?.('input,select')) return; if (!e.repeat) { this.keys.add(e.code); this.hit.add(e.code); } if (this.locked && (e.code === 'Space' || e.code === 'Tab' || e.code.startsWith('Arrow') || (e.ctrlKey && e.code !== 'KeyR'))) e.preventDefault(); });
    addEventListener('keyup', (e) => this.keys.delete(e.code)); addEventListener('blur', () => this.keys.clear()); /* mouse buttons count as keys Mouse0 to Mouse2 while the pointer is held */ el.addEventListener('mousedown', (e) => { if (!this.locked) return; this.keys.add('Mouse' + e.button); this.hit.add('Mouse' + e.button); }); addEventListener('mouseup', (e) => this.keys.delete('Mouse' + e.button)); el.addEventListener('contextmenu', (e) => e.preventDefault()); document.addEventListener('mousemove', (e) => { if (this.locked) { this.mx += e.movementX; this.my += e.movementY; } }); document.addEventListener('pointerlockchange', () => { this.locked = document.pointerLockElement === this.el; if (!this.locked) this.keys.clear(); });
  }
  lock() { try { const p = this.el.requestPointerLock() as any; p?.catch?.(() => {}); } catch { /* needs a user gesture */ } }
  down(...k: string[]) { return this.enabled && k.some((c) => this.keys.has(c)); }
  pressed(k: string) { return this.enabled && this.hit.has(k); }
  axis(n: string[], p: string[]) { return (this.down(...p) ? 1 : 0) - (this.down(...n) ? 1 : 0); }
  end() { this.hit.clear(); this.mx = this.my = 0; }
}
