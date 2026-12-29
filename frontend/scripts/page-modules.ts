import ts from "typescript";

/** One address of the app and the lazy modules its page is made of. */
export interface PageModules {
  /** The route's full path, as react-router spells it: `/players/:playerId`. */
  path: string;
  /** What `import()` is given, as written in the route table's module. */
  modules: string[];
  /** Behind a `Require…` guard: a guest is sent elsewhere. */
  guarded: boolean;
}

/**
 * Which lazy modules each page needs, read from the source of
 * `src/routes/routes.tsx`, so that the route table stays the one list of
 * addresses. It reads the shapes that file uses: `const X = lazyPage(() =>
 * import("…"))`, and `const pages` as a literal of route objects. Anything
 * else throws, and so does a lazy page no route shows, because a page missed
 * here would only be slower and nobody would notice.
 */
export function pageModules(source: string): PageModules[] {
  const file = ts.createSourceFile(
    "routes.tsx",
    source,
    ts.ScriptTarget.Latest,
    true,
    ts.ScriptKind.TSX,
  );
  const fail = (node: ts.Node, problem: string): never => {
    const { line } = file.getLineAndCharacterOfPosition(node.getStart());
    throw new Error(`page-modules: routes.tsx:${line + 1}: ${problem}`);
  };
  const within = <T extends ts.Node>(
    root: ts.Node,
    is: (node: ts.Node) => node is T,
  ): T[] => {
    const found: T[] = [];
    const visit = (node: ts.Node) => {
      if (is(node)) found.push(node);
      ts.forEachChild(node, visit);
    };
    visit(root);
    return found;
  };

  const constants = new Map(
    within(file, ts.isVariableDeclaration).map((declaration) => [
      declaration.name.getText(),
      declaration.initializer,
    ]),
  );
  const lazy = new Map<string, string>();
  for (const [name, value] of constants) {
    if (!value || !ts.isCallExpression(value)) continue;
    if (value.expression.getText() !== "lazyPage") continue;
    const specifiers = within(value, ts.isCallExpression)
      .filter((call) => call.expression.kind === ts.SyntaxKind.ImportKeyword)
      .map((call) => call.arguments[0]);
    const [specifier] = specifiers;
    if (specifiers.length !== 1 || !ts.isStringLiteral(specifier))
      return fail(value, `${name} is not one import("…")`);
    lazy.set(name, specifier.text);
  }

  const table = constants.get("pages");
  if (!table) throw new Error("page-modules: routes.tsx has no `pages`");

  const found: PageModules[] = [];
  const shown = new Set<string>();
  const read = (routes: ts.Expression, parent: PageModules): void => {
    if (!ts.isArrayLiteralExpression(routes))
      return fail(routes, "the routes are not an array literal");
    for (const route of routes.elements) {
      if (!ts.isObjectLiteralExpression(route))
        return fail(route, "a route is not an object literal");
      const page = { ...parent, modules: [...parent.modules] };
      let children: ts.Expression | undefined;
      for (const property of route.properties) {
        if (!ts.isPropertyAssignment(property))
          return fail(property, "a route property is not `name: value`");
        const value = property.initializer;
        switch (property.name.getText()) {
          case "index":
            break;
          case "path":
            if (!ts.isStringLiteral(value))
              return fail(value, "a path is not a string literal");
            page.path = `${parent.path.replace(/\/$/, "")}/${value.text}`;
            break;
          case "element":
            for (const tag of [
              ...within(value, ts.isJsxOpeningElement),
              ...within(value, ts.isJsxSelfClosingElement),
            ]) {
              const name = tag.tagName.getText();
              if (name.startsWith("Require")) page.guarded = true;
              const module = lazy.get(name);
              if (module === undefined) continue;
              shown.add(name);
              page.modules.push(module);
            }
            break;
          case "children":
            children = value;
            break;
          default:
            return fail(property, `unknown: ${property.name.getText()}`);
        }
      }
      if (children) read(children, page);
      else found.push(page);
    }
  };
  read(table, { path: "/", modules: [], guarded: false });

  const unused = [...lazy.keys()].filter((name) => !shown.has(name));
  if (unused.length > 0)
    throw new Error(`page-modules: no page shows ${unused.join(", ")}`);
  return found.filter((page) => page.modules.length > 0);
}
