// Releasing a held gesture closes the microphone even outside Shell's NORMAL mode.
import GLib from 'gi://GLib';

const [, data] = GLib.file_get_contents('extension/voicedraft@voicedraft.github.io/extension.js');
const source = new TextDecoder().decode(data);
const begin = source.indexOf('    _physicalGesture(gesture) {');
const end = source.indexOf('\n    _pasteLast(', begin);
const Main = {sessionMode: {isLocked: true}, actionMode: 0};
const Shell = {ActionMode: {NORMAL: 1}};
const Subject = eval(`(class {${source.slice(begin, end)}})`);
for (const operation of ['dictation', 'ask', 'translation']) {
    const calls = [];
    const subject = new Subject();
    Object.assign(subject, {_held: true, _alive: false, _acceptPhysicalGesture: () => false,
        _call: method => calls.push(method)});
    subject._physicalGesture(`stop:${operation}`);
    if (subject._held || calls.join(',') !== 'Stop') throw Error('Release did not stop the recording');
    subject._physicalGesture(`stop:${operation}`);
    subject._physicalGesture(`start:${operation}`);
    if (calls.length !== 1) throw Error('Unexpected start or duplicate stop');
}
print('Release stops the recording in all three operations, even outside NORMAL mode.');
