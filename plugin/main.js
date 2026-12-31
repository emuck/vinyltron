'use strict';
// Volumio keeps a plugin's code in memory across updates, while the settings page is read from the new
// files. Loading the code afresh for every start keeps the two together, without restarting Volumio.
module.exports = function(context) {
    ['./index.js', './settings.js'].forEach(function(name) { delete require.cache[require.resolve(name)]; });
    return new (require('./index.js'))(context);
};
