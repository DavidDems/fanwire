# FRONTEND-087: skeleton pages for Rankings, Stats and Schedule, and stage 7

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0057 items 4, 5 and 11. These three pages show a status line while their chunk or data loads, and then the whole page appears. A skeleton of the page's own shape removes the jump, and prefetching their code while the browser is idle removes most of the wait.

## Notes

- Skeleton parity: where the page allows, render the real page component with a placeholder data shape of the typical size, so the skeleton cannot drift from the page; otherwise a fixture test compares counts. `ProfileLoading` is the existing example of a skeleton module the route table imports statically.
- Stage 7 prefetches code only. Data starts on a link's hover or focus, through the page's own query key, so a visit doesn't fetch every page's data.
- Split into one PR per page if it grows; the contract still applies to each.
