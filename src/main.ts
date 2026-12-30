import { Game } from './game';
const g = new Game(document.getElementById('view') as HTMLCanvasElement, document.getElementById('ui')!);
(window as any).game = g; g.start().catch((e) => { console.error(e); const s = document.querySelector('#load small'); if (s) s.textContent = `Could not start: ${e.message ?? e}`; (window as any).gameError = String(e?.stack ?? e); });
// When the page is reloaded or left, give the memory back at once: otherwise the old game and the new one are in memory together for a while.
addEventListener('pagehide', () => { try { void (g.play as any)?.sound?.ctx?.close?.(); g.r.setAnimationLoop(null); for (const o of [...g.scene.children]) o.removeFromParent(); g.r.forceContextLoss(); g.r.dispose(); g.canvas.width = g.canvas.height = 1; for (const k of Object.keys(g)) delete (g as any)[k]; } catch { /* half loaded */ } });
addEventListener('pageshow', (e) => { if (e.persisted) location.reload(); });
