# Marking the joints: poses.json

```json
{
 "name": "MyDance", "photo_fps": 10, "height_px": 610, "loop": true, "box": [300, 40, 800, 720],
 "poses": [
  {"photo": 0,
   "pts": {"rs": [505,190], "re": [470,265], "rw": [500,330], "ls": [585,190], "le": [622,262], "lw": [600,325],
           "rh": [522,375], "rk": [515,505], "ra": [510,635], "lh": [568,375], "lk": [578,505], "la": [585,635]},
   "depth": {"rua": 10, "rla": 45, "lua": 10, "lla": 45},
   "chest_yaw": 15, "hips_yaw": 5, "head": {"yaw": 0, "pitch": 5, "roll": 0}, "floor": "RL"},
  {"photo": 40, "same_as": 0}
 ]
}
```

**pts**, in photo pixels as on the grid: shoulder `s`, elbow `e`, wrist `w`, hip `h`, knee `k`, ankle `a`, with `r` or `l` for the **dancer's own** right and left. When the dancer faces the camera, their right side is on the left of the picture. Mark the middle of the joint, not the edge of the clothes. A hidden joint still needs a point: take it from the photos just before and after. When the dancer turns around, right and left swap places in the picture; follow each limb through the photos.

**height_px**: head to sole in pixels if the dancer stood straight. Take it from the most upright photo. If the dancer comes nearer or the camera zooms, give that pose `"zoom": 1.15`.

## Depth: the part that decides the quality

A photo shows directions in the picture well and depth badly. In a blind test on a known dance, nearly all of the arm error was depth: arms left without a depth were 30° off on average, and with a depth judged for every arm about 15°. So give all four arm parts a depth in every pose. Legs need it when bent or kicking.

`depth` of `rua` `rla` (right upper arm, right lower arm), `rth` `rsh` (right thigh, right shin), and the same with `l`, is the angle in degrees that the far end points **towards the camera**: 0 flat in the picture, 90 straight at the camera, negative away from it. `"+"` or `"-"` lets the solver work out the angle from how short the limb looks; use it only when both end points are certain.

What to look at, in this order:
1. **What covers what.** A forearm in front of the chest or face is nearer: positive. An arm partly hidden by the body: negative.
2. **The ends.** Seeing the palm or fist end-on means the forearm points at you: 60 to 90. Seeing the shoulder cap or the elbow from behind means the limb runs away.
3. **Length.** Full length means under 20 either way. 0.85 of its length is about 30, 0.7 is 45, 0.5 is 60.
4. **The photos before and after.** Limbs move smoothly, so depth does too. A sign that flips for one photo is a mistake.
5. **The body.** Elbows rarely go far behind the back, bent forearms nearly always come forward, knees only bend backwards: a bent knee has `th` positive and `sh` negative when facing the camera. With the back to the camera the signs swap.

## Turning

All in degrees: 0 faces the camera, positive turns towards the **right of the picture**, 90 is a side view, 180 the back.
- `chest_yaw`, `hips_yaw` (same as the chest if left out). Judge from how narrow the shoulders look and which side of the chest shows. Hips and chest often turn against each other; that twist is much of a dance's character.
- For a full spin keep counting (170, 190, 260), with key photos less than 130° apart.
- `head`: `yaw`, `pitch` (positive looks up), `roll` (positive tips towards the right of the picture). Without it the head follows the chest.
- `lean`: degrees that the upper body leans towards the camera. A sideways lean comes from the points.
- `chest_tilt`, `hips_tilt`: degrees that the dancer's right side is higher. They come from the shoulder and hip points if left out; give them when a raised arm or loose clothes mislead the points, or for a clear hip pop.

## Feet and floor

- `floor`: which feet stand on the ground, `"RL"` (default), `"R"`, `"L"` or `""` in the air. A foot planted in two neighbouring poses is pinned, so it does not slide. A foot that steps needs a pose in between without its letter.
- `slide`: `"R"`, `"L"` or `"RL"` for a foot that glides over the floor on purpose.
- `air`: height of a jump, as a part of the dancer's height (0.1 is a small hop).
- `toes`: `{"r": 30, "l": -10}`, where the foot points, same rule as the yaws. `heel`: `{"r": 35}`, heel lifted, in degrees. `point`: toes pointed, for a foot in the air.
- `near`: steps towards the camera (positive) as a part of the height, which the picture cannot show.
- `hand`: `{"r": 40}` bends the hand forwards at the wrist.

## Other settings at the top

- `body`: `"human"` (default) or `"r15"` when the video itself shows a blocky Roblox character. Then mark the middle line of each block.
- `mirror`: `true` swaps left and right in the result. Mark the photos as you see them.
- `loop`: `true` with a last pose `{"photo": N, "same_as": <first photo>}` at the moment where the dance starts again.
- `fps`: of the result, 30 if left out.
