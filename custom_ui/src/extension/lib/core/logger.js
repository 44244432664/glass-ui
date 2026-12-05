// Prefixed logging: [ubuntu-glass:<name>]. Never log in per-frame or per-event hot paths.
export function createLogger(name) {
    const tag = `[ubuntu-glass:${name}]`;
    return {
        debug: (...args) => console.debug(tag, ...args),
        log: (...args) => console.log(tag, ...args),
        warn: (...args) => console.warn(tag, ...args),
        error: (...args) => console.error(tag, ...args),
    };
}
