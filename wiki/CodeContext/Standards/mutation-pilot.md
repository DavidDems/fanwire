---
type: runbook
---

# Advisory mutation pilot

Run from the repository root. Each disposable container runs one mutation
worker against synthetic fixtures. The backend covers transitions between
media states. The frontend covers installation of the current identity-token
provider and exercises its behaviour on the wire with MSW.

The isolated frontend lock pins Stryker core and its Vitest runner to 10.1.1.
Its core-scoped minimatch override pins 11.0.10 to avoid the vulnerable 10.x
range and the subsequent 11.0.6–11.0.9 cache-key finding. Review this major
transitive override with the lockfile; remove it when Stryker accepts a
patched version directly. The mutation image uses Node 26 and the application's
Vitest. Runner compatibility and audit results do not establish a mutation score.

1. Build the backend test image with the optional mutation extra.

   ```powershell
   docker build --target mutation -f docker/backend.Dockerfile -t track50-pilot-backend:mutation .
   ```

2. Run mutmut. Record the elapsed time, killed, surviving, uncovered, timeout
   and error counts. A successful exit can include survivors.

   ```powershell
   docker run --rm --network none track50-pilot-backend:mutation
   ```

3. Build the frontend test image with the isolated Stryker lockfile.

   ```powershell
   docker build --target mutation -f docker/frontend.Dockerfile -t track50-pilot-frontend:mutation .
   ```

4. Run Stryker. Read the summary by file. Both the signed-in and guest
   request checks use the normal Vite test configuration.

   ```powershell
   docker run --rm --network none track50-pilot-frontend:mutation
   ```

5. Repeat steps 2 and 4 to validate the counts with empty caches. Record
   image build time separately from runner time. The pilot is local and
   advisory. Record CI minutes from an actual approved CI run if one is
   commissioned.

6. For a survivor, inspect the change and name the observable behaviour it
   alters. Add a regression that fails with that mutation applied and
   passes on the original. Record a rationale for equivalent changes and
   repeat the clean run. Keep the database and browser suites for
   properties outside these two fixtures.
