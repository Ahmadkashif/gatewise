# Data

## tau-bench recorded sessions

- **Source:** https://github.com/sierra-research/tau-bench, folder `historical_trajectories`, and the simulator in `tau_bench/envs`. Fetched 2026-12-30 with `git clone --depth 1`.
- **Licence:** MIT, read in the repository's `LICENSE` file on 2026-12-30: "MIT License, Copyright (c) 2024 Sierra". The notice is copied below, as the licence asks.
- **In this repo:** `src/gatewise/bundled/actions.jsonl.gz` (41 KB), a table made from the sessions by `scripts/prepare.py`. It has one row per action: task number, kind of action, amount, simple counts, and whether it was wrong. It holds no conversations, names or addresses. The sessions and the simulator are not included.
- **About the data:** the customers, orders and flights are invented by the benchmark's authors. The agents were GPT-4o and Claude 3.5 Sonnet, and the customers were played by a language model.

> MIT License
>
> Copyright (c) 2024 Sierra
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.
