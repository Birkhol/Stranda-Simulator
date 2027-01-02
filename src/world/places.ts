import * as THREE from 'three';
import { Heightfield } from './heightfield'; import { Physics } from '../physics/physics';
import { Esso } from './esso'; import { Schools } from './schools'; import { Svemorka } from './svemorka'; import { Grilstad } from './grilstad'; import { Garden } from './garden'; import { Roalden } from './roalden'; import { Tegane } from './tegane';
/** Places modelled by hand after pictures; each is left out of the picture when it is too far away to be made out. */
export class Places {
  group = new THREE.Group(); private at: { o: THREE.Object3D; c: THREE.Vector3; r: number }[] = [];
  constructor(private hf: Heightfield, private ph: Physics) {}
  build() { const add = (k: { build(): void; group: THREE.Group }, far: number) => { k.build(); const b = new THREE.Box3().setFromObject(k.group), c = b.getCenter(new THREE.Vector3()); this.at.push({ o: k.group, c, r: far + b.getSize(new THREE.Vector3()).length() / 2 }); this.group.add(k.group); }; const h = this.hf, p = this.ph; add(new Esso(h, p, 'es'), 1500); add(new Schools(h, p, 'sk'), 3000); add(new Svemorka(h, p, 'sv'), 4000); add(new Grilstad(h, p, 'gr'), 3000); add(new Garden(h, p, 'ga'), 1200); add(new Roalden(h, p, 'ro'), 3500); add(new Tegane(h, p, 'te'), 1500); }
  update(eye: THREE.Vector3) { for (const a of this.at) a.o.visible = a.c.distanceToSquared(eye) < a.r * a.r; }
}
