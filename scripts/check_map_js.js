// Minimal DOM stub to execute the generated map script in Node and catch runtime errors.
const fs = require('fs');
const vm = require('vm');
const file = process.argv[2];
const html = fs.readFileSync(file, 'utf8');
const js = html.match(/<script>([\s\S]*?)<\/script>/)[1];

function makeEl(tag) {
  const el = {
    tagName: tag, children: [], attrs: {}, style: {}, dataset: {}, textContent: '',
    innerHTML: '', checked: true, value: '',
    appendChild(c) { this.children.push(c); return c; },
    insertAdjacentHTML(pos, s) { this.innerHTML += s; },
    setAttribute(k, v) { this.attrs[k] = v; },
    addEventListener() {},
    querySelectorAll() { return []; },
    getBoundingClientRect() { return { left: 0, top: 0, width: 470, height: 580 }; },
    setPointerCapture() {},
    classList: { add() {}, remove() {} },
  };
  return el;
}
const nodes = {};
const document = {
  getElementById(id) { return nodes[id] || (nodes[id] = makeEl('div')); },
  createElementNS(ns, tag) { return makeEl(tag); },
  createElement(tag) { return makeEl(tag); },
  querySelectorAll() { return []; },
};
vm.runInNewContext(js, { document, console, Math, Set, Object, Array, String, Number, JSON }, { timeout: 15000 });
console.log('JS init OK;', nodes.pts.children.length, 'point nodes,',
  nodes.base.children.length, 'base nodes; shown:', nodes.shown.textContent);
