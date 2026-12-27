/**
 * The key that says whether this browser holds a session: with no name under
 * it, the Cognito SDK has no current user and restores nothing. The inline
 * script in `vite.config.ts` reads it, before the SDK's chunk has loaded.
 * `stored-session.test.ts` pins it against the SDK.
 */
export const storedUserKey = (clientId: string): string =>
  `CognitoIdentityServiceProvider.${clientId}.LastAuthUser`;
