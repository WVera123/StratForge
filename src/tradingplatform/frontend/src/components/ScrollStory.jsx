import { useEffect, useRef, useState } from "react";
import { createStory } from "./scrollStory/storyEngine";
import "../css/scroll-story.css";

const STAGE_WIDTH = 1920;
// Tallest card in the film (Review & refine) in stage pixels; the story scales
// to the full page width unless that would make this card taller than the
// space under the step rail.
const CARD_HEIGHT = 800;
const EASE = 0.18;
// A step starts playing when its panel top reaches this share of the viewport.
const START_SHARE = 0.42;
// Scroll distance per second of film, as a share of the viewport height.
const SCROLL_PER_SECOND = 0.12;
// The opening question rises in as soon as its panel comes up from the
// bottom, between these two shares of the viewport height.
const HOOK_START_SHARE = 0.95;
const HOOK_END_SHARE = 0.6;

// Panels from top to bottom. Review & refine is split in two so the metrics
// get their own panel; the out-of-sample zoom runs on into paper trading, as
// one continuous shot.
const PANELS = ["hook", 0, 1, 2, "review", "live", 5, "end"];
// Panels with looping effects (pulsing dots) keep updating while scrolling stops.
const LOOPING = new Set(["live", 5]);

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

function headerOffset() {
  const header = document.querySelector(".app-header");
  return header ? header.getBoundingClientRect().height : 0;
}

// Where a step has finished playing: just under the header.
function finishLine() {
  return headerOffset() + 16;
}

// Step on the rail for a panel at film time `time`.
function stepOf(key, steps, time) {
  if (key === "hook") return -1;
  if (key === "review") return 3;
  if (key === "live") return time >= steps[4].start ? 4 : 3;
  if (key === "end") return steps.length - 1;
  return key;
}

// Film time range (seconds, reading holds included) that each panel plays.
// Each range starts once the step's card is solid and ends in a reading hold,
// before the film fades over to the next step.
function panelRanges(story) {
  const { steps, realTime, duration } = story;
  const ranges = {
    hook: [0, realTime(1.74)],
    0: [realTime(2.5), realTime(7.72)],
    1: [realTime(8.4), steps[2].start - 0.3],
    2: [realTime(12.4), steps[3].start - 0.3],
    review: [realTime(16.35), realTime(21.25)],
    live: [realTime(21.3), steps[5].start - 0.3],
    5: [realTime(27.4), realTime(30.0) - 0.3],
    end: [realTime(30.0), duration],
  };
  return PANELS.map((key) => ranges[key]);
}

// The workspace-journey film rebuilt in code, as full-width panels in one stack
// down the page. While a step plays, the whole stack moves up more slowly than
// the page, so there is time to watch; between steps it moves normally.
export default function ScrollStory({ onStart }) {
  const sectionRef = useRef(null);
  const trackRef = useRef(null);
  const stackRef = useRef(null);
  const panelRefs = useRef([]);
  const stageRefs = useRef([]);
  const layoutRef = useRef(null);
  const endButtonRef = useRef(null);

  const [steps, setSteps] = useState([]);
  const [activeStep, setActiveStep] = useState(-1);

  useEffect(() => {
    // Take exactly one element per panel: after a hot reload the ref arrays can
    // still hold entries of panels that no longer exist.
    const panels = PANELS.map((_, index) => panelRefs.current[index]);
    const stages = PANELS.map((_, index) => stageRefs.current[index]);
    if ([...panels, ...stages].some((element) => !element)) return undefined;

    const stories = stages.map((stage) => createStory(stage));
    const storySteps = stories[0].steps;
    setSteps(storySteps);

    const ranges = panelRanges(stories[0]);
    const current = ranges.map(([from]) => from);
    const seeked = current.map(() => -1);
    const ctaFrom = stories[0].realTime(30.9);
    const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const startedAt = performance.now();
    let animationFrame = null;
    let visible = false;
    let lastStep = -2;
    let lastOffset = null;
    let ctaShown = false;
    // Where the browser supports scroll-driven animations, it moves the stack
    // itself, in step with the scroll. Moving it from script lags one frame
    // behind the scroll, which makes the story shake.
    const scrollTimeline = typeof window.ScrollTimeline === "function"
      ? new window.ScrollTimeline({ source: document.documentElement, axis: "block" })
      : null;
    let stackAnimation = null;

    stories.forEach((story, index) => story.seek(current[index], 0));

    // Scale, then the play windows. Positions are in "scroll past the track
    // top" (u). Panel i plays for u in [begin, begin + distance]; while it plays
    // the stack is held back by drag * progress, so it moves at (1 - drag)
    // times the page speed. Measured once here, so a frame needs one layout read.
    function measure() {
      const viewport = window.innerHeight;
      const pageWidth = document.documentElement.clientWidth;
      const room = viewport - finishLine() - 16;
      const scale = Math.min(pageWidth / STAGE_WIDTH, room / CARD_HEIGHT);
      sectionRef.current.style.setProperty("--sfs-scale", scale);

      const tops = panels.map((panel) => panel.offsetTop);
      const heights = panels.map((panel) => panel.offsetHeight);
      let heldBack = 0;

      const windows = ranges.map(([from, to], index) => {
        const isHook = PANELS[index] === "hook";
        const start = viewport * (isHook ? HOOK_START_SHARE : START_SHARE);
        const end = isHook ? viewport * HOOK_END_SHARE : finishLine();
        const travel = start - end;
        const distance = isHook ? travel : Math.max(travel, (to - from) * SCROLL_PER_SECOND * viewport);
        const drag = 1 - travel / distance;
        const begin = tops[index] + heldBack - start;
        heldBack += drag * distance;
        return { begin, distance, drag };
      });

      const last = panels.length - 1;
      trackRef.current.style.height = `${tops[last] + heights[last] + heldBack}px`;
      // Page position of the track, so a frame can work from window.scrollY
      // without asking the browser for a fresh layout.
      const trackPageTop = trackRef.current.getBoundingClientRect().top + window.scrollY;
      layoutRef.current = { windows, tops, heights, trackPageTop };
      lastOffset = null;

      if (scrollTimeline) animateStack(windows, trackPageTop);
    }

    // The stack offset as keyframes over the page scroll: it rises linearly
    // while a step plays and stays put between steps.
    function animateStack(windows, trackPageTop) {
      const maxScroll = document.documentElement.scrollHeight - window.innerHeight;
      if (maxScroll <= 0) return;

      const keyframes = [];
      let offset = 0;
      let lastAt = 0;
      const add = (scrollY) => {
        const at = Math.max(lastAt, clamp(scrollY / maxScroll, 0, 1));
        lastAt = at;
        keyframes.push({ offset: at, transform: `translate3d(0, ${offset}px, 0)` });
      };

      keyframes.push({ offset: 0, transform: "translate3d(0, 0px, 0)" });
      windows.forEach(({ begin, distance, drag }) => {
        add(trackPageTop + begin);
        offset += drag * distance;
        add(trackPageTop + begin + distance);
      });
      keyframes.push({ offset: 1, transform: `translate3d(0, ${offset}px, 0)` });

      stackAnimation?.cancel();
      stackAnimation = stackRef.current.animate(keyframes, {
        timeline: scrollTimeline,
        fill: "both",
        easing: "linear",
      });
    }

    function render(now) {
      const { windows, tops, heights, trackPageTop } = layoutRef.current;
      const viewport = window.innerHeight;
      const trackTop = trackPageTop - window.scrollY;
      const u = -trackTop;
      const clock = reducedMotion ? 0 : (now - startedAt) / 1000;

      let offset = 0;
      const progress = windows.map(({ begin, distance, drag }) => {
        const scrolled = clamp(u - begin, 0, distance);
        offset += drag * scrolled;
        return scrolled / distance;
      });

      if (!stackAnimation && offset !== lastOffset) {
        lastOffset = offset;
        stackRef.current.style.transform = `translate3d(0, ${offset}px, 0)`;
      }

      let stepIndex = -1;
      PANELS.forEach((key, index) => {
        const [from, to] = ranges[index];
        const target = from + progress[index] * (to - from);
        current[index] += (target - current[index]) * EASE;
        if (Math.abs(target - current[index]) < 0.002) current[index] = target;

        const top = trackTop + offset + tops[index];
        const bottom = top + heights[index];
        const onScreen = bottom > 0 && top < viewport;
        const changed = Math.abs(current[index] - seeked[index]) > 0.0005;

        if (onScreen && (changed || LOOPING.has(key))) {
          stories[index].seek(current[index], clock);
          seeked[index] = current[index];
        }

        if (top < viewport * 0.5 && bottom > viewport * 0.5) {
          stepIndex = stepOf(key, storySteps, current[index]);
        }
      });

      const showCta = current[PANELS.length - 1] >= ctaFrom;
      if (showCta !== ctaShown && endButtonRef.current) {
        ctaShown = showCta;
        endButtonRef.current.classList.toggle("is-shown", showCta);
      }

      if (stepIndex !== lastStep) {
        lastStep = stepIndex;
        setActiveStep(stepIndex);
      }

      animationFrame = visible ? requestAnimationFrame(render) : null;
    }

    measure();

    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible && animationFrame === null) animationFrame = requestAnimationFrame(render);
    });
    observer.observe(trackRef.current);

    // Re-measure when the page above the story changes height (for example
    // when the saved strategies have loaded) or the window is resized.
    let measureQueued = false;
    const queueMeasure = () => {
      if (measureQueued) return;
      measureQueued = true;
      requestAnimationFrame(() => {
        measureQueued = false;
        measure();
      });
    };
    const pageResize = new ResizeObserver(queueMeasure);
    pageResize.observe(document.body);
    window.addEventListener("resize", queueMeasure);

    return () => {
      observer.disconnect();
      pageResize.disconnect();
      window.removeEventListener("resize", queueMeasure);
      if (animationFrame !== null) cancelAnimationFrame(animationFrame);
      stackAnimation?.cancel();
      stories.forEach((story) => story.destroy());
    };
  }, []);

  // Scroll to the point where the step's panel has fully played. Paper
  // trading is the end of the "live" panel.
  function jumpToStep(stepIndex) {
    const index = PANELS.findIndex((key) => stepOf(key, steps, Infinity) === stepIndex);
    const playWindow = layoutRef.current?.windows[index];
    if (!playWindow) return;

    const { trackPageTop } = layoutRef.current;
    window.scrollTo({ top: trackPageTop + playWindow.begin + playWindow.distance, behavior: "smooth" });
  }

  return (
    <section className="home-story" ref={sectionRef} aria-labelledby="home-story-title">
      <div className="home-video-heading home-story-intro">
        <span className="home-video-eyebrow">See StratForge in action</span>
        <h2 id="home-story-title">
          From a trading idea to an automated strategy.
        </h2>
        <p className="home-story-hint">
          Scroll to walk through it
          <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path d="M12 5v14m-6-6 6 6 6-6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </p>
      </div>

      <ol className="home-story-sr">
        {steps.map((step) => (
          <li key={step.label}>
            {step.label}: {step.caption}
          </li>
        ))}
      </ol>

      <nav className="home-story-rail" aria-label="Story steps">
        {steps.map((step, index) => (
          <button
            key={step.label}
            type="button"
            className={`${index === activeStep ? "is-active" : ""} ${index < activeStep ? "is-done" : ""}`}
            style={{ "--step-colour": step.colour }}
            aria-current={index === activeStep ? "step" : undefined}
            onClick={() => jumpToStep(index)}
          >
            <span>{step.number || String(index + 1).padStart(2, "0")}</span>
            {step.label}
          </button>
        ))}
      </nav>

      <div className="home-story-track" ref={trackRef}>
        <div className="home-story-stack" ref={stackRef}>
          {PANELS.map((key, index) => (
            <div
              key={key}
              className={`home-story-panel home-story-panel--${key}`}
              ref={(element) => { panelRefs.current[index] = element; }}
            >
              <div
                className="home-story-stage"
                ref={(element) => { stageRefs.current[index] = element; }}
                aria-hidden="true"
              />

              {key === "end" && (
                <button
                  type="button"
                  ref={endButtonRef}
                  className="home-button home-button-primary home-story-end-cta"
                  onClick={onStart}
                >
                  Start building your first strategy
                  <svg className="home-button-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <path d="M5 12h14M13 5l7 7-7 7" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
