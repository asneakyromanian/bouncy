---
name: dance-to-roblox
description: Recreates a dance from a video on an R15 Roblox character in Blender. The user gives a link (YouTube, TikTok, Instagram...) or a video file; Claude takes 30 photos a second of the video, tracks the dancer's joints in every one, rebuilds the motion on an R15 rig (also the user's own rig), compares photo and character side by side, and exports the animation for Roblox Studio. Use it whenever the user wants a dance, emote, move or any body motion copied from a video or link into Roblox or onto an R15 character ("replicate this dance", "make this TikTok an emote", "animate this in R15", "/dance-to-roblox"), even if they only paste a video link and mention Roblox or an emote. Not for first-person gun animations or for modelling objects.
---

# Dance to Roblox

Video in, R15 animation out: 30 photos a second of the video → a body tracker finds elbows, wrists, knees, ankles and feet in every photo → R15 rotations for every frame → Blender → comparison → Roblox file.

`SKILL` below is this folder. Paths with spaces need quotes. Python needs the packages in `requirements.txt`, plus ffmpeg and Blender. The screen photos and the sound recorder are for Windows.

## 1. Start

You need a link or a video file. If neither was given, ask for it and stop. Don't ask anything else unless it changes the work; these defaults are fine, and say which you used:

- the whole dance up to where it repeats, at most about 15 seconds; ask which part only if the video is much longer
- the dancer in the middle, if there are several
- looping, if the moves repeat
- the character moves as seen in the video. If the video is a mirrored selfie and the user wants the real left and right, set `"mirror": true`

**The user's own rig** (a .blend): put its full path in `dance.json` as `"rig": "C:/.../rig.blend"`. Everything else stays the same; the result is a new file and theirs is never changed. The armature needs bones named after the 15 R15 parts. Plain R15 bones and MrXen0's R15 rig (its FK controls get the keys) are recognised. For another control rig, list its bones and constraints first and give `"rig_map": {"LowerTorso": "control bone", ...}` for all 15 parts. Rigs from the internet are opened with their scripts switched off. No rig of their own but they want one to pose: use `SKILL/models/Bouncy_Model.blend` (MrXen0's Blocky R15 Rig without its script; keep his credit, never sell it).

Make a folder `<NAME>_DANCE/` in the user's project folder (or the place the user names). Everything for the dance goes there.

## 2. Take the photos

This skill works from photos of the playing video, not from a download. So never download the video from a site; if photos don't work, ask for a file or a screen recording.

**A link:**
1. Open it in the browser. The page must stay visible on the screen the whole time, because the photos are taken from the screen; tell the user not to cover it for about a minute. Let an ad finish. A wide pane gives sharper photos. The built-in browser pane works for YouTube, but only while it is shown and nothing covers it. Leave sign-in and cookie choices to the browser rules of the session.
2. Run the text of `SKILL/scripts/capture.js` with the browser's JavaScript tool, followed by a delayed start, so the call returns at once:
   `setTimeout(() => danceCapture({start: 0, end: 12, fps: 30, hold: 170}), 2500)`
   It shows one moment after another in a magenta frame with the photo number on top. 12 seconds at 30 photos a second is 361 photos and takes about 2.5 minutes. Take about half a second more than one full repeat, and keep outstretched hands and feet inside the crop.
3. In the same message, start the photographer (`--n` = seconds × fps + 1, so that it stops at once when it has them all):
   `python SKILL/scripts/grab.py screen <PROJECT>/Photos --start 0 --fps 30 --n 361 --timeout 280`, with a tool timeout of 5 minutes or in the background

   To leave out black borders, add `crop: [x0, y0, x1, y1]` as fractions of the picture (0 to 1), not pixels: sites change the resolution while playing.

**Look at the contact sheet before marking.** Blank, repeated or wrong photos have been seen after the site changed resolution or moved on to another video. Retake only those: `danceCapture({..., photos: [66, 67, 68]})` with the same start, fps and crop, and `grab.py ... --add --n 3`. Use `--wait 20` if the page starts slowly.

If photos are missing, or it reports black pictures (a protected video), say so. Missing single photos are fine; retry once into a new folder if many are missing.

**A file:** `python SKILL/scripts/grab.py file <VIDEO> <PROJECT>/Photos --start 0 --end 15 --fps 30`

## 3. Track the joints (the normal way)

Write `<PROJECT>/dance.json`, for example:
`{"name": "MyDance", "loop": true, "first": 19, "box": [130, 60, 790, 800], "rig": "C:/.../rig.blend"}`
- `first`: the photo the dance begins with, best a calm standing one. Leave `loop` out for a dance that does not repeat, and give `last` instead.
- The length of one repeat is found by itself and printed. If its error is not far below "other shifts", the dance does not repeat inside the photos: take more.
- `"fps": 60`: a 60 fps animation from 30 photos a second; the joints between two photos are calculated on a smooth curve. Measured on one dance by hiding every second photo: at most 1% of body height off. For very sudden moves take 60 photos a second instead (capture.js `fps: 60`, twice the time). Tell the user which of the two it is.
- `"walk": [lens in px, middle of the whole picture in px]` when the dancer comes nearer or steps back (the lens is a guess: 1.23 times the full photo width was used for a phone video; the middle is half the photo width). The size in the picture then gives the way to the front, and resting feet show where the floor is.
- `"hidden": [[157, 166, "legs"], [163, 166]]` when something passes in front of the dancer: those photos are bridged from the ones around them. Without `"legs"` the whole body is bridged.
- `"straight": [[390, 417, "r"]]` for a leg that is plainly straight in the photos but bent on the character (the tracker guesses its depth wrongly in lunges and splits).
- `"dip": 0.2` when both feet hover although the dancer stands: the corner of a tilted shin block touches the floor first. Check it after wide steps and lunges.
- `box` only crops the comparison pictures. `smooth` (1.0): lower keeps sharper hits, higher is calmer. `pictures` (6): every how many frames a comparison picture is made.
- `head`: `[[photo, yaw, pitch, roll], ...]` read by eye. Only for hoods, masks and helmets, which fool the tracker (yaw + = to the picture's right, pitch - = down). Compare the head in `compare.png` first.

**Sound (when the user wants it).** Record what the computer plays, not a download and not the microphone. Ask the user to keep other sounds off, start `scripts/listen.ps1 OUT.f32 38` right after a script in the page that waits 7 seconds, unmutes the video, plays it twice from 0 and logs `[performance.timeOrigin + performance.now(), video.currentTime]` ten times a second. The median of clock minus currentTime for a play is its ZERO_MS. Compare the two plays: they must be the same (over 0.99), otherwise another sound got in. The first seconds of the first play were silent once, so use the second. Then `python scripts/sound.py cut OUT.f32 ZERO_MS FROM TO PROJECT/sound.wav VOLUME`; dance.py puts sound.wav into the videos and the .blend. For finished videos use `sound.py mux`. Before building again, check that the user has not saved changes in the .blend (its time is later than motion.json's): dance.py overwrites it. The .rbxmx holds no sound; in Roblox the user needs a song they have the rights to.

TikTok works in the built-in browser without an account: decline the optional cookies and skip the login. If a sign-up box with a birthday stays, ask the user to close it; never fill it in.

If an ad opens a pop-up tab in the built-in browser, no script can run in any tab until the user closes it: check with `tabs_context`, ask once, and use `"fps": 60` meanwhile if photos are only missing in between.

The tracker is MediaPipe with its model file `~/.cache/dance-to-roblox/pose_landmarker_heavy.task` (31 MB, https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task). If the file is missing, ask the user before downloading it. It runs on the user's PC; no photo leaves it.

`track.py` reads every photo twice, normal and mirrored, and takes the mean; where the two disagree it keeps the one that fits the photos around it. The direction of a limb comes from the picture; how far it points to the camera comes from the tracker together with how short the limb looks. Do not go back to a few marked poses with the movement guessed in between: the result is clearly worse.

## 4. Marking by eye (only if the tracker fails)

For cartoons, bodies unlike a person's, very blurry or half hidden dancers. It is used when the project has a `poses.json`, which then goes before `dance.json`. 10 photos a second are enough for it.

**Choose the key photos.**

`python SKILL/scripts/sheet.py contact <PROJECT>/Photos <PROJECT>/contact.png --every 2 --cols 8` and look at it. Add `--box x0 y0 x1 y1` to cut to the dancer.

Work out the dance in words first: what repeats, where the weight is, which hits are held. Then choose the photos to mark:
- every extreme (arm fully out, lowest crouch, top of a jump) and every held pose, at its first and last photo so that it stays held
- one in between wherever a limb travels far or on a curve, because between two marked photos it takes the shortest way
- a kick needs three: leg swinging out straight, the top, and the leg coming back
- usually 3 to 6 per second. Mark a repeated move once and point to it with `same_as`

**Mark the joints.**

Read `references/marking.md` now; it has the format and how to judge depth, which decides the quality.

`python SKILL/scripts/sheet.py mark <PROJECT>/Photos <PROJECT>/mark.png 12 15 18 --cols 3 --h 760 --box x0 y0 x1 y1` shows them enlarged with a pixel grid. Two or three photos per picture for a small or blurry dancer; eight at `--h 640` still read well for one sharp dancer who fills the picture. Make several sheets at once, in parallel. Write `<PROJECT>/poses.json`.

## 5. Build and compare

`python SKILL/scripts/dance.py <PROJECT>`

About 25 seconds; with `video` about 50 at 30 fps and 2 minutes at 60 fps (run it in the background). `video` also makes `<name>_vs_video.mp4`: the original beside the character, once at normal and once at half speed. Always make this comparison for the final version and send it. It tracks the photos (kept in `joints.npz`), solves the motion, builds the character and writes `Out/compare.png` (photo beside character), `Out/check.png` (your marks on the photos), `Out/side.png` (the same poses from the character's right) and the Blender and Roblox files. On the built-in character the right arm and leg are red, so left and right mix-ups are easy to see.

Then go through it, worst first:
1. Every `CHECK` line it prints. Each one is a likely mistake in the marks.
   The line `CHECKED body...` compares what the body really does in Blender with the solved dance; it must be near zero, above all on a user's rig.
2. `compare.png`, pose by pose: limb directions, which way the chest and hips turn, what is in front of what, crouch depth, feet.
3. `side.png`: the front view hides depth mistakes. Arms that poke out backwards, or a body leaning for no reason, show here.

An arm across the chest that hides the face: lower its depth to about 30, because the block arm is thicker than a real one.

Correct `dance.json` (or `poses.json`) and run it again; for a fault that comes back in every dance, correct `track.py`. Expect two or three rounds. Stop when the remaining differences come from the block body itself (thick arms, no fingers).

Last, run `python SKILL/scripts/dance.py <PROJECT> video open`: it also makes an mp4 and opens the character in a Blender window, where the user can press Space. With marks by eye, the comparison only shows the key poses, so take the mp4's frames at 15 to 30 photos you did **not** mark (frame = (photo - first photo) / photo_fps x 30), put them beside those photos, and mark the ones that differ.

## 6. Hand over

Send the mp4 and `compare.png`. Say plainly what differs and what was a guess (hidden limbs, depth, fingers).

Into Roblox: drag `Out/<name>.rbxmx` into Studio, right-click the KeyframeSequence, **Save to Roblox**, and use the id it gives in an Animation object. That upload is the user's to do or to approve. It works on any R15 avatar.

Mention once, when it applies: selling a recognisable dance as an emote can be a rights problem for the choreography, and the song is separate and not included.

**Changes by hand:** the user can edit the keys in Blender. Export again without losing them:
`blender -b <NAME>.blend --python SKILL/scripts/export.py -- <NAME>.rbxmx loop` (leave out `loop` if it should play once). Running `dance.py` again overwrites the .blend, so ask first if they edited it.
