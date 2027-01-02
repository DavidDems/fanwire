# Performance reports

Written by `.github/workflows/perf-publish.yml`. Do not edit by hand.
How to read them: `perf/README.md` on `main`.

## The first call to the live site each day

Milliseconds, from a GitHub computer. The difference is about what a cold start costs.

| When | First call | Next calls |
| --- | ---: | ---: |
| 2027-01-02T16:16:19Z | 798 | 164 |
| 2027-01-01T17:24:26Z | 386 | 187 |
| 2026-12-31T17:12:38Z | 797 | 301 |
| 2026-12-30T20:02:26Z | 880 | 216 |
| 2026-12-29T17:15:52Z | 353 | 120 |
| 2026-12-28T20:00:33Z | 3228 | 300 |
| 2026-12-27T16:11:00Z | 3781 | 88 |

## The app ([latest](latest/summary.md))

- [20261231T160132Z-5b216d7cb4fd](runs/20261231T160132Z-5b216d7cb4fd/summary.md)
- [20261230T020926Z-239fe031885c](runs/20261230T020926Z-239fe031885c/summary.md)
- [20261229T200235Z-72bc3a4149e0](runs/20261229T200235Z-72bc3a4149e0/summary.md)
- [20261229T190157Z-347d8960a916](runs/20261229T190157Z-347d8960a916/summary.md)
- [20261229T170000Z-e81f09101273](runs/20261229T170000Z-e81f09101273/summary.md)
- [20261229T165117Z-34c4ead44c79](runs/20261229T165117Z-34c4ead44c79/summary.md)
- [20261229T163954Z-78fbf1dba7ee](runs/20261229T163954Z-78fbf1dba7ee/summary.md)
- [20261229T051221Z-7a0346d37800](runs/20261229T051221Z-7a0346d37800/summary.md)
- [20261227T201253Z-5df3bf657438](runs/20261227T201253Z-5df3bf657438/summary.md)
- [20261227T174203Z-68f98ddc3678](runs/20261227T174203Z-68f98ddc3678/summary.md)
- [20261227T172855Z-a3d2f16c046e](runs/20261227T172855Z-a3d2f16c046e/summary.md)
- [20261227T165454Z-48455e6761f2](runs/20261227T165454Z-48455e6761f2/summary.md)
- [20261227T164812Z-1884f506f349](runs/20261227T164812Z-1884f506f349/summary.md)
- [20261227T163202Z-02c00023d2d1](runs/20261227T163202Z-02c00023d2d1/summary.md)
- [20261227T015900Z-ff7fadd66057](runs/20261227T015900Z-ff7fadd66057/summary.md)
- [20261226T202808Z-5bf49ede80ec](runs/20261226T202808Z-5bf49ede80ec/summary.md)

## The test suites ([latest](latest-suites/summary.md))

- [20261231T160047Z-5b216d7cb4fd](suites/20261231T160047Z-5b216d7cb4fd/summary.md): frontend 4.1 min, backend 3.4 min
- [20261230T020804Z-239fe031885c](suites/20261230T020804Z-239fe031885c/summary.md): backend 6.0 min, frontend 5.4 min
- [20261229T200148Z-72bc3a4149e0](suites/20261229T200148Z-72bc3a4149e0/summary.md): backend 3.3 min, frontend 3.1 min
- [20261229T190100Z-347d8960a916](suites/20261229T190100Z-347d8960a916/summary.md): backend 4.6 min, frontend 4.5 min
- [20261229T171235Z-b43e0c4f7d66](suites/20261229T171235Z-b43e0c4f7d66/summary.md): frontend 5.4 min, backend 4.3 min
- [20261229T165909Z-e81f09101273](suites/20261229T165909Z-e81f09101273/summary.md): backend 4.5 min, frontend 4.2 min
- [20261229T165034Z-34c4ead44c79](suites/20261229T165034Z-34c4ead44c79/summary.md): backend 5.8 min, frontend 4.6 min
- [20261229T163900Z-78fbf1dba7ee](suites/20261229T163900Z-78fbf1dba7ee/summary.md): backend 4.5 min, frontend 4.0 min
- [20261229T051127Z-7a0346d37800](suites/20261229T051127Z-7a0346d37800/summary.md): backend 5.8 min, frontend 4.0 min
- [20261227T202900Z-1d9fed542b8b](suites/20261227T202900Z-1d9fed542b8b/summary.md): frontend 4.6 min, backend 4.0 min
- [20261227T201155Z-5df3bf657438](suites/20261227T201155Z-5df3bf657438/summary.md): frontend 4.0 min, backend 3.7 min
- [20261227T181035Z-dbf4404044d9](suites/20261227T181035Z-dbf4404044d9/summary.md): frontend 4.6 min, backend 4.6 min
- [20261227T174059Z-68f98ddc3678](suites/20261227T174059Z-68f98ddc3678/summary.md): backend 6.0 min, frontend 5.5 min
- [20261227T172808Z-a3d2f16c046e](suites/20261227T172808Z-a3d2f16c046e/summary.md): backend 3.6 min, frontend 3.3 min
- [20261227T171132Z-a70eee4b7260](suites/20261227T171132Z-a70eee4b7260/summary.md): backend 3.7 min, frontend 3.3 min
- [20261227T165405Z-48455e6761f2](suites/20261227T165405Z-48455e6761f2/summary.md): backend 4.4 min, frontend 3.1 min
- [20261227T164716Z-1884f506f349](suites/20261227T164716Z-1884f506f349/summary.md): backend 8.3 min, frontend 4.1 min
- [20261227T163118Z-02c00023d2d1](suites/20261227T163118Z-02c00023d2d1/summary.md): backend 7.3 min, frontend 5.2 min
- [20261227T015750Z-ff7fadd66057](suites/20261227T015750Z-ff7fadd66057/summary.md): backend 8.4 min, frontend 5.3 min
- [20261226T212558Z-5cfdb53d87d7](suites/20261226T212558Z-5cfdb53d87d7/summary.md): backend 8.4 min, frontend 5.4 min
- [20261226T202709Z-5bf49ede80ec](suites/20261226T202709Z-5bf49ede80ec/summary.md): backend 23.8 min, frontend 4.1 min
