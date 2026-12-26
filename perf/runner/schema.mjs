// Checks a value against perf/scenarios.schema.json, so that the published schema is also the
// loader's rule book. It knows only the JSON Schema keywords which that file uses.

/** What is wrong with the value, in words, or null. */
export function findProblem(schema, value, where = 'the file', root = schema) {
  const node = schema.$ref ? resolve(root, schema.$ref) : schema;
  if (node.type && !hasType(node.type, value)) return `${where} must be of type ${node.type}`;
  if (node.enum && !node.enum.includes(value)) {
    return `${where} must be one of ${node.enum.join(', ')}`;
  }
  if ('const' in node && value !== node.const) return `${where} must be ${node.const}`;
  if (value < node.minimum) return `${where} must be at least ${node.minimum}`;
  if (node.pattern && !new RegExp(node.pattern, 'u').test(value)) {
    return `${where} must match ${node.pattern}`;
  }
  if (Array.isArray(value)) return findInArray(node, value, where, root);
  if (hasType('object', value)) return findInObject(node, value, where, root);
  return null;
}

function findInArray(node, value, where, root) {
  if (value.length < node.minItems) return `${where} must have at least ${node.minItems} item`;
  return firstProblem(value.entries(), ([i, item]) =>
    findProblem(node.items, item, `${where}[${i}]`, root),
  );
}

function findInObject(node, value, where, root) {
  const properties = node.properties ?? {};
  const missing = (node.required ?? []).find((key) => !Object.hasOwn(value, key));
  if (missing) return `${where} has no "${missing}"`;
  if (node.oneOf) {
    const forms = node.oneOf.map(({ required: [key] }) => key);
    if (forms.filter((key) => Object.hasOwn(value, key)).length !== 1) {
      return `${where} must have exactly one of ${forms.join(', ')}`;
    }
  }
  return firstProblem(Object.entries(value), ([key, item]) => {
    const rule = Object.hasOwn(properties, key) ? properties[key] : node.additionalProperties;
    if (rule === false) return `${where} has the unknown key "${key}"`;
    return findProblem(rule ?? {}, item, `"${key}" in ${where}`, root);
  });
}

function firstProblem(items, find) {
  for (const item of items) {
    const problem = find(item);
    if (problem) return problem;
  }
  return null;
}

function resolve(root, ref) {
  return ref
    .split('/')
    .slice(1)
    .reduce((node, key) => node[key], root);
}

function hasType(type, value) {
  if (type === 'integer') return Number.isInteger(value);
  if (type === 'array') return Array.isArray(value);
  if (type === 'object') {
    return typeof value === 'object' && value !== null && !Array.isArray(value);
  }
  return typeof value === type;
}
