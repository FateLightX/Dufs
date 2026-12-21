// Execute luci-app-dufs/dufs.js against minimal LuCI stubs.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const source = await readFile(new URL('../luci-app-dufs/htdocs/luci-static/resources/view/dufs.js', import.meta.url), 'utf8');

String.format = function (fmt, ...args) {
	let i = 0;
	return fmt.replace(/%s/g, () => args[i++]);
};
String.prototype.format = function (...args) {
	return String.format(this, ...args);
};

const created = [];
const pollCallbacks = [];
let mapRenderCalled = false;

class Option {
	constructor(kind, name, title, description) {
		this.kind = kind;
		this.name = name;
		this.title = title;
		this.description = description;
		this.deps = [];
		this.values = [];
		created.push(this);
	}
	depends(a, b) { this.deps.push([a, b]); }
	value(v, label) { this.values.push([v, label]); }
}
Option.prototype.enabled = '1';
Option.prototype.disabled = '0';

const form = {
	Map: class {
		constructor(name, title, description) {
			this.name = name;
			this.sections = [];
			this.options = [];
		}
		section(cls, ...args) {
			const section = {
				cls,
				args,
				options: [],
				option(kind, name, title, description) {
					const o = new Option(kind.name, name, title, description);
					section.options.push(o);
					return o;
				},
			};
			this.sections.push(section);
			return section;
		}
		render() {
			mapRenderCalled = true;
			for (const section of this.sections) {
				if (typeof section.render === 'function')
					section.render();
			}
			return { rendered: true };
		}
	},
	TypedSection: { name: 'TypedSection' },
	NamedSection: { name: 'NamedSection' },
	Flag: { name: 'Flag' },
	Value: { name: 'Value' },
	DynamicList: { name: 'DynamicList' },
	ListValue: { name: 'ListValue' },
};

const uciValues = { port: '5000', path_prefix: 'dufs', tls_cert: '', serve_path: '/mnt' };
const uci = {
	load: async () => ({}),
	get: (_data, _section, option) => uciValues[option],
};

const rpc = {
	declare: () => async () => ({ dufs: { instances: { dufs: { running: true } } } }),
};

const poll = { add: (fn) => pollCallbacks.push(fn) };
const view = { extend: (obj) => obj };
const L = { resolveDefault: (p) => Promise.resolve(p) };
const E = (tag, attrs, children) => ({ tag, attrs, children });
const document = { getElementById: () => ({ innerHTML: '' }) };
const window = { location: { hostname: 'router' } };
const _ = (s) => s;

const factory = new Function(
	'form', 'poll', 'rpc', 'uci', 'view', 'L', 'E', '_', 'document', 'window',
	source.replace(/^return view\.extend/m, 'return view.extend'),
);

const page = factory(form, poll, rpc, uci, view, L, E, _, document, window);
await page.load();
const rendered = page.render([{}]);
assert.equal(mapRenderCalled, true, 'map.render() must be called');
assert.ok(rendered.rendered, 'render() must return the form map result');

const names = created.map((o) => o.name);
for (const required of ['enabled', 'port', 'serve_path', 'auth', 'hidden', 'allow_hash', 'allow_archive', 'compress', 'render_try_index']) {
	assert.ok(names.includes(required), `missing form option: ${required}`);
}

const allowHash = created.find((o) => o.name === 'allow_hash');
assert.deepEqual(allowHash.deps, [['allow_all', '0']], 'allow_hash must depend on allow_all=0');
assert.equal(created.find((o) => o.name === 'compress').default, 'low');

const statusSection = page.render([{}]) && pollCallbacks.length > 0;
assert.ok(statusSection, 'status poll must be registered');
await pollCallbacks[0]();
console.log('test-view.mjs: OK (' + created.length + ' options)');

