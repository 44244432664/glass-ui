export function ok(value, msg = 'expected truthy') {
    if (!value)
        throw new Error(msg);
}
export function equal(actual, expected, msg = '') {
    if (actual !== expected)
        throw new Error(`${msg} expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
}
export function deepEqual(actual, expected, msg = '') {
    const a = JSON.stringify(actual);
    const b = JSON.stringify(expected);
    if (a !== b)
        throw new Error(`${msg} expected ${b}, got ${a}`);
}
export function throws(fn, msg = 'expected an exception') {
    try {
        fn();
    } catch {
        return;
    }
    throw new Error(msg);
}
