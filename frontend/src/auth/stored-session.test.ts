/**
 * The inline script of `index.html` calls a visitor a guest when nothing is
 * stored under this key, without the Cognito SDK. That is right only while the
 * SDK reads the same key, so it is checked against the real
 * `CognitoAuthService`.
 */
import { afterEach, describe, expect, it, vi } from "vitest";

import { config } from "../config";
import { CognitoAuthService } from "./CognitoAuthService";
import { storedUserKey } from "./stored-session";

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
});

describe("storedUserKey", () => {
  it("is the key the SDK reads, and without it the SDK restores nothing", async () => {
    const read = vi.spyOn(Storage.prototype, "getItem");

    const restored = await new CognitoAuthService().refreshSession();

    expect(restored).toBeNull();
    expect(read.mock.calls).toEqual([[storedUserKey(config.cognitoClientId)]]);
  });
});
