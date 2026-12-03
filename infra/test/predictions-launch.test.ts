/**
 * INFRA-012: predictions launch -- ADR 0040 item 18 / ADR 0049 item 3.
 * The flag is switched on in infra; the human's deploy approval is the control.
 * Only the API routes read PREDICTIONS_ENABLED: settlement runs whatever the
 * flag says, so no other function carries it.
 */
import {
  CfnResource,
  DOMAIN_MODES,
  STACK_NAMES,
  resourcesOfType,
  synthFanwire,
} from "./helpers";

const API_COMMAND = "app.main.handler";

function functionByCommand(
  raw: { Resources?: Record<string, CfnResource> },
  command: string,
): [string, CfnResource] {
  const found = Object.entries(
    resourcesOfType(raw, "AWS::Lambda::Function"),
  ).find(
    ([, fn]) =>
      JSON.stringify(
        (fn.Properties?.ImageConfig as { Command?: string[] })?.Command,
      ) === JSON.stringify([command]),
  );
  if (!found) throw new Error(`missing function command ${command}`);
  return found;
}

function variables(fn: CfnResource): Record<string, unknown> {
  return (
    (fn.Properties?.Environment as
      | { Variables?: Record<string, unknown> }
      | undefined)?.Variables ?? {}
  );
}

describe.each(Object.entries(DOMAIN_MODES))(
  "predictions launch (%s)",
  (_mode, overrides) => {
    const synth = () => synthFanwire(overrides);

    test("the Api has PREDICTIONS_ENABLED switched on", () => {
      const [, api] = functionByCommand(
        synth().json(STACK_NAMES.app),
        API_COMMAND,
      );
      expect(variables(api).PREDICTIONS_ENABLED).toBe("true");
    });

    test("no other function in any stack carries PREDICTIONS_ENABLED", () => {
      const [apiId] = functionByCommand(
        synth().json(STACK_NAMES.app),
        API_COMMAND,
      );
      const walked: string[] = [];
      const carriers: string[] = [];
      for (const stack of synth().stackNames()) {
        const functions = resourcesOfType(
          synth().json(stack),
          "AWS::Lambda::Function",
        );
        for (const [id, fn] of Object.entries(functions)) {
          const key = `${stack}/${id}`;
          walked.push(key);
          const isApi = stack === STACK_NAMES.app && id === apiId;
          if (!isApi && "PREDICTIONS_ENABLED" in variables(fn))
            carriers.push(key);
        }
      }
      expect(walked.length).toBeGreaterThan(1);
      expect(walked).toContain(`${STACK_NAMES.app}/${apiId}`);
      expect(carriers).toEqual([]);
    });
  },
);
