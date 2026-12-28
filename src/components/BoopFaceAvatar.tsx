import { useEffect, useRef, useState } from "react";

import type { BoopFace as BoopFaceElement, BoopFaceAction } from "boopface";
import { BoopFace } from "boopface/react";

import { avatarMarks, type AvatarKind } from "@/lib/avatar-marks";
import { CHROME_EYES, CHROME_GRADIENT, MAUS_COLORS, type MausColor, type MausMotion, type MausState } from "@/lib/mascot";
import { mascotBodyColorSchema, mascotFaceInk, type MascotFaceColor } from "../../shared/bot-avatar";

/** What the agent is doing, as the BoopFace expression that shows it. */
const STATE_ACTION = {
  sleeping: "sleep",
  waking: "wake",
  idle: "idle",
  listening: "listening",
  thinking: "think",
  searching: "observe",
  working: "waiting-wave",
  excited: "bounce",
  surprised: "surprise",
  suspicious: "wary",
  angry: "angry",
  drowsy: "doze",
  happy: "affirm",
  curious: "observe",
  confused: "dizzy",
  bored: "bored",
  proud: "smug",
  shy: "puppy-eyes",
  sad: "bow",
  laughing: "bounce",
  scared: "surprise",
  playful: "wink",
  celebrate: "bounce",
  orbit: "shape-wait",
  radar: "inspect",
  progress: "waiting",
  spawning: "wake",
  humming: "beat",
  loading: "waiting",
  dictating: "listening",
  sending: "fly-up",
  receiving: "affirm",
  uploading: "waiting",
  writing: "input",
  notifying: "surprise",
  alerting: "wary",
  bouncing: "bounce",
  dragging: "shape-wait",
  "powering-down": "sleep",
} satisfies Record<MausState, BoopFaceAction>;

/** A one-shot move plays over the state it was asked for. */
const MOTION_ACTION: Partial<Record<MausMotion, BoopFaceAction>> = {
  arrive: "wake",
  switch: "fly-right",
  customize: "smug",
  alert: "surprise",
  thinking: "think",
  working: "waiting-wave",
  launch: "fly-up",
  success: "success",
  celebrate: "bounce",
  surprise: "surprise",
  failure: "failure",
};

/** The expression a bot shows for its state, or for a one-shot motion on top of it. */
export function actionFor(state: MausState, motion: MausMotion = "none"): BoopFaceAction {
  return MOTION_ACTION[motion] ?? STATE_ACTION[state];
}

export type BoopFaceAvatarProps = {
  color: MausColor;
  state?: MausState;
  motion?: MausMotion;
  motionKey?: number;
  size?: number;
  label?: string;
  animated?: boolean;
  trackPointer?: boolean;
  faceColor?: MascotFaceColor | null;
  bodyColor?: string | null;
  /** The room-gradient the bot stands in, when its face should read on that background. */
  gradient?: [string, string, string];
  kind?: AvatarKind;
};

/** The agent's own face, drawn by BoopFace: an animated robot head that reacts to the state a bot is in. */
export function BoopFaceAvatar({
  color,
  state = "idle",
  motion = "none",
  motionKey = 0,
  size = 44,
  label,
  animated,
  trackPointer = true,
  faceColor,
  bodyColor,
  gradient,
  kind,
}: BoopFaceAvatarProps) {
  const avatar = useRef<BoopFaceElement | null>(null);
  const [ready, setReady] = useState(false);
  const action = actionFor(state, motion);

  useEffect(() => {
    if (!ready) return;
    void avatar.current?.play(action);
  }, [action, motionKey, ready]);

  const fill = mascotBodyColorSchema.safeParse(bodyColor).data ?? gradient?.[1] ?? (color === "chrome" ? CHROME_GRADIENT[1] : MAUS_COLORS[color]);
  const ink = mascotFaceInk(faceColor) ?? (color === "chrome" ? CHROME_EYES : undefined);
  return (
    <span {...avatarMarks(kind, "mascot")} className="inline-flex shrink-0">
      <BoopFace
        ref={avatar}
        size={size}
        color={fill}
        eyeColor={ink}
        pointerFollow={trackPointer}
        motion={animated === false ? "reduce" : "auto"}
        role={label ? "img" : undefined}
        aria-label={label}
        aria-hidden={label ? undefined : "true"}
        onReady={() => setReady(true)}
      />
    </span>
  );
}
