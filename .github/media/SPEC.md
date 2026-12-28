# Shwapno Price Monitor: launch film spec

**Goal.** Four groceries, two totals: show what choosing the day is worth.

**Idea.** One take. A till prints a receipt from the first frame until it is torn off.

## Output

1920 × 1080, 30 fps, 20.7 s (621 frames), H.264 with AAC sound, no voiceover. Built as HTML with a paused GSAP timeline and rendered frame by frame with HyperFrames.

## Time

Music at 104.45 BPM: one beat is 0.574 s, or 17.2 frames. Cuts and landings are placed against that beat.

## Look

- Till red `#d40f2b`, paper white, ink `#1a1111`
- Libre Franklin 900, Martian Mono for figures
- Receipt 1000 px wide, photo disc 680 px

## Motion

- Paper only moves up, in 12 px steps like a thermal printer, linear
- Photos roll in with each line and leave upwards
- The tear is a zigzag edge that crosses the frame in 0.75 s
- Titles stand still once they have landed; the end card holds

## Shots

| Time | Frames | What happens |
|---|---|---|
| 0 to 1.5 s | 0 to 44 | "What did it cost before?" |
| 1.5 to 3.8 s | 45 to 113 | Golda prawn: ৳1,850 to ৳1,050 |
| 3.8 to 6.1 s | 114 to 182 | Malta orange: ৳385 to ৳279 |
| 6.1 to 8.4 s | 183 to 251 | Katla: ৳420 to ৳320 |
| 8.4 to 10.4 s | 252 to 311 | Green chilli: ৳360 to ৳140 |
| 10.4 to 14 s | 312 to 419 | ৳3,015 at their highest, ৳1,789 today, ৳1,226 kept |
| 14 to 17 s | 420 to 509 | 5,548 products, 332 real lows; the page is printed too |
| 17 to 20.7 s | 510 to 620 | Tear; end card |

## Not allowed

No cuts before 17.0 s, no crumpled paper, no hands. No dark void with a glow, no purple gradient, no invented numbers or reviews.

## Facts

- Every price, date and total comes from this repo's own recorded data. The dashboard on screen is the live page.
- A price counts as a low only if it has been at least 3% and ৳1 higher before.

## Sound

Music: Mixkit, free licence. Effects: Pixabay licence. The sounds sit on visible actions.
