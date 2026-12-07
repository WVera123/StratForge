import React, { useId, useState } from "react";
import "../../css/guidance.css";

// Small (i) icon that explains a term on hover or keyboard focus.
export default function InfoTip({ text, label = "More information" }) {
  const [open, setOpen] = useState(false);
  const id = useId();

  return (
    <span
      className="pt-infotip"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        className="pt-infotip__icon"
        aria-label={label}
        aria-describedby={open ? id : undefined}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={(event) => {
          event.stopPropagation();
          setOpen((value) => !value);
        }}
      >
        i
      </button>

      {open && (
        <span role="tooltip" id={id} className="pt-infotip__bubble">
          {text}
        </span>
      )}
    </span>
  );
}
