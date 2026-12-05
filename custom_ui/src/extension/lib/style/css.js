export const px = n => `${Math.round(n)}px`;
export const ms = n => `${Math.round(n)}ms`;

// rule('#a, #b', {'border-radius': px(4), color: undefined}) ->
// "#a, #b {\n  border-radius: 4px;\n}"   (undefined/null values are skipped)
export function rule(selectors, props) {
    const selector = Array.isArray(selectors) ? selectors.join(',\n') : selectors;
    const body = Object.entries(props)
        .filter(([, value]) => value !== undefined && value !== null)
        .map(([name, value]) => `  ${name}: ${value};`)
        .join('\n');
    return `${selector} {\n${body}\n}`;
}
