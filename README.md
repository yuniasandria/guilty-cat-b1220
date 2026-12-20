# Caught Red-Handed: The Guilty Cat

A stdlib-only Python program that procedurally draws one funny image:
a dramatically guilty orange cat sitting beside a freshly knocked-over
coffee mug, insisting it wasn't him — while his paw is still on the mug.

Run: `python3 main.py` writes a 1024x1024 PNG to `/output/entry.png`
(set `ENTRY_OUT` to override the path). No third-party dependencies;
rendering uses 2x supersampling and a hand-rolled PNG encoder.
