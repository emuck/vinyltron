'use strict';
// The real plugin and settings page, against an in-memory config.toml and settings store.
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const root = path.resolve(__dirname, '..');
const read = name => fs.readFileSync(path.join(root, name), 'utf8');
const settings = require(path.join(root, 'plugin/settings.js'));
const TOML = '/data/configuration/user_interface/vinyltron/config.toml';
const DEFAULTS = JSON.parse(read('plugin/config.json'));
const PAGE = JSON.parse(read('plugin/settings-page.json'));
const kew = {
    resolve: Promise.resolve.bind(Promise),
    defer: () => {
        let resolve, reject;
        const promise = new Promise((a, b) => { resolve = a; reject = b; });
        return {promise, resolve, reject};
    }
};

/** A player with this config.toml and stored settings. */
function player(toml, values = {}) {
    const p = {files: {[TOML]: toml}, values, actions: [], toasts: [], photos: ['a.png', 'b.png'], failWrites: false};
    const filesystem = {
        readFileSync: name => { if (!(name in p.files)) throw Error('missing ' + name); return p.files[name]; },
        writeFileSync: (name, content) => { if (p.failWrites) throw Error('disk full'); p.files[name] = content; },
        renameSync: (from, to) => { p.files[to] = p.files[from]; delete p.files[from]; },
        readJsonSync: name => JSON.parse(fs.readFileSync(name, 'utf8')),
        readdirSync: () => p.photos,
        lstatSync: () => ({isFile: () => true})
    };
    const sandbox = {
        module: {exports: {}}, __dirname: path.join(root, 'plugin'),
        require: name => name === 'fs-extra' ? filesystem : name === 'kew' ? kew : name === './settings' ? settings : require(name)
    };
    vm.runInNewContext(read('plugin/index.js'), sandbox);
    p.plugin = new sandbox.module.exports({
        coreCommand: {pushToastMessage: (type, title, message) => p.toasts.push([type, message])},
        logger: {info() {}, warn() {}, error() {}}
    });
    p.plugin.config = {get: key => values[key], set: (key, value) => { values[key] = value; }};
    p.plugin._service = action => { p.actions.push(action); return Promise.resolve(); };
    p.toml = (section, key) => settings.tomlValue(p.files[TOML], section, key);
    p.edit = (from, to) => { assert(p.files[TOML].includes(from), from); p.files[TOML] = p.files[TOML].replace(from, to); };
    p.section = async id => (await p.plugin.getUIConfig()).sections.find(section => section.id === id);
    /** Press Save the way Volumio's page does: every listed field is sent, hidden or not. */
    p.save = async (id, changes = {}) => {
        const section = await p.section(id);
        const data = {};
        section.saveButton.data.forEach(name => { data[name] = section.content.find(item => item.id === name).value; });
        Object.keys(changes).forEach(name => {
            assert(name in data, name + ' is not on the page');
            const isSelect = section.content.find(item => item.id === name).element === 'select';
            data[name] = isSelect ? {value: changes[name], label: 'x'} : changes[name];
        });
        await p.plugin[section.onSave.method](data);
    };
    return p;
}
const visible = section => section.content.filter(item => {
    if (item.hidden) return false;
    if (!item.visibleIf) return true;  // Volumio's own rule, strict comparison included
    const value = section.content.find(other => other.id === item.visibleIf.field).value;
    return value === item.visibleIf.value || (value && value.value === item.visibleIf.value);
}).map(item => item.id);
const stored = () => Object.fromEntries(Object.keys(DEFAULTS).map(key => [key, DEFAULTS[key].value]));
const fresh = () => player(read('config.toml'), stored());
const SECTIONS = PAGE.sections.map(section => section.id);

const tests = {
    'the page is well formed': () => {
        const seen = new Set();
        const controller = fresh().plugin;
        PAGE.sections.forEach(section => {
            assert.equal(typeof controller[section.onSave.method], 'function', section.id);
            const ids = section.content.map(item => item.id);
            ids.forEach(id => { assert(!seen.has(id), id); seen.add(id); });
            section.saveButton.data.forEach(id => assert(ids.includes(id), id));
            section.content.forEach(item => {
                if (item.visibleIf) assert(ids.includes(item.visibleIf.field), item.id);
                if (settings.FIELDS[item.id]) (item.options || []).forEach(o => assert.notEqual(settings.FIELDS[item.id][3](o.value), undefined, item.id + ' ' + o.value));
            });
        });
        Object.keys(settings.FIELDS).forEach(id => assert(id in DEFAULTS || id === 'disable_hardware_pulsing', id));
    },
    'defaults agree with config.toml': () => {
        const found = settings.readToml(read('config.toml'));
        Object.keys(found).forEach(id => { if (id in DEFAULTS) assert.equal(String(found[id]), String(DEFAULTS[id].value), id); });
    },
    'a new install shows few settings, each with a value': async () => {
        const p = fresh();
        let count = 0;
        for (const id of SECTIONS) {
            const section = await p.section(id);
            const shown = visible(section);
            count += shown.length;
            section.content.filter(item => item.element === 'select' && shown.includes(item.id))
                .forEach(item => assert(!/^(Custom|Choose)/.test(item.value.label), item.id + ' ' + item.value.label));
        }
        assert(count <= 27, String(count));
    },
    'saving every section unchanged changes nothing': async () => {
        for (const file of ['config.toml', 'tools/fixtures/config-0.3.0.toml']) {
            const p = player(read(file).replace('source = "mock"', 'source = "open_meteo"').replace('latitude = 0.0', 'latitude = 48.8584')
                .replace('longitude = 0.0', 'longitude = -2.5'), stored());
            const before = settings.readToml(p.files[TOML]);
            for (const id of SECTIONS) await p.save(id);
            const after = settings.readToml(p.files[TOML]);
            Object.keys(before).forEach(id => assert.equal(after[id], before[id], file + ' ' + id));
            assert.deepEqual(p.actions, SECTIONS.map(() => 'reload'));
            assert(p.toasts.every(toast => toast[0] === 'success'), JSON.stringify(p.toasts));
            assert(p.files[TOML].includes('# clamped to 2-24'));  // comments stay
        }
    },
    'an upgraded player shows defaults for settings it never had': async () => {
        const values = stored();
        Object.keys(values).filter(key => /^(rotation_|scroll_|ambient_)/.test(key)).forEach(key => delete values[key]);
        const p = player(read('tools/fixtures/config-0.3.0.toml'), values);
        const idle = await p.section('section_idle');
        assert.equal(idle.content.find(item => item.id === 'rotation_photos').value, true);
        await p.save('section_idle', {fallback_mode: 'mixed'});
        assert.equal(p.toml('rotation', 'weather'), 'true');
        assert.equal(p.toml('rotation', 'slot_seconds'), '60');
        await p.save('section_overlays', {ambient_enabled: true});
        assert.equal(p.toml('ambient', 'enabled'), 'true');
    },
    'settings that are only in config.toml survive every save': async () => {
        const p = fresh();
        p.edit('/data/INTERNAL/Vinyltron/idle-images', '/mnt/photos #1');
        p.edit('presence = 0.7', 'presence = 0.4');
        p.edit('scroll_offset = 2', 'scroll_offset = 9');
        p.edit('badge_duration = 10', 'badge_duration = 33');
        p.edit('disable_hardware_pulsing = false', 'disable_hardware_pulsing = true');
        for (const id of SECTIONS) await p.save(id);
        assert.equal(p.toml('fallback', 'image_folder'), '"/mnt/photos #1"');
        assert.equal(p.toml('ambient', 'presence'), '0.4');
        assert.equal(p.toml('overlays', 'scroll_offset'), '9');
        assert.equal(p.toml('overlays', 'badge_duration'), '33');
        assert.equal(p.toml('display', 'disable_hardware_pulsing'), 'true');
    },
    'values the page has no choice for are shown and kept': async () => {
        const p = fresh();
        p.edit('brightness = 80', 'brightness = 73');
        p.edit('scroll_color = [255, 255, 255]', 'scroll_color = [1, 2, 3]');
        p.edit('gamma = 2.2', 'gamma = 2.15');
        p.edit('scroll_info = "off"', 'scroll_info = "all"');
        const power = await p.section('section_power');
        assert.equal(power.content.find(item => item.id === 'brightness').value.label, 'Custom (73)');
        for (const id of SECTIONS) await p.save(id);
        assert.equal(p.toml('display', 'brightness'), '73');
        assert.equal(p.toml('overlays', 'scroll_color'), '[1, 2, 3]');
        assert.equal(p.toml('display', 'gamma'), '2.15');
    },
    'a feature switched off and on again keeps its choice': async () => {
        const p = fresh();
        p.edit('scroll_info = "off"', 'scroll_info = "webradio"');
        p.edit('\nprogress_bar_height = 0', '\nprogress_bar_height = 5');
        await p.save('section_overlays', {scroll_on: false, progress_on: false});
        assert.deepEqual([p.toml('overlays', 'scroll_info'), p.toml('overlays', 'progress_bar_height')], ['"off"', '0']);
        const again = player(p.files[TOML], JSON.parse(JSON.stringify(p.values)));  // restarted
        await again.save('section_overlays', {scroll_on: true, progress_on: true});
        assert.deepEqual([again.toml('overlays', 'scroll_info'), again.toml('overlays', 'progress_bar_height')], ['"webradio"', '5']);
        assert.equal(again.toml('overlays', 'progress_bar'), 'true');
    },
    'the time or the temperature can be left out, but not both': async () => {
        const p = fresh();
        const now = () => [p.toml('ambient', 'clock_seconds'), p.toml('ambient', 'temperature_seconds')];
        await p.save('section_overlays', {ambient_enabled: true, ambient_temperature_seconds: '0', ambient_fade_seconds: '2.5'});
        assert.deepEqual(now(), ['20', '0']);
        assert.equal(p.toml('ambient', 'fade_seconds'), '2.5');
        assert.equal(p.toasts.pop()[0], 'success');
        await p.save('section_overlays', {ambient_clock_seconds: '0'});
        assert.deepEqual(now(), ['20', '0']);
        assert.equal(p.toasts.pop()[0], 'warning');
        await p.save('section_overlays', {ambient_clock_seconds: '0', ambient_temperature_seconds: '2'});
        assert.deepEqual(now(), ['0', '4']);
    },
    'what shows while music plays': async () => {
        const p = fresh();
        const now = () => [p.toml('volumio', 'artwork_enabled'), p.toml('overlays', 'album_art_duration')];
        await p.save('section_music', {music_show: 'timed', album_art_seconds: '45'});
        assert.deepEqual(now(), ['true', '45']);
        await p.save('section_music', {music_show: 'art'});
        assert.deepEqual(now(), ['true', '0']);
        await p.save('section_music', {music_show: 'timed'});
        assert.deepEqual(now(), ['true', '45']);
        await p.save('section_music', {music_show: 'idle'});
        assert.equal(now()[0], 'false');
        assert.equal((await p.section('section_music')).content[0].value.value, 'idle');
        await p.save('section_music', {music_show: 'timed', album_art_seconds: 'soon'});
        assert.equal(now()[0], 'false');
        assert.equal(p.toasts.pop()[0], 'warning');
    },
    'live weather needs a real location': async () => {
        const p = fresh();
        for (const [latitude, longitude] of [['', ''], ['0', '0'], ['48.8', ''], ['north', '2'], ['91', '2']]) {
            await p.save('section_weather', {weather_latitude: latitude, weather_longitude: longitude, weather_units: 'metric'});
            assert.equal(p.toml('weather', 'source'), '"mock"');
            assert.equal(p.toml('weather', 'latitude'), '0.0');
            assert.equal(p.toasts.pop()[0], 'warning');
        }
        assert.equal(p.toml('weather', 'units'), '"metric"');
        await p.save('section_weather', {weather_latitude: ' 48.8584', weather_longitude: '-0', weather_location_label: 'House #2 "up"'});
        assert.equal(p.toml('weather', 'source'), '"open_meteo"');
        const section = await p.section('section_weather');
        assert.equal(section.content.find(item => item.id === 'weather_location_label').value, 'House #2 "up"');
        await p.save('section_weather', {weather_latitude: ''});  // a slip does not lose the location
        assert.equal(p.toml('weather', 'latitude'), '48.8584');
        assert.equal(p.toml('weather', 'source'), '"open_meteo"');
    },
    'hidden fields are not saved': async () => {
        const p = fresh();
        await p.save('section_idle', {fallback_mode: 'screensaver', fallback_selected_image: 'b.png', rotation_photos: false});
        assert.equal(p.toml('fallback', 'selected_image'), '""');
        assert.equal(p.toml('rotation', 'photos'), 'true');
        await p.save('section_idle', {fallback_mode: 'selected', fallback_selected_image: 'b.png'});
        assert.equal(p.toml('fallback', 'selected_image'), '"b.png"');
    },
    'edits made by hand show on the page without a restart': async () => {
        const p = fresh();
        p.edit('style = "glass" ', 'style = "etched" ');
        p.edit('clock_hours = 12', 'clock_hours = 24');
        p.edit('enabled = false\nevery', 'enabled = true\nevery');
        await p.save('section_overlays', {format_badge: true});
        assert.equal(p.toml('ambient', 'clock_hours'), '24');
        assert.equal(p.toml('ambient', 'style'), '"etched"');
        assert.equal(p.toml('overlays', 'format_badge'), 'true');
    },
    'only the matrix setup restarts the display': async () => {
        const p = fresh();
        await p.save('section_hardware', {gamma: '1.8'});
        await p.save('section_hardware', {rotation: '90'});
        await p.save('section_hardware', {hardware_mapping: 'regular'});
        assert.deepEqual(p.actions, ['reload', 'restart', 'restart']);
        assert.equal(p.toml('display', 'disable_hardware_pulsing'), 'true');
        assert.equal(p.toml('display', 'rotation'), '90');
    },
    'failures are reported': async () => {
        const p = fresh();
        p.failWrites = true;
        await p.save('section_power', {brightness: '50'});
        assert.deepEqual([p.actions.length, p.toasts.pop()[0], p.values.brightness], [0, 'error', 80]);
        p.failWrites = false;
        p.plugin._service = () => Promise.reject(Error('no'));
        await p.save('section_power', {brightness: '50'});
        assert.equal(p.toasts.pop()[0], 'error');
    },
    'the Photo Manager port appears only when it matters': async () => {
        const p = fresh();
        assert(!visible(await p.section('section_idle')).includes('photo_manager_port'));
        p.plugin.photoManagerError = 'EADDRINUSE';
        const shown = visible(await p.section('section_idle'));
        assert(shown.includes('photo_manager_port') && shown.includes('photo_manager_problem') && !shown.includes('photo_manager_open'));
        let started = 0;
        p.plugin._stopPhotoManager = () => {};
        p.plugin._startPhotoManager = () => { started++; };
        await p.save('section_idle', {photo_manager_port: '3020'});
        await p.save('section_idle');
        assert.deepEqual([started, p.values.photo_manager_port], [1, 3020]);
    },
    'after an update the page asks for a restart': async () => {
        const p = fresh();
        p.plugin.version = '0.4.9';
        const page = await p.plugin.getUIConfig();
        assert.deepEqual(page.sections.filter(section => !section.hidden).map(section => section.id), ['section_restart']);
        // The most fields any version before 0.5.0 filled in, section by section
        [11, 6, 4, 4, 4, 8, 6].forEach((count, i) => assert.equal(page.sections[i].content.length, count));
        ['section_scroll', 'section_ambient'].forEach(id => assert(page.sections.find(section => section.id === id).hidden));
    },
    'config.toml parsing': () => {
        const toml = '[a]\nx = "p # q"  # note\ny = [1, 2]\n\n[b] # second\nx = \'lit # eral\'\n';
        assert.equal(settings.tomlValue(toml, 'a', 'x'), '"p # q"');
        assert.equal(settings.tomlValue(toml, 'b', 'x'), "'lit # eral'");
        assert.equal(settings.tomlValue(toml, 'c', 'x'), null);
        assert(settings.patchToml(toml, 'a', 'x', '"$& $1"').includes('x = "$& $1"  # note\n'));
        assert(settings.patchToml(toml, 'a', 'z', '3').includes('y = [1, 2]\nz = 3\n\n[b]'));
        assert(settings.patchToml(toml, 'c', 'z', '3').endsWith("\n\n[c]\nz = 3\n"));
    }
};

(async () => {
    for (const name of Object.keys(tests)) {
        try {
            await tests[name]();
        } catch (error) {
            console.error('FAIL ' + name + '\n', error);
            process.exitCode = 1;
        }
    }
    if (!process.exitCode) console.log(Object.keys(tests).length + ' settings checks passed.');
})();
