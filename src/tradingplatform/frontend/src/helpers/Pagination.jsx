
import React from "react";

export default function Pagination({
  currentPage,
  totalPages,
  startIndex,
  endIndex,
  totalItems,
  onPageChange,
  itemLabel = "items"
}) {
  if (totalPages <= 1) return null;

  return (
    <div className="pagination-container">
      <div>
        Showing {startIndex} to {endIndex} of{" "}
        {totalItems} {itemLabel}
      </div>

      <div className="pagination-controls">
        <button
          type="button"
          className="sf-button sf-button--secondary sf-button--small"
          onClick={() => onPageChange(currentPage - 1)}
          disabled={currentPage === 1}
        >
          Previous
        </button>

        <span className="pagination-text">
          Page {currentPage} of {totalPages}
        </span>

        <button
          type="button"
          className="sf-button sf-button--secondary sf-button--small"
          onClick={() => onPageChange(currentPage + 1)}
          disabled={currentPage === totalPages}
        >
          Next
        </button>
      </div>
    </div>
  );
}
