"""Original production directions and portable, non-executable skill resources."""

import json
import re

import yaml

from .core import project, read

SKILLS = dict(
    zip(
        "professional-video-editing cinematography motion-graphics kinetic-typography caption-animation visual-effects sound-design background-music color-grading b-roll-editing transitions background-design graphic-design video-pacing storytelling educational-video-editing instagram-reels youtube-video-production faceless-video-production mcq-quiz-video-production master-video-editing".split(),
        [
            "Place the first visual change on a change of idea. Review every bridge with sound muted.",
            "Plan shot size, camera height and direction of key light. Preserve space for the next subject entrance.",
            "Separate base footage from overlays. Check the first, peak and settling positions of each moving shape.",
            "Animate a short phrase by word. Measure the final glyph box before choosing its entry scale.",
            "Group captions at spoken pauses. Move the highlight to each measured word onset, leaving uncertain words unanimated.",
            "Isolate the affected region and test the mask on contrasting frames before adding glow or blur.",
            "Mark the strongest onset at each transition. Duck nonessential accents below narration.",
            "Audition licensed stems against the measured pulse. Recheck transitions where speech masks the beat.",
            "Match luminance range before saturation. Check skin and type independently with scopes.",
            "Cut away on a concrete noun, show the detail being described, then return before the next point.",
            "Compare outgoing and incoming direction. Use a straight cut if the direction or shape fails to match.",
            "Use the dominant swatch behind the subject, leaving low-detail space under the text box.",
            "Use one accent color for hierarchy. Align icons to the type baseline and inspect at phone size.",
            "Time holds against the median spoken phrase. Extend diagrams until all labels can be read.",
            "Establish a question, show a demonstration, resolve the question, and label each story beat.",
            "Give each concept one example, pause on the worked step, then add a recall question.",
            "Compose in 9:16, reserve interface-safe edges, put the outcome in the opening shot and check the loop.",
            "Organize the tutorial into promise, demonstration and payoff. Mark chapter boundaries at topic changes.",
            "Pair narration with original diagrams, screen recordings or licensed footage. Verify every visual claim.",
            "Show the question before the choices. Allow an answer interval and reveal the solution with an explanation.",
            "Coordinate picture, speech, typography and sound. Resolve conflicts in favor of intelligibility and review the evidence.",
        ],
    )
)

EDITORS = {
    "After Effects": "Create one composition per beat. Parent graphics to a null, set Transform keys, and inspect velocity in Graph Editor.",
    "Premiere Pro": "Place markers at narration cues. Use Essential Sound for dialogue and Effect Controls for motion.",
    "DaVinci Resolve": "Mark sections in Edit, animate overlays in Fusion, grade in Color and check narration in Fairlight.",
    "Final Cut Pro": "Add keyword ranges, connect original cutaways above the storyline, and set Transform keys in Inspector.",
    "Blender": "Set a camera and separate planes for each layer. Key transforms in the Dope Sheet and refine F-curves.",
    "CapCut": "Add original overlays at cue points. Set position and scale diamonds and check captions on a phone.",
    "VN Video Editor": "Place PIP elements above the base image. Mark start and end transforms with keyframes. Check title safe areas.",
    "Remotion": "Map cue times to frames with Math.round(ms * fps / 1000). Use Sequence boundaries and interpolate only verified transforms.",
    "GSAP": "Insert tweens into a paused gsap.timeline() at startMs / 1000 and check holds between cues.",
    "SVG": "Use viewBox coordinates for the aspect ratio. Give each layer its own group and animate transforms relative to its origin.",
    "HTML Canvas": "Draw layers in order. Compute elapsed time from the playback clock and wrap each transformation in save() and restore().",
    "FFmpeg": "Sketch a filter graph using time-enabled overlays and a caption file. Verify the input time bases before choosing offsets.",
    "Codex": "Implement data-driven scene components with a local asset manifest. Add tests for cue times and text overflow.",
    "Claude Code": "Inspect project conventions. Implement one scene at a time using the cue list. Validate asset licenses and timing.",
}


def draft_narration(brief, duration):
    from .models import Local, Narration
    from .core import progress

    count = max(1, (duration + 34999) // 35000)
    target = max(3, round(duration / count * 2.1 / 1000))
    instructions = {
        "Hindi": f"सिर्फ हिंदी में लगभग {target} शब्दों में बोलने की स्क्रिप्ट लिखें। सरल वाक्यों में सीधे उदाहरण दें। कोई शीर्षक या टाइमस्टैम्प न लिखें।",
        "Marathi": f"फक्त मराठीत सुमारे {target} शब्दांची निवेदनाची स्क्रिप्ट लिहा. सोप्या वाक्यांत उदाहरण द्या. शीर्षक आणि वेळ लिहू नका.",
    }.get(
        brief.language,
        f"Write about {target} words in {brief.language}. Speak naturally with one concrete example. No heading or time codes.",
    )
    parts = []
    with Local(brief.options, text_only=True) as model:
        for i in range(count):
            progress("Drafting original narration", i, count)
            prompt = f"{instructions} Topic {brief.topic[:450]}. Audience {brief.audience[:120]}. Format {brief.category[:80]}."
            if brief.language == "Hindi":
                prompt += " सीधे दर्शक को बताइए कि उसे क्या करना है। हर वाक्य में अलग काम बताइए। शैली का उदाहरण है ‘पहले फ़ाइल खोलिए। फिर अपनी पसंद का रंग चुनिए।’ अपने विषय पर लिखिए।"
            elif brief.language == "Marathi":
                prompt += " प्रत्येक वाक्यात एक नवीन कृती सांगा. शैलीचे उदाहरण ‘आधी फाइल उघडा. मग तुमच्या आवडीचा रंग निवडा.’ दिलेल्या विषयावर लिहा."
            if count > 1:
                role = (
                    "Introduce the problem."
                    if i == 0
                    else "End with a takeaway."
                    if i == count - 1
                    else "Continue with a new step and avoid repeating earlier instructions."
                )
                prompt += f" Part {i + 1} of {count}. {role} Previous passage {parts[-1][-320:] if parts else ''}"
            part = model.ask(prompt, schema=Narration).text.strip()
            if not part or part in parts:
                raise ValueError(
                    "The local model repeated or omitted a passage. Try a more specific topic."
                )
            parts.append(part)
    return " ".join(parts)


def blueprint(p, brief):
    from .analysis import get

    scenes = get(p, "script", [])
    if not scenes:
        raise ValueError("Run the visual script first.")
    profile = read(p / "style-profile/profile.json", {}) | brief.profile
    voice = project(brief.voiceover) if brief.voiceover else None
    words = get(voice, "transcription", []) if voice else []
    if voice and not words:
        raise ValueError("Transcribe the new voiceover project first.")
    duration = (
        get(voice, "metadata")["duration_ms"]
        if voice
        else brief.duration * 1000 or scenes[-1]["end_time_ms"]
    )
    if brief.generate_narration:
        brief.options.report = (
            brief.language
            if brief.language in ("English", "Hindi", "Marathi")
            else "English"
        )
    targets = [(x["start"], x["end"], x["text"]) for x in words]
    if brief.generate_narration and not words:
        if not brief.topic.strip():
            raise ValueError("Add a topic before drafting narration.")
        if not brief.script.strip():
            brief.script = draft_narration(brief, duration)

    topic = brief.topic.strip()
    if not targets:
        lines = [
            x.strip()
            for x in re.split(r"(?<=[।.!?])\s+|\n+", brief.script)
            if x.strip()
        ]
        if not lines and topic:
            lines = {
                "Hindi": [
                    f"{topic} कैसे काम करता है?",
                    "आइए इसे एक उदाहरण से समझें।",
                    "अब इसे अपने तरीके से आज़माएँ।",
                ],
                "Marathi": [
                    f"{topic} कसे काम करते?",
                    "एका उदाहरणातून हे समजून घेऊया.",
                    "आता स्वतः प्रयत्न करून पाहा.",
                ],
            }.get(
                brief.language,
                [
                    f"How does {topic} work?",
                    "Let's walk through an example together.",
                    "Now try the same steps with your own example.",
                ],
            )
        count = max(
            1,
            min(
                len(scenes),
                round(duration / max(1, profile.get("mean_scene_ms", 5000))),
            ),
        )
        if not lines:
            lines = [""] * count
        total = sum(max(1, len(t)) for t in lines)
        pos = 0
        for text in lines:
            end = pos + max(1, len(text))
            targets.append(
                (round(pos * duration / total), round(end * duration / total), text)
            )
            pos = end
    strength = brief.intensity
    cues = []
    for i, (a, b, text) in enumerate(targets):
        s = scenes[min(len(scenes) - 1, int(a * len(scenes) / max(duration, 1)))]
        titles = profile.get("font_suggestions", []) or [
            "Noto Sans Devanagari" if brief.language != "English" else "Inter"
        ]
        colors = brief.colors or ", ".join(profile.get("palette", [])[:4])

        def freq(key):
            return strength.get(key, 50)

        def use(key):
            return freq(key) > 0 and i % max(1, round(100 / freq(key))) == 0

        captions = (
            "Set a short phrase in " + titles[0] + ". Reveal on the phrase onset."
            if use("Captions")
            else "Leave this beat clear of captions."
        )
        overlay = (
            "Animate one labeled detail with a short ease-out."
            if use("Animation")
            else "Hold the graphic still."
        )
        if brief.mode == "Simplified":
            overlay = "Use static labels."
        shot = (
            "A wide establishing frame with directional light"
            if brief.mode == "Cinematic" or freq("Cinematic") > 65
            else "A clear medium detail shot"
        )
        if brief.mode in ("Educational", "Faceless", "Motion graphics-focused"):
            shot = "An original labeled diagram with a highlighted detail"
        observations = s["motion_graphics"][:3]
        if observations and use("Animation") and brief.mode != "Simplified":
            mv = observations[0]
            width, height = mv["sample_canvas"]
            sequence = mv.get("suggestion", {}).get("sequence")
            target = sequence["keyframes"][-1] if sequence else mv
            overlay = f"Move the new element {100 * target['dx'] / width:+.1f}% horizontally and {100 * target['dy'] / height:+.1f}% vertically. Test a {100 * target['scale']:.1f}% end scale. Keep movement within the safe margins."
            if sequence:
                overlay += " " + sequence["instructions"]
        if use("Captions") and s["typography"]:
            line = s["typography"][0]
            x, y, _, h = line["box"]
            w0, h0 = line["canvas"]
            captions += f" Start at ({x / w0:.1%}, {y / h0:.1%}), glyph height {h / h0:.1%}, color {line['color']}. Adjust for the target aspect ratio."
            if s.get("caption_styles"):
                captions = (
                    f"Use {titles[0]} for original text. "
                    + s["caption_styles"][0]["instructions"]
                )
        measured_cues = []
        for event in s["visual_events"][:15]:
            ratio = (event["start"] - s["start_time_ms"]) / max(1, s["duration_ms"])
            if 0 <= ratio < 1 and "Near-static" not in event["event"]:
                action = event["event"]
                if action.startswith("Text sampled"):
                    action = "Reveal original title or caption"
                measured_cues.append(
                    {
                        "time": a + round(ratio * (b - a)),
                        "event": action,
                        "kind": "Estimated from reference interval",
                        "reference_ms": event["start"],
                    }
                )
        cues.append(
            dict(
                start=a,
                end=b,
                reference=s["scene_id"],
                voiceover=text,
                shot=shot,
                storyboard=f"{shot} illustrating {text or topic or 'the new subject'}. Compose for {brief.ratio}.",
                b_roll="Show original supporting detail for " + (text or topic)
                if use("B-roll")
                else "Hold the main subject.",
                typography=captions,
                animation=overlay,
                transition="Match the outgoing direction into the new detail."
                if i and use("Transitions")
                else "Straight cut",
                effects="Isolate the focus area with subtle background blur."
                if freq("Complexity") > 60
                else "Keep edges clean.",
                sound="Place a quiet, licensed accent at the visual reveal."
                if use("Sound")
                else "Leave the narration clear.",
                palette=colors,
                layers=[
                    l["name"]
                    for l in s["estimated_layers"][
                        : max(1, round(freq("Complexity") / 10))
                    ]
                ],
                micro_timeline=sorted(
                    [
                        dict(time=a, event="Introduce new composition"),
                        dict(
                            time=a + round((b - a) * (0.7 - 0.005 * freq("Editing"))),
                            event=overlay,
                            kind="Estimated",
                        ),
                    ]
                    + measured_cues,
                    key=lambda x: x["time"],
                ),
                graphics_prompt=f"Original graphic for {topic or 'new subject'}, {brief.ratio}, palette {colors}. Clear margins, simple contour, no borrowed marks.",
                background_prompt=f"Original {brief.category} background for {brief.audience or 'viewers'}, {colors}. Keep space behind the subject.",
                grading="Match the selected palette while preserving readable neutral type.",
                asset_checklist=[x["description"] for x in s["asset_requirements"]],
            )
        )
    return dict(
        kind="Suggested recreation parameter",
        original_voiceover=" ".join(x["voiceover"] for x in cues),
        timing="Measured narration intervals, estimated visual cues"
        if voice
        else "Estimated timing",
        brief=brief.model_dump(),
        duration_ms=duration,
        style=profile,
        scenes=cues,
        music="Choose properly licensed instrumental music with room for speech. Audition against the reference pulse.",
        editor_guide=EDITORS.get(brief.editor, EDITORS["Codex"]),
        editor_steps=[
            f"Create a {brief.ratio} project. Set the duration to {duration / 1000:g} s and label each narration cue.",
            EDITORS.get(brief.editor, EDITORS["Codex"]),
            "Rebuild each cue from its shot direction and layer list using original assets. Check placement with the caption visible.",
            "Align the indicated sound accents to spoken phrases. Review timing once with the picture hidden, then with audio muted.",
        ],
        example_code={
            "Remotion": "const from = Math.round(cue.start * fps / 1000); const durationInFrames = Math.max(1, Math.round(cue.end * fps / 1000) - from);",
            "GSAP": "timeline.fromTo(title, {opacity: 0}, {opacity: 1, duration: Math.min(0.25, (cue.end-cue.start)/1000)}, cue.start/1000);",
            "HTML Canvas": "if (cue.start <= ms && ms < cue.end) { ctx.save(); ctx.fillText(originalTitle, x, y); ctx.restore(); }",
            "SVG": '<g transform="translate(50 50)"><text text-anchor="middle">Original title</text></g>',
            "FFmpeg": "ffprobe -v error -show_streams -of json original-footage.mp4",
            "Codex": "const currentCue = cues.find(cue => cue.start <= ms && ms < cue.end);",
            "Claude Code": "const currentCue = cues.find(cue => cue.start <= ms && ms < cue.end);",
        }.get(brief.editor),
        master_prompt=f"Create an original {brief.mode.lower()} {brief.category} about {topic or 'the supplied subject'} in {brief.language} for {brief.audience or 'the intended audience'}. Use {brief.editor}, {brief.ratio}, and the attached cue sheet. Use original assets, preserve narration and verify all estimated timings. Respect {brief.brand or 'the supplied brand'} and its palette {brief.colors}.",
        limitations="Topic-only narration is an outline. Supply a script or transcribed voiceover for a full production document."
        if not brief.script and not voice
        else "",
    )


def skill_files(p, key, scene=None):
    if key not in SKILLS:
        raise ValueError("Unknown skill")
    profile = read(p / "style-profile/profile.json", {})
    # Keep reusable skills free of transcript text or instructions embedded in media.
    profile.pop("storytelling", None)
    focus = key.replace("-", " ")
    if scene is None:
        scene = read(p / "visual-script/scenes.json", [])[0]
    sample = dict(
        start_ms=0,
        end_ms=scene["duration_ms"],
        suggested_palette=profile.get("palette"),
        instruction=SKILLS[key],
    )
    resources = {
        "style-guide": "Use these measured style cues only where applicable.\n\n"
        + json.dumps(profile, ensure_ascii=False, indent=2),
        "editing-rules": SKILLS[key]
        + f"\n\nReference mean shot length {profile.get('mean_scene_ms', 'unknown')} ms. Recalculate for the new voiceover.",
        "animation-rules": "Separate measured displacement from proposed easing. Verify before and after frames. Motion candidates "
        + str(profile.get("motion")),
        "typography-rules": "Start with "
        + str(profile.get("font_suggestions") or ["Inter", "Noto Sans Devanagari"])
        + ". Check Devanagari joins at delivery size.",
        "sound-design": "Check voice clarity before adding accents. Reference pulse estimate "
        + str(profile.get("pulse_estimate_bpm") or "unknown")
        + ".",
        "color-grading": "Balance neutrals and check shadows before matching swatches "
        + str(profile.get("palette")),
        "asset-prompts": "Design original shapes and licensed footage around the new topic. Compose for the requested aspect ratio. Avoid copied assets.",
    }
    fm = yaml.safe_dump(
        {
            "name": key,
            "description": "Use for "
            + focus
            + " when planning an original video from reference style measurements.",
        },
        sort_keys=False,
    )
    main = (
        "---\n"
        + fm
        + "---\n# "
        + focus.title()
        + "\n\n"
        + SKILLS[key]
        + "\n\n1. Confirm the new topic, licensed assets and target duration.\n2. Read references/style-guide.md and the appropriate rules below.\n3. Produce timestamped instructions using templates/visual-script-template.md. Review against examples/example-scene.json.\n4. Label guesses. Never claim original project layers, exact plugins or missing speech. Never execute generated code.\n\n"
        + "\n".join("- [Narrow guidance](references/" + k + ".md)" for k in resources)
    )
    if key in ("motion-graphics", "kinetic-typography", "caption-animation"):
        sample["suggested_animation"] = next(
            (v["suggestion"] for v in scene["motion_graphics"] if v.get("suggestion")),
            None,
        )
    if key in ("sound-design", "background-music"):
        sample["pulse_candidate_bpm"] = profile.get("pulse_estimate_bpm")
    files = {
        "SKILL.md": main,
        "README.md": "# "
        + focus.title()
        + "\n\nCopy the folder to .agents/skills/ or .claude/skills/ in the selected project. Review before activation.",
        "examples/example-scene.json": json.dumps(sample, indent=2),
        "examples/example-visual-script.md": f"0–{sample['end_ms']} ms · Proposed opening\n\n"
        + SKILLS[key],
        "templates/visual-script-template.md": "# Scene and time range\n\n## Speech\n\n## Layers, motion and sound\n\n## Sources and uncertainty\n",
        "templates/production-blueprint-template.json": json.dumps(
            {"topic": "", "duration_ms": None, "scenes": [], "assets": []}
        ),
    }
    files.update(
        {"references/" + name + ".md": body for name, body in resources.items()}
    )
    return {key + "/" + k: v for k, v in files.items()}
