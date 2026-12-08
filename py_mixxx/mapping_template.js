// py-mixxx.js - bridge between Mixxx and an external Python script.
//
// GENERATED FILE: edits to py-mixxx.js are overwritten. In py-mixxx, change the
// controls in _commands/, or the logic in mapping_template.js, then run a
// script that creates PyMixxx() and restart Mixxx.

var PyMixxx = {};
PyMixxx.connections = [];
PyMixxx.connected = [];  // the feedback signals that Mixxx has a control for

// "channel:note" -> Mixxx control to switch, trigger, set to a fixed value, start
// a beat loop with or hold a loop roll with
PyMixxx.commands = __COMMANDS__;

// group -> keys of the loop rolls held there
PyMixxx.heldRolls = {};

// "channel:first CC" -> Mixxx control to set to a value in a range, or with
// fader: true, to a position from 0 to 1 as drawn on screen
PyMixxx.ranges = __RANGES__;

// "channel:low-bits CC" -> Mixxx control to set to a number sent in hundredths,
// with its high-bits and middle-bits CCs
PyMixxx.numbers = __NUMBERS__;

// "channel:CC" -> the higher bits last sent there, waiting for the low bits
PyMixxx.highBits = {};

// Mixxx controls to report to Python
PyMixxx.feedback = __FEEDBACK__;

// Mixxx runs this mapping well before its window has loaded, and until then, it delays
// commands that use the library. The window's ticks, every 50 ms, show when it's ready.
// A slow computer may tick less often, so the gap allowed is generous. The steady time
// is longer than the gap, so that one pause can't pass for being ready.
PyMixxx.MAX_TICK_GAP = 1000;  // ms
PyMixxx.STEADY_TIME = 3000;  // ms
PyMixxx.ticking = false;  // whether Mixxx has a control for the ticks
PyMixxx.steadySince = null;
PyMixxx.lastTick = null;
PyMixxx.resendPending = false;

// The largest value sent in three CCs. As tenths of a second that is about 58 hours,
// as hundredths of a second about 5.8 hours, and as hundredths of a BPM 20971 BPM.
PyMixxx.MAX_21_BITS = 2097151;

// In seconds; 0 when no track is loaded. track_samples counts both stereo channels.
PyMixxx.trackLength = function (group) {
    var rate = engine.getValue(group, "track_samplerate");
    if (!(rate > 0)) { return 0; }
    return engine.getValue(group, "track_samples") / 2 / rate;
};

// In seconds; -1 when the control is not set (below 0) or no track is loaded.
PyMixxx.trackTime = function (signal) {
    var rate = engine.getValue(signal.group, "track_samplerate");
    var samples = engine.getValue(signal.group, signal.key);
    if (!(rate > 0) || samples < 0) { return -1; }
    return samples / 2 / rate;
};

PyMixxx.valueOf = function (signal) {
    if (signal.kind === "track_length") { return PyMixxx.trackLength(signal.group); }
    if (signal.kind === "track_time") { return PyMixxx.trackTime(signal); }
    if (signal.kind === "fader") { return engine.getParameter(signal.group, signal.key); }
    return engine.getValue(signal.group, signal.key);
};

PyMixxx.send = function (signal, value) {
    if (signal.kind === "switch") {
        midi.sendShortMsg(__NOTE_ON__ | signal.channel, signal.number, value > 0 ? 127 : 1);
        return;
    }
    if (signal.kind === "small_integer") {
        // velocity 0 can read as note off, so values are sent 1 higher
        var small = Math.min(Math.max(Math.round(value), 0), 126);
        midi.sendShortMsg(__NOTE_ON__ | signal.channel, signal.number, small + 1);
        return;
    }
    if (signal.kind === "track_length" || signal.kind === "track_time"
            || signal.kind === "hundredths" || signal.kind === "ratio") {
        var units;
        if (signal.kind === "track_length") {
            units = Math.round(value * 10);
        } else if (signal.kind === "hundredths") {
            units = Math.round(value * 100);
        } else if (signal.kind === "ratio") {
            units = Math.round(value * 100000);
        } else {
            // 0 means not set, so a cue at the very start is sent as 1.
            units = value < 0 ? 0 : Math.round(value * 100) + 1;
        }
        units = Math.min(Math.max(units, 0), PyMixxx.MAX_21_BITS);
        if (units === signal.last) { return; }
        signal.last = units;
        // Python reads the value when the low bits arrive, so they go last.
        midi.sendShortMsg(__CONTROL_CHANGE__ | signal.channel, signal.number, (units >> 14) & 0x7F);
        midi.sendShortMsg(__CONTROL_CHANGE__ | signal.channel, signal.mid, (units >> 7) & 0x7F);
        midi.sendShortMsg(__CONTROL_CHANGE__ | signal.channel, signal.lsb, units & 0x7F);
        return;
    }
    var scaled = value;
    var top = 16383;
    if (signal.kind === "fraction") {
        scaled = value * 16383;
    } else if (signal.kind === "range" || signal.kind === "fader") {
        scaled = (value - signal.minimum) / (signal.maximum - signal.minimum) * __STEPS__;
        top = __STEPS__;
    }
    var v = Math.min(Math.max(Math.round(scaled), 0), top);
    if (signal.kind === "fraction" || signal.kind === "range" || signal.kind === "fader") {
        // skip changes too small to show up in 14 bits
        if (v === signal.last) { return; }
        signal.last = v;
    }
    midi.sendShortMsg(__CONTROL_CHANGE__ | signal.channel, signal.number, (v >> 7) & 0x7F);
    midi.sendShortMsg(__CONTROL_CHANGE__ | signal.channel, signal.lsb, v & 0x7F);
};

PyMixxx.init = function () {
    // Mixxx may start with only two decks
    if (engine.getValue("[App]", "num_decks") < __DECK_COUNT__) {
        engine.setValue("[App]", "num_decks", __DECK_COUNT__);
    }
    PyMixxx.feedback.forEach(function (signal) {
        if (signal.kind === "track_length" || signal.kind === "track_time") {
            PyMixxx.connectSampleReading(signal);
            return;
        }
        // Mixxx passes the value, so a fader looks up its position instead.
        var connection = engine.makeConnection(signal.group, signal.key,
            function (value) {
                PyMixxx.send(signal, signal.kind === "fader" ? PyMixxx.valueOf(signal) : value);
            });
        if (!connection) { return; }  // no such control
        PyMixxx.connections.push(connection);
        PyMixxx.connected.push(signal);
    });
    var ticks = engine.makeConnection("[App]", "gui_tick_50ms_period_s", PyMixxx.tick);
    if (ticks) {
        PyMixxx.connections.push(ticks);
        PyMixxx.ticking = true;
    }
    PyMixxx.sendAll();
};

// These depend on two controls, so either one changing resends the value.
PyMixxx.connectSampleReading = function (signal) {
    var update = function (_value) {
        PyMixxx.send(signal, PyMixxx.valueOf(signal));
    };
    var made = 0;
    [signal.key, "track_samplerate"].forEach(function (key) {
        var connection = engine.makeConnection(signal.group, key, update);
        if (!connection) { return; }  // no such control
        PyMixxx.connections.push(connection);
        made += 1;
    });
    if (made === 2) { PyMixxx.connected.push(signal); }
};

PyMixxx.tick = function (_value) {
    var now = Date.now();
    if (PyMixxx.lastTick === null || now - PyMixxx.lastTick > PyMixxx.MAX_TICK_GAP) {
        PyMixxx.steadySince = now;
    }
    PyMixxx.lastTick = now;
    if (PyMixxx.resendPending && PyMixxx.isReady()) { PyMixxx.reply(); }
};

PyMixxx.isReady = function () {
    if (!PyMixxx.ticking) { return true; }  // can't tell
    return PyMixxx.lastTick !== null
        && Date.now() - PyMixxx.lastTick <= PyMixxx.MAX_TICK_GAP
        && PyMixxx.lastTick - PyMixxx.steadySince >= PyMixxx.STEADY_TIME;
};

PyMixxx.sendAll = function () {
    PyMixxx.connected.forEach(function (signal) {
        signal.last = undefined;
        PyMixxx.send(signal, PyMixxx.valueOf(signal));
    });
};

// Mixxx reports only changes, so Python asks for the current state when it connects
PyMixxx.resend = function (_channel, _control, _value) {
    if (PyMixxx.isReady()) {
        PyMixxx.reply();
    } else {
        PyMixxx.resendPending = true;  // until the ticks are steady
        midi.sendShortMsg(__NOTE_ON__ | __FEEDBACK_CHANNEL__, __LOADING_NOTE__, 127);
    }
};

PyMixxx.reply = function () {
    PyMixxx.resendPending = false;
    PyMixxx.sendAll();
    midi.sendShortMsg(__NOTE_ON__ | __FEEDBACK_CHANNEL__, __RESENT_NOTE__, 127);
};

PyMixxx.shutdown = function () {
    PyMixxx.connections.forEach(function (c) { c.disconnect(); });
    PyMixxx.connections = [];
    PyMixxx.connected = [];
};

PyMixxx.note = function (channel, control, value) {
    var command = PyMixxx.commands[channel + ":" + control];
    if (!command) { return; }
    if (command.kind === "fixed") {
        engine.setValue(command.group, command.key, command.value);
    } else if (command.kind === "trigger") {
        engine.setValue(command.group, command.key, 1);
        engine.setValue(command.group, command.key, 0);
    } else if (command.kind === "beatloop") {
        // beatloop_X_activate resizes a loop that is on, saved loops included,
        // so exit it first. Mixxx updates loop_enabled at once, so this runs in order.
        if (engine.getValue(command.group, "loop_enabled") > 0) {
            engine.setValue(command.group, "reloop_toggle", 1);
            engine.setValue(command.group, "reloop_toggle", 0);
        }
        engine.setValue(command.group, "quantize", 1);
        engine.setValue(command.group, command.key, 1);
        engine.setValue(command.group, command.key, 0);
    } else if (command.kind === "roll") {
        PyMixxx.roll(command, value >= 64);
    } else {
        engine.setValue(command.group, command.key, value >= 64 ? 1 : 0);
    }
};

PyMixxx.roll = function (command, press) {
    var held = PyMixxx.heldRolls[command.group] || [];
    PyMixxx.heldRolls[command.group] = held;
    var index = held.indexOf(command.key);
    if (!press) {
        if (index >= 0) { held.splice(index, 1); }
        engine.setValue(command.group, command.key, 0);
        return;
    }
    // Like beatloop, a roll could resize a saved loop that is on, so exit that loop
    // first. A held roll also turns loop_enabled on, so it is left alone to stack.
    if (held.length === 0 && engine.getValue(command.group, "loop_enabled") > 0) {
        engine.setValue(command.group, "reloop_toggle", 1);
        engine.setValue(command.group, "reloop_toggle", 0);
    }
    if (index < 0) { held.push(command.key); }
    engine.setValue(command.group, "quantize", 1);
    engine.setValue(command.group, command.key, 1);
};

PyMixxx.cc = function (channel, control, value) {
    var key = channel + ":" + control;
    var number = PyMixxx.numbers[key];
    if (number) {
        var top = PyMixxx.highBits[channel + ":" + number.cc];
        var middle = PyMixxx.highBits[channel + ":" + number.mid];
        if (top === undefined || middle === undefined) { return; }
        var units = (top << 14) | (middle << 7) | value;
        engine.setValue(number.group, number.key, units / 100);
        return;
    }
    var first = channel + ":" + (control - __LSB_OFFSET__);
    var range = PyMixxx.ranges[first];
    if (range) {
        var high = PyMixxx.highBits[first];
        if (high === undefined) { return; }
        var step = Math.min((high << 7) | value, __STEPS__);
        if (range.fader) {
            engine.setParameter(range.group, range.key, step / __STEPS__);
            return;
        }
        engine.setValue(range.group, range.key,
            range.minimum + (range.maximum - range.minimum) * step / __STEPS__);
        return;
    }
    PyMixxx.highBits[key] = value;  // wait for the low 7 bits
};
