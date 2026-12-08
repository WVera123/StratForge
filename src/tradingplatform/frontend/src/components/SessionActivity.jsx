
import React from "react";
import usePagination from "../hooks/usePagination";
import Pagination from "../helpers/Pagination";

const ITEMS_PER_PAGE = 10;

function eventTone(type = "") {
  const value = String(type).toLowerCase();

  if (value.includes("error") || value.includes("fail")) {
    return "error";
  }

  if (
    value.includes("buy") ||
    value.includes("sell") ||
    value.includes("trade") ||
    value.includes("success")
  ) {
    return "success";
  }

  if (
    value.includes("warning") ||
    value.includes("pause") ||
    value.includes("skip")
  ) {
    return "warning";
  }

  return "neutral";
}

export default function SessionActivity({ activity = [] }) {
  const {
    currentPage,
    totalPages,
    paginatedItems,
    startIndex,
    endIndex,
    totalItems,
    goToPage,
  } = usePagination({
    items: activity,
    pageSize: ITEMS_PER_PAGE,
  });

  if (!activity.length) {
    return (
      <div className="sf-empty">
        <strong>No session activity</strong>
        <span>
          Session events and execution messages will appear here.
        </span>
      </div>
    );
  }

  return (
    <div className="sf-activity-container">
      <ol className="sf-activity">
        {paginatedItems.map((event, index) => {
          const type =
            event.type ??
            event.event_type ??
            event.level ??
            "event";

          const tone = eventTone(type);
          const timestamp =
            event.timestamp ?? event.created_at;

          return (
            <li
              className="sf-activity__item"
              key={
                event.id ??
                `${startIndex}-${index}`
              }
            >
              <span
                className={`sf-activity__dot sf-activity__dot--${tone}`}
              />

              <div className="sf-activity__content">
                <div className="sf-activity__topline">
                  <strong>
                    {event.title ?? event.message ?? type}
                  </strong>

                  <time>
                    {timestamp
                      ? new Date(timestamp).toLocaleString()
                      : "—"}
                  </time>
                </div>

                {event.description && (
                  <p>{event.description}</p>
                )}

                {event.message && event.title && (
                  <p>{event.message}</p>
                )}
              </div>
            </li>
          );
        })}
      </ol>

      <Pagination
        currentPage={currentPage}
        totalPages={totalPages}
        startIndex={startIndex}
        endIndex={endIndex}
        totalItems={totalItems}
        onPageChange={goToPage}
        itemLabel="events"
      />
    </div>
  );
}
