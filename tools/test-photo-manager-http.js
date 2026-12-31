'use strict';
// Talk to the real Photo Manager request handler over HTTP on a free local port.
const assert = require('assert');
const fs = require('fs');
const http = require('http');
const os = require('os');
const path = require('path');
const vm = require('vm');
const root = path.resolve(__dirname, '..');
const idle = fs.mkdtempSync(path.join(os.tmpdir(), 'vinyltron-idle-'));
fs.writeFileSync(path.join(idle, 'real.png'), 'png');
fs.symlinkSync('/etc/hosts', path.join(idle, 'link.png'));
const conversions = [];
const staged = [];
let breakConverter = false;
const mocks = {
    'fs-extra': Object.assign({}, fs, {
        ensureDirSync: folder => fs.mkdirSync(folder, {recursive: true}),
        remove: (folder, done) => { fs.rmSync(folder, {recursive: true, force: true}); done(); },
        mkdtempSync: prefix => { const folder = fs.mkdtempSync(prefix); staged.push(folder); return folder; }}),
    child_process: {exec() {}, execFile(command, args, options, done) {
        if (breakConverter) throw new Error('cannot start');
        conversions.push(done);
        return {stdin: {on() {}, end() {}}};
    }},
    kew: {},
    './settings': require('../plugin/settings.js')
};
const sandbox = {
    module: {exports: {}}, __dirname: path.join(root, 'plugin'), console, process, URL, Buffer, setTimeout, clearTimeout,
    require: name => mocks[name] || require(name)
};
vm.runInNewContext(fs.readFileSync(path.join(root, 'plugin/index.js'), 'utf8'), sandbox);
const failures = [];
const controller = new sandbox.module.exports({coreCommand: {}, logger: {
    info() {}, warn() {}, error(message) { failures.push(message); }}});
let randomised = 0;
controller._photoManagerPort = () => 0;
controller._idleFolder = () => idle;
controller._setRandomIdleMode = res => { randomised++; controller._json(res, 200, {ok: true}); };

function request(port, method, url, headers, headOnly, body) {
    return new Promise((resolve, reject) => {
        const req = http.request({host: '127.0.0.1', port, method, path: url, headers: headers || {}}, res => {
            res.resume();
            res.on('end', () => resolve(res.statusCode));
        });
        req.on('error', reject);
        // headOnly: claim a huge body but send none, as a client announcing a too-large upload
        if (headOnly) req.flushHeaders(); else req.end(method === 'POST' ? body || '{}' : undefined);
    });
}

// This script must not be able to pass without having run its checks.
let passed = false;
process.on('exit', () => { if (!passed) process.exitCode = 1; });
setTimeout(() => { console.error('timed out'); process.exit(1); }, 30000).unref();
controller._startPhotoManager();
controller.photoServer.on('error', e => { console.error(e); process.exit(1); });
controller.photoServer.on('listening', async () => {
    const port = controller.photoServer.address().port;
    try {
        // A bad address answers 400 and leaves the server (Volumio's process) running.
        assert.equal(await request(port, 'GET', '/image/%ZZ'), 400);
        assert.equal(await request(port, 'GET', '/image/real.png'), 200);
        // A link in the folder is not followed.
        assert.equal(await request(port, 'GET', '/image/link.png'), 404);
        // Another website cannot change anything; the manager's own page can.
        const own = {'Content-Type': 'application/json'};
        assert.equal(await request(port, 'POST', '/api/random',
            Object.assign({Origin: 'http://example.com'}, own)), 403);
        assert.equal(randomised, 0);
        assert.equal(await request(port, 'POST', '/api/random',
            Object.assign({Origin: 'http://127.0.0.1:' + port}, own)), 200);
        assert.equal(randomised, 1);
        assert.equal(await request(port, 'POST', '/api/random', own), 200);
        // A photo counts as selected only while the idle mode shows it.
        const settings = {fallback_mode: 'selected', fallback_selected_image: 'real.png'};
        controller.config = {get: key => settings[key]};
        const real = () => controller._idleImages().find(image => image.name === 'real.png').selected;
        assert.equal(real(), true);
        settings.fallback_mode = 'random_folder';
        assert.equal(real(), false);
        // Upload limits: cautious defaults, overridable in config.toml, kept within bounds.
        assert.deepEqual([controller._uploadLimits().max_upload_mb, controller._uploadLimits().max_megapixels,
            controller._uploadLimits().max_waiting], [24, 24, 3]);
        assert.equal(controller._uploadLimits().maxPhotoBytes, 24 * 1024 * 1024);
        assert.equal(await request(port, 'POST', '/api/upload', {'Content-Length': String(60 * 1024 * 1024),
            'Content-Type': 'application/json'}, true), 413);
        assert.equal(await request(port, 'POST', '/api/random',
            Object.assign({Origin: 'https://127.0.0.1:' + port}, own)), 403);  // another scheme
        // One photo at a time: a few wait unread, the rest are turned away and never stored.
        const upload = () => request(port, 'POST', '/api/upload', own, false,
            JSON.stringify({filename: 'a.jpg', data: Buffer.from('photo').toString('base64')}));
        const settle = () => new Promise(resolve => setTimeout(resolve, 200));
        const uploads = [];
        for (let n = 0; n < 6; n++) { uploads.push(upload()); await settle(); }
        assert.equal(conversions.length, 1);
        assert.equal(staged.length, 1);
        assert.deepEqual(await Promise.all(uploads.slice(4)), [503, 503]);
        for (let n = 0; n < 4; n++) {
            conversions[n](new Error('converter failed'), '', 'broken');
            await settle();
        }
        assert.deepEqual(await Promise.all(uploads.slice(0, 4)), [500, 500, 500, 500]);
        assert.equal(staged.length, 4);
        assert.deepEqual(staged.filter(folder => fs.existsSync(folder)), []);
        assert.equal(controller._uploading, false);
        // A converter that cannot even be started frees the turn and leaves nothing behind.
        breakConverter = true;
        assert.equal(await upload(), 500);
        assert.equal(await upload(), 500);
        assert.equal(controller._uploading, false);
        assert.deepEqual(staged.filter(folder => fs.existsSync(folder)), []);
        breakConverter = false;
        // An upload abandoned part way frees the turn too.
        const half = http.request({host: '127.0.0.1', port, method: 'POST', path: '/api/upload',
            headers: Object.assign({'Content-Length': '1000'}, own)});
        half.on('error', () => {});
        half.write('{"filename":');
        await settle();
        assert.equal(controller._uploading, true);
        half.destroy();
        await settle();
        assert.equal(controller._uploading, false);
        // Uploads abandoned while they wait give their places up at once.
        const before = conversions.length;
        const busy = upload();
        await settle();
        for (let n = 0; n < 3; n++) {
            const waiting = http.request({host: '127.0.0.1', port, method: 'POST', path: '/api/upload',
                headers: Object.assign({'Content-Length': '1000'}, own)});
            waiting.on('error', () => {});
            waiting.write('{"filename":');
            await settle();
            waiting.destroy();
        }
        await settle();
        const next = upload();
        await settle();
        conversions[before](new Error('converter failed'), '', 'broken');
        await settle();
        conversions[before + 1](new Error('converter failed'), '', 'broken');
        assert.deepEqual(await Promise.all([busy, next]), [500, 500]);
        // So does one that just stops sending.
        controller._uploadStallMs = 100;
        const silent = http.request({host: '127.0.0.1', port, method: 'POST', path: '/api/upload',
            headers: Object.assign({'Content-Length': '1000'}, own)});
        silent.on('error', () => {});
        silent.write('{"filename":');
        await settle(); await settle();
        assert.equal(controller._uploading, false);
        silent.destroy();
        // Text from a setting is written as typed, not expanded.
        const patched = require('../plugin/settings.js').patchToml('[a]\nkey = "x"\n', 'a', 'key', '"$&$1"');
        assert.equal(patched, '[a]\nkey = "$&$1"\n');
        assert.deepEqual(failures.filter(m => !/photo manager request failed|converter failed|cannot start/.test(m)), []);
        console.log('Photo Manager HTTP checks passed.');
        passed = true;
        controller._stopPhotoManager();
        fs.rmSync(idle, {recursive: true});
    } catch (e) {
        console.error(e);
        process.exit(1);
    }
});
