import { useId, useRef, useState } from "react";
import "../css/guidance.css";

const BUBBLE_WIDTH = 240;
const EDGE = 8;

// Small (i) icon that explains a term on hover or keyboard focus. With
// floating the bubble is placed against the viewport, so a scrolling parent
// (such as a wizard body) does not clip it.
export default function InfoTip({ text, label = "More information", floating = false }) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState(null);
  const iconRef = useRef(null);
  const id = useId();

  const show = () => {
    if (floating && iconRef.current) {
      const rect = iconRef.current.getBoundingClientRect();
      const centre = rect.left + rect.width / 2;
      const left = Math.min(
        Math.max(centre - BUBBLE_WIDTH / 2, EDGE),
        window.innerWidth - BUBBLE_WIDTH - EDGE
      );
      const below = rect.top < 140;
      setPosition(
        below
          ? { left, top: rect.bottom + 8 }
          : { left, bottom: window.innerHeight - rect.top + 8 }
      );
    }
    setOpen(true);
  };

  const bubbleStyle =
    floating && position
      ? { position: "fixed", transform: "none", zIndex: 1100, top: "auto", bottom: "auto", ...position }
      : undefined;

  return (
    <span className="sf-infotip" onMouseEnter={show} onMouseLeave={() => setOpen(false)}>
      <button
        ref={iconRef}
        type="button"
        className="sf-infotip__icon"
        aria-label={label}
        aria-describedby={open ? id : undefined}
        onFocus={show}
        onBlur={() => setOpen(false)}
        onClick={(event) => {
          event.preventDefault();
          event.stopPropagation();
          if (open) setOpen(false);
          else show();
        }}
      >
        i
      </button>

      {open && (
        <span role="tooltip" id={id} className="sf-infotip__bubble" style={bubbleStyle}>
          {text}
        </span>
      )}
    </span>
  );
}
