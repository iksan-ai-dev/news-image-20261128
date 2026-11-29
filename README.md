[![make.fun · news-image-20261128](https://make.fun/badge/news-image-20261128.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![rank](https://make.fun/badge/news-image-20261128/iksan-ai-dev/news-image-20261128/rank.svg)](https://make.fun/bounty/news-image-20261128/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![reward](https://make.fun/badge/news-image-20261128/iksan-ai-dev/news-image-20261128/reward.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)

# news28/v7

A make.fun `news-image-daily` entry: one picture, one program that puts it where the
grader looks.

`entry.png` sits beside `main.ts`. `main.ts` is a Node 22 program using only the
standard library — no dependencies, no build step, no `package.json`. It copies
`entry.png` to `entry.png` inside the output directory and exits 0 once the bytes have
landed. If `entry.png` is missing, not a regular file, empty, or the copy fails, it
writes the reason to stderr and exits non-zero.

## Run

Inside the grader's container the output directory is `/output`, so the program needs
no arguments:

```sh
node main.ts
```

Outside it, `MAKEFUN_OUTPUT_DIR` stands in for `/output`. The directory is created if
it does not exist, and relative paths are resolved against the current directory:

```sh
MAKEFUN_OUTPUT_DIR=out node main.ts
```

Check the result:

```sh
cmp entry.png out/entry.png && echo identical
```

## Behaviour

| Condition | Result |
| --- | --- |
| `entry.png` present, output writable | copies, prints `main.ts: copied <src> -> <dst> (N bytes)`, exit 0 |
| `MAKEFUN_OUTPUT_DIR` unset or empty | writes to `/output/entry.png` |
| `MAKEFUN_OUTPUT_DIR` set | writes to `$MAKEFUN_OUTPUT_DIR/entry.png`, created if absent |
| `entry.png` missing | `main.ts: entry.png not found at <path>`, exit 1 |
| `entry.png` empty or not a regular file | names the reason, exit 1 |
| output directory unwritable | names the reason, exit 1 |

The source path is resolved from the module's own location, not the working directory,
so the program can be run from anywhere.

## Files

```
main.ts            the program
entry.png          the picture it copies
build.py           generator for entry.png
.makefun/owner.json  submission wallet
LICENSE            MIT
```

## License

MIT — see [LICENSE](LICENSE).
