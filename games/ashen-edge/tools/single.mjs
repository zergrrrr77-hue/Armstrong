// dist/를 외부 파일이 없는 HTML 하나로 합친다: npm run single → dist/ashen-edge.html
import { readFileSync, writeFileSync } from 'node:fs';
let html = readFileSync('dist/index.html', 'utf8');
const read = p => readFileSync('dist/' + p.replace(/^\.\//, ''), 'utf8');
let script = '';
html = html.replace(/<script[^>]*src="([^"]+)"[^>]*><\/script>/, (_, p) => { script = `<script type="module">${read(p).replaceAll('</script', '<\\/script')}</script>`; return ''; });
html = html.replace(/<link rel="stylesheet"[^>]*href="([^"]+)"[^>]*>/, (_, p) => `<style>${read(p)}</style>`);
html = html.replace('</body>', () => script + '</body>');
if (!script || /(src|href)="\.\//.test(html.split('<script')[0])) throw new Error('합치지 못한 파일이 남아 있습니다');
writeFileSync('dist/ashen-edge.html', html);
