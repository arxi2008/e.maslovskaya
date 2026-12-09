/**
 * build.js — встраивает css/styles.css прямо в index.html.
 *
 * Зачем: страница одна, и один запрос вместо двух заметно ускоряет
 * первую отрисовку на мобильном интернете (Lighthouse: render-blocking).
 * Правим стили в css/styles.css, потом запускаем:  node build.js
 */
'use strict';

const fs = require('node:fs');
const path = require('node:path');

const ROOT = __dirname;
const HTML = path.join(ROOT, 'index.html');
const CSS = path.join(ROOT, 'css', 'styles.css');

const START = '<!-- STYLES:BUILD:START -->';
const END = '<!-- STYLES:BUILD:END -->';

const lightMinify = (css) =>
  css
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/\s*([{}:;,>~+])\s*/g, '$1')
    .replace(/;}/g, '}')
    .replace(/\s+/g, ' ')
    .trim();

const css = fs.readFileSync(CSS, 'utf8');
const minified = lightMinify(css);
let html = fs.readFileSync(HTML, 'utf8');

const block = START + '\n<style>\n' + minified + '\n</style>\n' + END;

if (html.includes(START) && html.includes(END)) {
  const from = html.indexOf(START);
  const to = html.indexOf(END) + END.length;
  html = html.slice(0, from) + block + html.slice(to);
} else {
  html = html.replace('<link rel="stylesheet" href="css/styles.css">', block);
}

fs.writeFileSync(HTML, html);

const kb = (n) => (n / 1024).toFixed(1) + ' КБ';
console.log('CSS встроен в index.html');
console.log('  исходный CSS:  ' + kb(Buffer.byteLength(css)));
console.log('  минифицирован: ' + kb(Buffer.byteLength(minified)));
console.log('  index.html:    ' + kb(Buffer.byteLength(html)));
