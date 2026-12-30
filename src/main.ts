import { Game } from './game';
const g = new Game(document.getElementById('view') as HTMLCanvasElement, document.getElementById('ui')!);
(window as any).game = g; g.start().catch((e) => { console.error(e); const s = document.querySelector('#load small'); if (s) s.textContent = `Could not start: ${e.message ?? e}`; (window as any).gameError = String(e?.stack ?? e); });
