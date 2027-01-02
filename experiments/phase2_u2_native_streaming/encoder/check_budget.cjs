// Independent length-only model for native selection. No C++ or zlib execution.
// Each trial length stands for a complete zlib member. The array index is
// the tie breaker, so the comparison checks the winning strategy as well.
"use strict";

function winner(trials, capacity) {
    let best = -1;
    for (let i = 0; i < trials.length; ++i) {
        if (trials[i] <= capacity && (best < 0 || trials[i] < trials[best])) best = i;
    }
    return best;
}

function bounded(header, members, original) {
    let left = original - 2 - header - 4 * members.length;
    const choices = [];
    for (const trials of members) {
        if (left <= 0) return null;
        const id = winner(trials, left);
        if (id < 0) return null;
        left -= trials[id];
        choices.push(id);
    }
    return choices.join(",");
}

let checked = 0;
let saved = 0;
function check(header, members) {
    const ids = members.map(xs => xs.indexOf(Math.min(...xs)));
    const full = 1 + header + members.reduce((n, xs) => n + 4 + Math.min(...xs), 0);
    for (const original of [1, full - 1, full, full + 1, full + 32]) {
        const expected = full < original ? ids.join(",") : null;
        if (bounded(header, members, original) !== expected) {
            throw new Error(JSON.stringify({header, members, original}));
        }
        ++checked;
        if (expected !== null) ++saved;
    }
}

for (const header of [7, 8]) {
    const trials = [];
    for (let a = 8; a <= 12; ++a) {
        trials.push([a]);
        for (let b = 8; b <= 12; ++b) {
            for (let c = 8; c <= 12; ++c) trials.push([a, b, c]);
        }
    }
    for (const first of trials) {
        check(header, [first]);
        for (const second of trials) check(header, [first, second]);
    }
    for (const count of [3, 4, 16, 64, 256]) {
        check(header, Array.from({length: count}, (_, i) =>
            i % 2 ? [262160, 262150, 262150] : [8, 262149, 9]));
    }
}
console.log(JSON.stringify({checked, saved, fallback: checked - saved}));
