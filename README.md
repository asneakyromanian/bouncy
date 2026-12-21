# Bouncy

A skill for Claude Code. You give it a dance video (a link or a file). It rebuilds the dance on an R15 Roblox character in Blender.

![iShowSpeed's Balun dance on the left, the same dance on an R15 Roblox character on the right](examples/balun.webp)

*Left: the original by [iShowSpeed on TikTok](https://www.tiktok.com/@ishowspeed/video/7715653287764102431). Right: what the skill made from it. The original clip belongs to its creator; this project is not affiliated with the creator. The rig in this video is [MrXen0's Blocky R15 Rig](https://mrxen0.gumroad.com/l/xrdqsb); it is not included here.*

You get:

- a Blender file with the animated character, or with your own R15 rig
- a `.rbxmx` animation to drag into Roblox Studio
- a video with the original beside the character

## How it works

1. The video plays in the browser and photos are taken from the screen, 30 a second. The video itself is not downloaded.
2. MediaPipe finds the shoulders, elbows, wrists, hips, knees and feet in every photo.
3. The scripts turn these points into R15 joint rotations at 30 or 60 fps. Resting feet are kept on the floor.
4. Blender builds the character, and photo and character are compared pose by pose.

## What you need

- Windows (the photos from the screen and the sound recorder use Windows functions)
- [Claude Code](https://claude.com/claude-code), with a browser it can use for video links
- [Blender](https://www.blender.org/) (made with 5.3)
- Python 3.11 or 3.12, and [ffmpeg](https://ffmpeg.org/) on the PATH
- MediaPipe's model file `pose_landmarker_heavy.task` in `~/.cache/dance-to-roblox/`. Claude asks before it downloads this file.

## Install

Clone this repository into your skills folder, then install the Python packages:

```powershell
git clone https://github.com/asneakyromanian/bouncy.git "$env:USERPROFILE\.claude\skills\dance-to-roblox"
pip install -r "$env:USERPROFILE\.claude\skills\dance-to-roblox\requirements.txt"
```

## Use

Give Claude a link, for example: "Recreate this dance on my R15 rig: <link>".

If you already have a video file, the scripts also work by hand:

```powershell
python scripts/grab.py file dance.mp4 MyDance/Photos --start 0 --end 12 --fps 30
python scripts/dance.py MyDance video
```

Settings go in `MyDance/dance.json`. [SKILL.md](SKILL.md) explains all of them.

## Bouncy Model

![The Bouncy Model from the front, from the side and posed](examples/bouncy_model.png)

[models/Bouncy_Model.blend](models/Bouncy_Model.blend) is an R15 character made for this project. It has the 15 Roblox part names and sizes, and a colour and a letter for every side, so you always see which way a part is turned.

- **Dance on it:** put `"rig": "C:/path/to/Bouncy_Model.blend"` in `dance.json`. Leave the IK sliders at 0 for this.
- **Pose it by hand:** select the armature, go to Pose Mode and turn the bones.
- **Move hands and feet directly (IK):** select the `Root` bone (the big circle on the floor) and set its sliders such as `IK arm left` to 1, under Bone > Custom Properties. Then show the bone collection `IK controls` in the armature's settings and move the squares.

`scripts/bouncy.py` builds the file again.

## Good to know

- How far a limb points to or from the camera is an estimate. Hidden limbs are filled in from the photos around them.
- Fingers are not animated. R15 has none.
- Importing the `.rbxmx` file into Studio has not been tested yet.
- A dance and its song can belong to someone. Check the rights before you publish or sell an emote.
